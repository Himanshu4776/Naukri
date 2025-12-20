from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import threading
from typing import Optional, List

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
            "POST /api/search": "Search for jobs"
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


def run_automation(request: StartApplicationRequest):
    """Background task to run automation."""
    global naukri_service, stop_flag
    
    try:
        if not naukri_service:
            return
        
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

