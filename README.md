# Naukri.com Job Application Automation

This project automates job applications on Naukri.com using Python and Selenium.

## Setup Instructions

1. Install Python 3.13+.
2. Create a virtual environment (already set up).
3. Install dependencies:
   ```powershell
   C:/Users/shubhamkumar12/OneDrive - Nagarro/Desktop/Naukri/.venv/Scripts/python.exe -m pip install -r requirements.txt
   ```
4. Download ChromeDriver and add it to your PATH.
5. Update `naukri_apply.py` with your Naukri.com credentials.
6. Run the script:
   ```powershell
   C:/Users/shubhamkumar12/OneDrive - Nagarro/Desktop/Naukri/.venv/Scripts/python.exe naukri_apply.py
   ```

## Features
- Login to Naukri.com
- Search for jobs
- (Starter) Apply to first job found (customize selectors as needed)

## Notes
- This script is a starting point. You may need to update element selectors if Naukri.com changes its UI.
- Automating job applications may be subject to Naukri.com's terms of service. Use responsibly.
