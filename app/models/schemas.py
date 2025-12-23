from pydantic import BaseModel
from typing import Optional, List
from enum import Enum


class JobSearchRequest(BaseModel):
    keywords: Optional[List[str]] = None
    experience_years: Optional[int] = 3
    locations: Optional[str] = "Bengaluru, Kolkata, Hyderabad, Pune"
    min_experience: Optional[int] = 1
    max_experience: Optional[int] = 4


class ApplicationStatus(str, Enum):
    running = "running"
    completed = "completed"
    stopped = "stopped"
    error = "error"


class JobApplicationResponse(BaseModel):
    status: ApplicationStatus
    message: str
    jobs_applied: Optional[int] = 0
    jobs_skipped: Optional[int] = 0
    error: Optional[str] = None


class StartApplicationRequest(BaseModel):
    keywords: Optional[List[str]] = None
    experience_years: Optional[int] = 3
    locations: Optional[str] = "Bengaluru, Kolkata, Hyderabad, Pune"
    min_experience: Optional[int] = 1
    max_experience: Optional[int] = 4


class NaukriCredentialsRequest(BaseModel):
    email: str
    password: str


class NaukriCredentialsResponse(BaseModel):
    has_credentials: bool
    email: Optional[str] = None  # Only return email, never password

