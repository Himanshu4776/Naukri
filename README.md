# Naukri.com Job Application Automation

This project automates job applications on Naukri.com using Python, Selenium, and FastAPI.

## Features
- Login to Naukri.com
- Search for jobs with customizable keywords, experience, and locations
- Automatically apply to jobs matching criteria
- Handle chatbot questions during application process
- RESTful API for controlling the automation
- Background job processing
- Real-time status tracking

## Setup Instructions

1. Install Python 3.8+.
2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Download ChromeDriver and add it to your PATH.
5. Create a `.env` file in the project root with your credentials:
   ```
   NAUKRI_EMAIL=your_email@example.com
   NAUKRI_PASSWORD=your_password
   ANSWER_CTC=your_ctc
   ANSWER_LOCATION=your_location
   # ... add other answer variables as needed
   ```
6. Run the FastAPI server:
   ```bash
   python run_server.py
   ```
   Or using uvicorn directly:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

## API Endpoints

The API will be available at `http://localhost:8000`

### Interactive API Documentation
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Available Endpoints

#### `GET /`
Root endpoint with API information.

#### `POST /api/login`
Login to Naukri.com.

#### `POST /api/search`
Search for jobs with criteria.
- Query parameters:
  - `keywords` (optional): List of keywords
  - `experience_years` (optional): Years of experience (default: 3)
  - `locations` (optional): Comma-separated locations (default: "Bengaluru, Kolkata, Hyderabad, Pune")

#### `POST /api/start`
Start the job application automation.
- Request body:
  ```json
  {
    "keywords": ["Java", "Spring Boot"],
    "experience_years": 3,
    "locations": "Bengaluru, Kolkata",
    "min_experience": 1,
    "max_experience": 4
  }
  ```

#### `GET /api/status`
Get the current status of the automation.

#### `POST /api/stop`
Stop the running automation.

#### `GET /api/stats`
Get statistics about jobs applied and skipped.

#### `WS /ws`
WebSocket endpoint for real-time question/answer communication. When the automation encounters a question without a predefined answer, it will send the question via WebSocket and wait for your response.

#### `GET /frontend`
Frontend web interface for real-time interaction. Open this in your browser to see questions and provide answers in real-time.

## Usage Examples

### Using cURL

1. Start automation:
   ```bash
   curl -X POST "http://localhost:8000/api/start" \
     -H "Content-Type: application/json" \
     -d '{
       "keywords": ["Java", "Spring Boot"],
       "experience_years": 3,
       "locations": "Bengaluru",
       "min_experience": 1,
       "max_experience": 4
     }'
   ```

2. Check status:
   ```bash
   curl http://localhost:8000/api/status
   ```

3. Stop automation:
   ```bash
   curl -X POST http://localhost:8000/api/stop
   ```

### Using Python requests

```python
import requests

# Start automation
response = requests.post(
    "http://localhost:8000/api/start",
    json={
        "keywords": ["Java", "Spring Boot"],
        "experience_years": 3,
        "locations": "Bengaluru",
        "min_experience": 1,
        "max_experience": 4
    }
)
print(response.json())

# Check status
status = requests.get("http://localhost:8000/api/status")
print(status.json())

# Stop automation
stop = requests.post("http://localhost:8000/api/stop")
print(stop.json())
```

## Project Structure

```
.
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI application
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py          # Pydantic models
│   └── services/
│       ├── __init__.py
│       └── naukri_service.py   # Automation logic
├── naukri_apply.py             # Original script (still available)
├── run_server.py               # Server startup script
├── requirements.txt            # Python dependencies
└── README.md                   # This file
```

## Real-time Question/Answer via WebSocket

When the automation encounters a chatbot question that doesn't have a predefined answer in your `.env` file, it will:

1. **Pause the automation** and wait for your input
2. **Send the question** via WebSocket to connected clients
3. **Display the question** in the frontend interface (if open)
4. **Wait for your answer** before continuing

### Using the Frontend Interface

1. **Start the server:**
   ```bash
   python run_server.py
   ```

2. **Open the frontend interface:**
   Navigate to `http://localhost:8000/frontend` in your browser

3. **Start the automation:**
   ```bash
   curl -X POST "http://localhost:8000/api/start" \
     -H "Content-Type: application/json" \
     -d '{
       "keywords": ["Java", "Spring Boot"],
       "experience_years": 3,
       "locations": "Bengaluru",
       "min_experience": 1,
       "max_experience": 4
     }'
   ```

4. **Answer questions in real-time:**
   - When a question appears in the frontend, type your answer
   - Click "Submit Answer" or press Enter
   - The automation will continue with your answer

### WebSocket Protocol

The WebSocket uses JSON messages:

**Server → Client:**
- `{"type": "connected", "message": "..."}` - Connection established
- `{"type": "question", "question": "What is your salary?"}` - Question needs answer
- `{"type": "answer_received", "message": "..."}` - Answer received confirmation

**Client → Server:**
- `{"type": "answer", "answer": "10 LPA"}` - Send answer to question
- `{"type": "ping"}` - Keep-alive ping

## Notes

- The automation runs in a background thread, so you can check status and stop it via API
- Make sure ChromeDriver is compatible with your Chrome version
- The automation will skip jobs that require external application
- Jobs are filtered by experience range (default: 1-4 years)
- Answers can be configured in two ways:
  1. **Predefined answers** in `.env` file (for common questions)
  2. **Real-time input** via WebSocket/frontend (for unexpected questions)
- **Important:** Keep the frontend interface open (`/frontend`) or maintain a WebSocket connection to `/ws` to answer questions in real-time. If no WebSocket is connected, unanswered questions will default to "Not specified"
