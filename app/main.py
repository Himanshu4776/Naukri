from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import threading
import json
import queue
import os
from typing import Optional, List, Dict
from pathlib import Path

from app.models.schemas import (
    StartApplicationRequest,
    JobApplicationResponse,
    ApplicationStatus
)
from app.services.naukri_service import NaukriAutomationService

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


@app.post("/api/login", response_model=dict)
async def login():
    """Login to Naukri.com."""
    try:
        if not naukri_service:
            raise HTTPException(status_code=500, detail="Service not initialized")
        
        naukri_service.login()
        return {
            "status": "success",
            "message": "Successfully logged in to Naukri.com"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")


@app.post("/api/search", response_model=dict)
async def search_jobs(
    keywords: Optional[List[str]] = None,
    experience_years: int = 3,
    locations: str = "Bengaluru, Kolkata, Hyderabad, Pune"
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


def run_automation(request: StartApplicationRequest):
    """Background task to run automation."""
    global naukri_service, stop_flag
    
    try:
        if not naukri_service:
            return
        
        # Set the get_user_input callback
        naukri_service.get_user_input = get_user_input_via_websocket
        
        # Reset stop flag
        stop_flag.clear()
        
        # Login if not already logged in
        try:
            naukri_service.login()
        except:
            pass  # Already logged in or error
        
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
async def start_application(request: StartApplicationRequest):
    """Start the job application automation process."""
    global naukri_service, background_thread, stop_flag
    
    if not naukri_service:
        raise HTTPException(status_code=500, detail="Service not initialized")
    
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
        args=(request,),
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
async def get_status():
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
async def stop_application():
    """Stop the job application automation process."""
    global naukri_service, stop_flag
    
    if not naukri_service:
        raise HTTPException(status_code=500, detail="Service not initialized")
    
    if not naukri_service.is_running:
        return JobApplicationResponse(
            status=ApplicationStatus.stopped,
            message="Automation is not running",
            jobs_applied=naukri_service.jobs_applied,
            jobs_skipped=naukri_service.jobs_skipped
        )
    
    # Set stop flag
    stop_flag.set()
    
    return JobApplicationResponse(
        status=ApplicationStatus.stopped,
        message="Stop signal sent. Automation will stop after current job.",
        jobs_applied=naukri_service.jobs_applied,
        jobs_skipped=naukri_service.jobs_skipped
    )


@app.get("/api/stats", response_model=dict)
async def get_stats():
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
    
    await websocket.accept()
    
    with websocket_lock:
        active_websocket = websocket
        websocket_connected.set()  # Signal that WebSocket is connected
        print("✅ WebSocket connected - ready to receive questions")
    
    try:
        # Send connection confirmation
        await websocket.send_json({
            "type": "connected",
            "message": "WebSocket connected. Ready to receive questions."
        })
        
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
                        await websocket.send_json({
                            "type": "question",
                            "question": question
                        })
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
                    await websocket.send_json({
                        "type": "answer_received",
                        "message": f"Answer received: {answer}"
                    })
                elif data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                    
            except WebSocketDisconnect:
                print("⚠️  WebSocket disconnected")
                break
            except Exception as e:
                print(f"❌ Error receiving WebSocket message: {e}")
                break
        
        # Cancel question task
        question_task.cancel()
        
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

