import asyncio
from app.services.naukri_service import NaukriAutomationService
from dotenv import load_dotenv
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def test_apply_job_sync(job_url: str):
    # Load environment variables
    load_dotenv()
    
    # Initialize the service
    service = NaukriAutomationService()
    
    try:
        # Initialize the WebDriver
        service.initialize_driver()
        
        # Login
        print("Logging in...")
        service.login()
        
        # Apply to the specific job
        print(f"Applying to job: {job_url}")
        service.driver.get(job_url)
        
        # Wait for the page to load
        service.driver.implicitly_wait(10)
        
        # Check if it's an external apply
        external_apply_buttons = service.driver.find_elements(
            By.XPATH,
            "//*[contains(text(), 'Apply on company website') or contains(text(), 'Apply on external site') or contains(text(), 'Apply on company site')]"
        )
        
        if external_apply_buttons:
            print("Skipping external apply job.")
            return False
            
        # Find and click the apply button
        apply_buttons = service.driver.find_elements(
            By.XPATH,
            "//button[contains(text(), 'Apply') or contains(text(), 'Apply Now')]"
        )
        
        if apply_buttons:
            apply_button = apply_buttons[0]
            # service.driver.execute_script("arguments[0].scrollIntoView(true);", apply_button)
            # apply_button.click()
            # print("Clicked Apply button")
            service.driver.execute_script("arguments[0].click();", apply_button)
            # time.sleep(3)  # Wait for confirmation
            print(f"Clicked Apply button for: {job_url}")

            # Handle chatbot if it appears
            service.driver.implicitly_wait(3)
            service.handle_chatbot()
            
            print("Application process completed")
            return True
        else:
            print("No apply button found")
            return False
            
    except Exception as e:
        print(f"Error during job application: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        # Close the browser
        if hasattr(service, 'driver') and service.driver:
            service.driver.quit()

if __name__ == "__main__":
    # Example usage
    job_url = "https://www.naukri.com/job-listings-sap-abap-trainee-associate-consultant-the-hackett-group-hyderabad-0-to-3-years-171025020385"  # Replace with actual job URL
    test_apply_job_sync(job_url)