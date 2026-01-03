from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from websockets.exceptions import ConnectionClosedError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import threading
import json
import queue
import os
from typing import Optional, List, Dict, Any
from pathlib import Path

from app.models.schemas import (
    StartApplicationRequest,
    JobApplicationResponse,
    ApplicationStatus,
    NaukriCredentialsRequest,
    NaukriCredentialsResponse,
)
from app.services.naukri_service import NaukriAutomationService, set_answer_map
from app.auth import require_clerk_user, verify_ws_token
from app.db import (
    init_db,
    save_naukri_credentials,
    get_naukri_credentials,
    has_naukri_credentials,
    upsert_profile_answers,
    transform_and_upsert_profile_answers,
    get_profile_answers,
)

load_dotenv()  # Load environment variables from .env file

# Global service instance
naukri_service: Optional[NaukriAutomationService] = None
stop_flag = threading.Event()
background_thread: Optional[threading.Thread] = None

# WebSocket connection management
active_websocket: Optional[WebSocket] = None
websocket_lock = threading.Lock()
question_queue: queue.Queue = queue.Queue()
answer_queue: queue.Queue = queue.Queue()
websocket_connected = threading.Event()  # Track if WebSocket is connected


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown."""
    global naukri_service
    # Startup
    init_db()
    naukri_service = NaukriAutomationService()
    naukri_service.initialize_driver()
    yield
    # Shutdown
    if naukri_service:
        naukri_service.close()


app = FastAPI(
    title="Naukri Job Application Automation API",
    description="API for automating job applications on Naukri.com",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware to allow frontend requests
# Allow common development ports and use regex for any localhost port
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5174",
    ],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?",  # Allow any localhost port via regex
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Frontend directory path
frontend_path = Path("/Users/himanshukumar/code/NB/frontend")

# Mount static files (CSS, JS) from frontend directory
if frontend_path.exists():
    app.mount("/assets", StaticFiles(directory=str(frontend_path)), name="assets")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Naukri Job Application Automation API",
        "status": "running",
        "endpoints": {
            "POST /api/start": "Start job application automation",
            "GET /api/status": "Get current automation status",
            "POST /api/stop": "Stop job application automation",
            "POST /api/login": "Login to Naukri.com",
            "POST /api/search": "Search for jobs",
            "WS /ws": "WebSocket endpoint for real-time question/answer",
            "GET /frontend": "Frontend interface for automation"
        }
    }


@app.post("/api/naukri-credentials", response_model=dict)
async def save_credentials(
    request: NaukriCredentialsRequest,
    user=Depends(require_clerk_user)
):
    """Save Naukri credentials for the authenticated user."""
    try:
        clerk_id = user["clerk_id"]
        save_naukri_credentials(clerk_id, request.email, request.password)
        return {
            "status": "success",
            "message": "Naukri credentials saved successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save credentials: {str(e)}")


@app.get("/api/naukri-credentials", response_model=NaukriCredentialsResponse)
async def get_credentials(user=Depends(require_clerk_user)):
    """Get Naukri credentials status for the authenticated user."""
    clerk_id = user["clerk_id"]
    has_creds = has_naukri_credentials(clerk_id)
    
    if has_creds:
        creds = get_naukri_credentials(clerk_id)
        return NaukriCredentialsResponse(
            has_credentials=True,
            email=creds["email"] if creds else None
        )
    else:
        return NaukriCredentialsResponse(has_credentials=False)


@app.post("/api/profile-answers", response_model=dict)
async def save_profile_answers(
    answers: Dict[str, Any],
    user=Depends(require_clerk_user)
):
    """Persist profile answers for the authenticated user."""
    try:
        clerk_id = user["clerk_id"]
        record = transform_and_upsert_profile_answers(clerk_id, answers)
        set_answer_map(record["answers"])
        return {
            "status": "success",
            "clerk_id": record["clerk_id"],
            "created_at": record["created_at"],
            "updated_at": record["updated_at"],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save profile answers: {str(e)}")


@app.get("/api/profile-answers", response_model=dict)
async def fetch_profile_answers(user=Depends(require_clerk_user)):
    """Return stored profile answers for the authenticated user."""
    try:
        clerk_id = user["clerk_id"]
        record = get_profile_answers(clerk_id)
        if not record:
            return {"answers": {}, "clerk_id": clerk_id}
        set_answer_map(record["answers"])
        return {
            "clerk_id": record["clerk_id"],
            "answers": record["answers"],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch profile answers: {str(e)}")


@app.post("/api/login", response_model=dict)
async def login(user=Depends(require_clerk_user)):
    """Login to Naukri.com using user's saved credentials."""
    try:
        if not naukri_service:
            raise HTTPException(status_code=500, detail="Service not initialized")
        
        clerk_id = user["clerk_id"]
        creds = get_naukri_credentials(clerk_id)
        
        if not creds:
            raise HTTPException(
                status_code=400,
                detail="Naukri credentials not found. Please save your credentials first."
            )
        
        naukri_service.login(email=creds["email"], password=creds["password"])
        return {
            "status": "success",
            "message": "Successfully logged in to Naukri.com"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")


@app.post("/api/search", response_model=dict)
async def search_jobs(
    keywords: Optional[List[str]] = None,
    experience_years: int = 3,
    locations: str = "Bengaluru, Kolkata, Hyderabad, Pune",
    user=Depends(require_clerk_user)
):
    """Search for jobs with given criteria."""
    try:
        if not naukri_service:
            raise HTTPException(status_code=500, detail="Service not initialized")
        
        naukri_service.search_jobs(keywords, experience_years, locations)
        return {
            "status": "success",
            "message": "Job search completed",
            "keywords": keywords,
            "experience_years": experience_years,
            "locations": locations
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Job search failed: {str(e)}")


def get_user_input_via_websocket(question: str) -> str:
    """Get user input via WebSocket - blocks until answer is received."""
    global answer_queue, websocket_connected
    
    # Check if WebSocket is connected (wait up to 1 second for connection)
    if not websocket_connected.wait(timeout=1.0):
        print("⚠️  No WebSocket connection detected. Please open the frontend interface at http://localhost:8000/frontend")
        print(f"   Question that needs answer: {question}")
        return "Not specified"
    
    try:
        print(f"📤 Sending question to frontend via WebSocket: {question}")
        # Put question in queue - WebSocket handler will pick it up and send to frontend
        question_queue.put(question)
        
        # Wait for answer (with timeout of 5 minutes)
        print("⏳ Waiting for user answer...")
        try:
            answer = answer_queue.get(timeout=300)  # 5 minute timeout
            print(f"✅ Answer received: {answer}")
            return answer
        except queue.Empty:
            print("⏱️  Timeout waiting for user answer (5 minutes elapsed)")
            return "Not specified"
    except Exception as e:
        print(f"❌ Error getting user input via WebSocket: {e}")
        import traceback
        traceback.print_exc()
        return "Not specified"


def run_automation(request: StartApplicationRequest, clerk_id: str):
    """Background task to run automation."""
    global naukri_service, stop_flag
    try:
        if not naukri_service:
            return

        # Set the get_user_input callback
        naukri_service.get_user_input = get_user_input_via_websocket

        # Reset stop flag
        stop_flag.clear()

        # Load profile answers for this user into the automation service
        profile_record = get_profile_answers(clerk_id)
        set_answer_map(profile_record["answers"] if profile_record else {})

        # Get user's Naukri credentials
        creds = get_naukri_credentials(clerk_id)
        if not creds:
            print(f"❌ No Naukri credentials found for user {clerk_id}")
            return

        # Login if not already logged in
        try:
            naukri_service.login(email=creds["email"], password=creds["password"])
        except Exception as e:
            print(f"❌ Login failed: {e}")
            return

        # Search for jobs
        naukri_service.search_jobs(
            keywords=request.keywords,
            experience_years=request.experience_years,
            locations=request.locations
        )

        # Apply to jobs
        naukri_service.apply_to_jobs(
            min_experience=request.min_experience,
            max_experience=request.max_experience,
            stop_flag=stop_flag
        )
    except Exception as e:
        print(f"Error in automation: {e}")


@app.post("/api/start", response_model=JobApplicationResponse)
async def start_application(request: StartApplicationRequest, user=Depends(require_clerk_user)):
    """Start the job application automation process."""
    global naukri_service, background_thread, stop_flag
    
    if not naukri_service:
        raise HTTPException(status_code=500, detail="Service not initialized")
    
    clerk_id = user["clerk_id"]
    
    # Check if user has saved credentials
    if not has_naukri_credentials(clerk_id):
        raise HTTPException(
            status_code=400,
            detail="Naukri credentials not found. Please save your credentials first using /api/naukri-credentials"
        )
    
    if naukri_service.is_running:
        return JobApplicationResponse(
            status=ApplicationStatus.running,
            message="Automation is already running",
            jobs_applied=naukri_service.jobs_applied,
            jobs_skipped=naukri_service.jobs_skipped
        )
    
    # Reset stop flag
    stop_flag.clear()
    
    # Start automation in background thread
    background_thread = threading.Thread(
        target=run_automation,
        args=(request, clerk_id),
        daemon=True
    )
    background_thread.start()
    
    return JobApplicationResponse(
        status=ApplicationStatus.running,
        message="Job application automation started",
        jobs_applied=0,
        jobs_skipped=0
    )


@app.get("/api/status", response_model=JobApplicationResponse)
async def get_status(user=Depends(require_clerk_user)):
    """Get the current status of the automation."""
    global naukri_service
    
    if not naukri_service:
        raise HTTPException(status_code=500, detail="Service not initialized")
    
    if naukri_service.is_running:
        status = ApplicationStatus.running
        message = "Automation is currently running"
    else:
        status = ApplicationStatus.completed
        message = "Automation is not running"
    
    return JobApplicationResponse(
        status=status,
        message=message,
        jobs_applied=naukri_service.jobs_applied,
        jobs_skipped=naukri_service.jobs_skipped
    )


@app.post("/api/stop", response_model=JobApplicationResponse)
async def stop_application(user=Depends(require_clerk_user), force: bool = False):
    """Stop the job application automation process."""
    global naukri_service, stop_flag, active_websocket
    
    if not naukri_service:
        raise HTTPException(status_code=500, detail="Service not initialized")
    
    if not naukri_service.is_running:
        return JobApplicationResponse(
            status=ApplicationStatus.stopped,
            message="Automation is not running",
            jobs_applied=naukri_service.jobs_applied,
            jobs_skipped=naukri_service.jobs_skipped
        )
    
    try:
        # Set stop flag to notify background thread
        stop_flag.set()

        # Close WebSocket connection if active
        if active_websocket:
            try:
                await active_websocket.close()
            except Exception as e:
                print(f"Error closing WebSocket: {e}")

        if force:
            # Immediate force-close of browser
            try:
                print("🔌 /api/stop called with force=true - forcing browser quit now")
                naukri_service.close()
            except Exception as e:
                print(f"❌ Error while closing driver on forced stop: {e}")

            return JobApplicationResponse(
                status=ApplicationStatus.stopped,
                message="Stop signal sent. Browser closed immediately (force).",
                jobs_applied=naukri_service.jobs_applied,
                jobs_skipped=naukri_service.jobs_skipped
            )
        else:
            # Graceful stop: signal service to stop and let the background thread exit
            try:
                naukri_service.stop()
            except Exception as e:
                print(f"❌ Error calling naukri_service.stop(): {e}")

            return JobApplicationResponse(
                status=ApplicationStatus.stopped,
                message="Stop signal sent. Automation will stop after current job (graceful).",
                jobs_applied=naukri_service.jobs_applied,
                jobs_skipped=naukri_service.jobs_skipped
            )
    except Exception as e:
        print(f"Error stopping automation: {e}")
        raise HTTPException(status_code=500, detail=f"Error stopping automation: {str(e)}")


@app.get("/api/stats", response_model=dict)
async def get_stats(user=Depends(require_clerk_user)):
    """Get statistics about the automation."""
    global naukri_service
    
    if not naukri_service:
        raise HTTPException(status_code=500, detail="Service not initialized")
    
    return {
        "jobs_applied": naukri_service.jobs_applied,
        "jobs_skipped": naukri_service.jobs_skipped,
        "is_running": naukri_service.is_running,
        "total_processed": naukri_service.jobs_applied + naukri_service.jobs_skipped
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time question/answer communication."""
    global active_websocket, question_queue, answer_queue, websocket_connected

    token = websocket.query_params.get("token")
    if not token:
        print("❌ WebSocket connection rejected: Missing authentication token")
        await websocket.close(code=4401, reason="Missing authentication token")
        return

    try:
        ws_user = await verify_ws_token(token)
        print(f"✅ WebSocket token verified for user: {ws_user.get('clerk_id', 'unknown')}")
    except HTTPException as exc:
        print(f"❌ WebSocket authentication failed: {exc.detail}")
        await websocket.close(code=4401, reason=exc.detail)
        return
    except Exception as exc:
        print(f"❌ WebSocket authentication error: {type(exc).__name__}: {str(exc)}")
        import traceback
        traceback.print_exc()
        await websocket.close(code=4401, reason=f"Authentication error: {str(exc)}")
        return

    await websocket.accept()
    
    with websocket_lock:
        active_websocket = websocket
        websocket_connected.set()  # Signal that WebSocket is connected
        print(f"✅ WebSocket connected - ready to receive questions (user={ws_user['clerk_id']})")
    
    async def safe_send_json(ws: WebSocket, payload: dict) -> bool:
        """Send JSON over websocket and return False if socket closed.

        Returns True on success, False if the connection is closed or send fails.
        """
        try:
            await ws.send_json(payload)
            return True
        except ConnectionClosedError:
            # websockets library connection closed
            print("❌ safe_send_json: connection already closed")
            return False
        except Exception as exc:
            # Other send errors - log and treat as closed
            print(f"❌ safe_send_json error: {exc}")
            return False

    try:
        # Send connection confirmation
        sent = await safe_send_json(websocket, {
            "type": "connected",
            "message": "WebSocket connected. Ready to receive questions."
        })
        if not sent:
            # If we couldn't send the initial confirmation, bail out early
            print("⚠️  Could not send connection confirmation; closing handler")
            return
        
        # Monitor for questions from the automation thread
        import asyncio
        
        async def send_questions():
            """Monitor question queue and send to client."""
            while True:
                try:
                    # Check for questions (non-blocking)
                    try:
                        question = question_queue.get_nowait()
                        print(f"📨 Sending question to frontend: {question}")
                        sent = await safe_send_json(websocket, {
                            "type": "question",
                            "question": question
                        })
                        if not sent:
                            print("❌ Failed to send question; websocket closed")
                            break
                        print(f"✅ Question sent to frontend successfully")
                    except queue.Empty:
                        pass  # No question available
                    
                    await asyncio.sleep(0.1)  # Small delay to prevent busy waiting
                except Exception as e:
                    print(f"❌ Error sending question: {e}")
                    break
        
        # Start question sender task
        question_task = asyncio.create_task(send_questions())
        
        # Listen for answers from client
        while True:
            try:
                data = await websocket.receive_json()

                if data.get("type") == "answer":
                    answer = data.get("answer", "")
                    print(f"📥 Answer received from frontend: {answer}")
                    answer_queue.put(answer)
                    sent = await safe_send_json(websocket, {
                        "type": "answer_received",
                        "message": f"Answer received: {answer}"
                    })
                    if not sent:
                        print("❌ Could not send answer_received ack; websocket closed")
                        break
                elif data.get("type") == "ping":
                    sent = await safe_send_json(websocket, {"type": "pong"})
                    if not sent:
                        break

            except WebSocketDisconnect:
                print("⚠️  WebSocket disconnected")
                break
            except Exception as e:
                print(f"❌ Error receiving WebSocket message: {e}")
                break
        
        # Cancel question task
        question_task.cancel()
        try:
            await question_task
        except asyncio.CancelledError:
            pass
        
    except Exception as e:
        print(f"❌ WebSocket error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        with websocket_lock:
            active_websocket = None
            websocket_connected.clear()  # Signal that WebSocket is disconnected
            print("🔌 WebSocket connection closed")


@app.get("/frontend")
async def get_frontend():
    """Serve the frontend HTML page from the separate frontend directory."""
    frontend_file = frontend_path / "index.html"
    if frontend_file.exists():
        from fastapi.responses import HTMLResponse
        with open(frontend_file, 'r') as f:
            html_content = f.read()
        # Update asset paths to work when served from backend
        html_content = html_content.replace('href="styles.css"', 'href="/assets/styles.css"')
        html_content = html_content.replace('src="app.js"', 'src="/assets/app.js"')
        return HTMLResponse(content=html_content)
    else:
        raise HTTPException(
            status_code=404,
            detail=f"Frontend not found. Expected at: {frontend_file}"
        )

