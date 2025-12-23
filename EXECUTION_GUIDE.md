# Complete Execution Guide - Naukri Automation Flow

This guide walks you through executing the complete flow and inspecting the database.

## Prerequisites

1. **Clerk Setup** (for authentication):
   - You need Clerk environment variables configured
   - Create a `.env` file in the `Naukri/` directory with:
     ```
     CLERK_JWKS_URL=https://your-clerk-instance.clerk.accounts.dev/.well-known/jwks.json
     CLERK_ISSUER=https://your-clerk-instance.clerk.accounts.dev
     CLERK_AUDIENCE=your-clerk-audience
     ```

2. **Python Dependencies**:
   ```bash
   cd Naukri
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Frontend Dependencies**:
   ```bash
   cd Naukri-frontend
   npm install
   ```

## Step-by-Step Execution Flow

### Step 1: Start the Backend Server

```bash
cd Naukri
source .venv/bin/activate  # Activate virtual environment if not already active
python run_server.py
```

The server will start at `http://localhost:8000`

**Verify it's running:**
- Visit: `http://localhost:8000` - Should show API info
- Visit: `http://localhost:8000/docs` - Should show Swagger UI

### Step 2: Start the Frontend

Open a **new terminal**:

```bash
cd Naukri-frontend
npm run dev
```

The frontend will start (usually at `http://localhost:5173` or similar)

### Step 3: Execute the User Flow

1. **Open the frontend** in your browser (e.g., `http://localhost:5173`)

2. **Sign up/Sign in with Clerk**:
   - The frontend will redirect you to Clerk authentication
   - Complete the sign-up or sign-in process
   - After authentication, you'll be redirected to the ChatPage

3. **Save Naukri Credentials**:
   - If you don't have credentials saved, a form will appear
   - Enter your Naukri.com email/username and password
   - Click "Save Credentials"
   - This calls `POST /api/naukri-credentials` and stores encrypted credentials in the database

4. **Start Automation** (optional):
   - You can start the automation from the frontend or via API
   - The automation will automatically:
     - Fetch your saved credentials
     - Log into Naukri.com
     - Search for jobs
     - Apply to matching jobs

### Step 4: Inspect the Database

After saving credentials, you can inspect what's stored in the database:

```bash
cd Naukri
python check_db.py
```

This will show:
- All users in the `users` table (from Clerk authentication)
- All saved Naukri credentials (decrypted for viewing)
- Summary statistics

## Alternative: Manual API Testing

If you want to test the APIs directly without the frontend:

### 1. Get Clerk JWT Token

You'll need a valid Clerk JWT token. You can get this from:
- Browser DevTools → Application → Local Storage (after logging in via frontend)
- Or use Clerk's API to generate a token

### 2. Save Credentials via API

```bash
curl -X POST "http://localhost:8000/api/naukri-credentials" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_CLERK_JWT_TOKEN" \
  -d '{
    "email": "your_naukri_email@example.com",
    "password": "your_naukri_password"
  }'
```

### 3. Check if Credentials are Saved

```bash
curl -X GET "http://localhost:8000/api/naukri-credentials" \
  -H "Authorization: Bearer YOUR_CLERK_JWT_TOKEN"
```

### 4. Login to Naukri (Manual)

```bash
curl -X POST "http://localhost:8000/api/login" \
  -H "Authorization: Bearer YOUR_CLERK_JWT_TOKEN"
```

## Database Inspection Commands

### Quick Check Script

```bash
cd Naukri
python check_db.py
```

### Manual SQLite Inspection

```bash
cd Naukri
sqlite3 naukri.db

# Inside SQLite shell:
.tables                    # List all tables
.schema users              # Show users table structure
.schema naukri_credentials # Show credentials table structure
SELECT * FROM users;       # View all users
SELECT clerk_id, created_at FROM naukri_credentials;  # View credentials (encrypted)
.quit                      # Exit
```

### View Encrypted Data (Raw)

```bash
sqlite3 naukri.db "SELECT clerk_id, email_encrypted, password_encrypted FROM naukri_credentials;"
```

**Note:** The credentials are encrypted. Use `check_db.py` to view decrypted values.

## Expected Database State After Flow

After completing the flow, you should see:

1. **users table**:
   - At least one row with your Clerk user ID
   - Email, first_name, last_name from Clerk claims
   - Timestamps (created_at, updated_at)

2. **naukri_credentials table**:
   - One row per user who saved credentials
   - Encrypted email and password
   - Linked to users table via clerk_id

## Troubleshooting

### Database not created?
- Make sure the server has started at least once
- The `init_db()` function runs on server startup
- Check if `naukri.db` file exists in the `Naukri/` directory

### Can't see credentials?
- Make sure you've saved credentials via the frontend or API
- Check that you're using the correct Clerk user ID
- Verify the encryption key matches (if using custom key)

### Authentication errors?
- Verify Clerk environment variables are set correctly
- Check that your JWT token is valid and not expired
- Ensure Clerk JWT template is configured (if using custom template)

## Next Steps

After verifying the database:
1. Test the automation flow by starting a job application
2. Monitor the database as users interact with the system
3. Check logs for any errors during credential storage/retrieval

