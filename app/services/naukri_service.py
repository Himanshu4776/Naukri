import os
import time
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from dotenv import load_dotenv
from typing import Optional, Dict, List, Callable

# Load environment variables
load_dotenv()


def load_answer_map() -> Dict[str, Optional[str]]:
    """Load all answer map values from environment variables."""
    return {
        "ctc": os.getenv('ANSWER_CTC'),
        "location": os.getenv('ANSWER_LOCATION'),
        "current ctc": os.getenv('ANSWER_CURRENT_CTC'),
        "expected ctc": os.getenv('ANSWER_EXPECTED_CTC'),
        "current salary": os.getenv('ANSWER_CURRENT_SALARY'),
        "salary expectations": os.getenv('ANSWER_SALARY_EXPECTATIONS'),
        "currently serving notice period": os.getenv('ANSWER_CURRENTLY_SERVING_NOTICE_PERIOD'),
        "notice period": os.getenv('ANSWER_NOTICE_PERIOD'),
        "are you currently working": os.getenv('ANSWER_ARE_YOU_CURRENTLY_WORKING'),
        "experience": os.getenv('ANSWER_EXPERIENCE'),
        "current company": os.getenv('ANSWER_CURRENT_COMPANY'),
        "current role": os.getenv('ANSWER_CURRENT_ROLE'),
        "highest qualification": os.getenv('ANSWER_HIGHEST_QUALIFICATION'),
        "current location": os.getenv('ANSWER_CURRENT_LOCATION'),
        # Group all relocation-related questions together
        "willing to relocate": os.getenv('ANSWER_WILLING_TO_RELOCATE'),
        "open to relocating": os.getenv('ANSWER_WILLING_TO_RELOCATE'),
        "open to relocation": os.getenv('ANSWER_WILLING_TO_RELOCATE'),
        "open to relocate": os.getenv('ANSWER_WILLING_TO_RELOCATE'),
        "relocation": os.getenv('ANSWER_WILLING_TO_RELOCATE'),
        "skills": os.getenv('ANSWER_SKILLS'),
        "availability": os.getenv('ANSWER_AVAILABILITY'),
        "expected salary": os.getenv('ANSWER_EXPECTED_SALARY'),
        "country code": os.getenv('ANSWER_COUNTRY_CODE'),
        "Have you been employed by": os.getenv('ANSWER_HAVE_YOU_BEEN_EMPLOYED_BY'),
        "If Yes, Employee ID": os.getenv('ANSWER_IF_YES_EMPLOYEE_ID'),
        "visa type": os.getenv('ANSWER_VISA_TYPE'),
        "legally authorized": os.getenv('ANSWER_LEGALLY_AUTHORIZED'),
        "require sponsorship": os.getenv('ANSWER_REQUIRE_SPONSORSHIP'),
        "date of birth": os.getenv('ANSWER_DATE_OF_BIRTH'),
        "a career break": os.getenv('ANSWER_A_CAREER_BREAK'),
        "date of joining": os.getenv('ANSWER_DATE_OF_JOINING'),
        "consent": os.getenv('ANSWER_CONSENT'),
        "linkedin": os.getenv('ANSWER_LINKEDIN'),
        "github": os.getenv('ANSWER_GITHUB'),
        "acknowledge": os.getenv('ANSWER_ACKNOWLEDGE'),
        "visa sponsorship": os.getenv('ANSWER_VISA_SPONSORSHIP'),
        "Saluation": os.getenv('ANSWER_SALUTATION'),
        "Name": os.getenv('ANSWER_NAME'),
        "Email": os.getenv('ANSWER_EMAIL'),
        "Phone": os.getenv('ANSWER_PHONE'),
        "open to relocating": os.getenv('ANSWER_OPEN_TO_RELOCATING'),
        "currently located": os.getenv('ANSWER_CURRENTLY_LOCATED')
    }


def perform_action(driver, answer: str) -> bool:
    """Perform action based on the answer type (radio, checkbox, text input, date, etc.)"""
    try:
        radio_containers = driver.find_elements(By.CSS_SELECTOR, "div.singleselect-radiobutton")
        if radio_containers:
            print(f"Found {len(radio_containers)} radio containers")
            label_xpath = f"//div[contains(@class, 'ssrc__radio-btn-container')]//label[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{answer.lower()}')]"
            labels = driver.find_elements(By.XPATH, label_xpath)
            if labels:
                try:
                    label_for = labels[0].get_attribute('for')
                    if label_for:
                        radio_input = driver.find_element(By.ID, label_for)
                        driver.execute_script("arguments[0].click();", radio_input)
                        print(f"Selected radio option: {answer}")
                        return True
                except Exception as e:
                    print(f"Error interacting with radio button: {str(e)}")

        multiselect_containers = driver.find_elements(By.CSS_SELECTOR, "div.multiselectcheckboxes")
        if multiselect_containers:
            print(f"Found {len(multiselect_containers)} multi-select containers")
            checkboxes = driver.find_elements(By.CSS_SELECTOR, "div.multiselectcheckboxes input[type='checkbox']")
            labels = driver.find_elements(By.CSS_SELECTOR, "div.multiselectcheckboxes label")

            for i, label in enumerate(labels):
                if answer.lower() in label.text.lower():
                    try:
                        checkbox = checkboxes[i]
                        if not checkbox.is_selected():
                            driver.execute_script("arguments[0].click();", checkbox)
                            print(f"Selected checkbox: {label.text}")
                        else:
                            print(f"Checkbox already selected: {label.text}")
                        return True
                    except Exception as e:
                        print(f"Error clicking checkbox: {e}")
                        try:
                            driver.execute_script("arguments[0].click();", label)
                            print(f"Clicked label for checkbox: {label.text}")
                            return True
                        except Exception as e2:
                            print(f"Error clicking checkbox label: {e2}")
                            return False

        # Handle date of birth fields
        dob_day_inputs = driver.find_elements(By.CSS_SELECTOR, "input.dob__input.day, input[id*='dobInputDay'], input[name='day'][class*='dob']")
        dob_month_inputs = driver.find_elements(By.CSS_SELECTOR, "input.dob__input.month, input[id*='dobInputMonth'], input[name='month'][class*='dob']")
        dob_year_inputs = driver.find_elements(By.CSS_SELECTOR, "input.dob__input.year, input[id*='dobInputYear'], input[name='year'][class*='dob']")
        
        if dob_day_inputs or dob_month_inputs or dob_year_inputs:
            print("Found date of birth input fields")
            try:
                date_parts = re.split(r'[/-]', answer.strip())
                if len(date_parts) == 3:
                    day = date_parts[0].strip().zfill(2)
                    month = date_parts[1].strip().zfill(2)
                    year = date_parts[2].strip()
                    
                    if dob_day_inputs:
                        day_input = dob_day_inputs[0]
                        driver.execute_script("arguments[0].value = '';", day_input)
                        day_input.clear()
                        day_input.send_keys(day)
                        print(f"Entered day: {day}")
                    
                    if dob_month_inputs:
                        month_input = dob_month_inputs[0]
                        driver.execute_script("arguments[0].value = '';", month_input)
                        month_input.clear()
                        month_input.send_keys(month)
                        print(f"Entered month: {month}")
                    
                    if dob_year_inputs:
                        year_input = dob_year_inputs[0]
                        driver.execute_script("arguments[0].value = '';", year_input)
                        year_input.clear()
                        year_input.send_keys(year)
                        print(f"Entered year: {year}")
                    
                    return True
                else:
                    print(f"Invalid date format: {answer}. Expected format: DD/MM/YYYY or DD-MM-YYYY")
            except Exception as e:
                print(f"Error filling date of birth fields: {e}")

        text_inputs = driver.find_elements(By.CSS_SELECTOR, "div.text-input")
        if text_inputs:
            print(f"Found {len(text_inputs)} text input fields")
            for text_input in text_inputs:
                try:
                    input_field = text_input.find_element(By.CSS_SELECTOR, "input[type='text'], textarea, [contenteditable='true']")
                    input_field.clear()
                    input_field.send_keys(answer)
                    print(f"Entered text in input field: {answer}")
                    return True
                except Exception as e:
                    print(f"Error interacting with text input: {e}")
                    continue

        input_containers = driver.find_elements(By.CSS_SELECTOR, "div[class*='multi'], div[class*='text'], div[class*='input']")
        for container in input_containers:
            try:
                class_name = container.get_attribute('class').lower()

                if 'multi' in class_name:
                    options = container.find_elements(By.CSS_SELECTOR, "label, span")
                    for opt in options:
                        if answer.lower() in opt.text.lower():
                            opt.click()
                            print(f"Checked option: {answer}")
                            return True

                elif any(x in class_name for x in ['text', 'input']):
                    input_field = container.find_elements(By.CSS_SELECTOR, "input[type='text'], div[contenteditable='true']")
                    if input_field:
                        input_field[0].clear()
                        input_field[0].send_keys(answer)
                        print(f"Entered text: {answer}")
                        return True

            except Exception as e:
                print(f"Error processing input container: {str(e)}")
                continue

        print(f"Could not find suitable input for answer: {answer}")
        return False

    except Exception as e:
        print(f"Error in perform_action: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def check_apply_success(driver) -> bool:
    """Check if the job application was successful by looking for success indicators."""
    try:
        current_url = driver.current_url.lower()
        if "saveapply" in current_url or "applymode" in current_url:
            return True
        
        page_title = driver.title.lower()
        if "apply confirmation" in page_title or "applied" in page_title:
            return True
        
        success_indicators = [
            "applied to",
            "application submitted",
            "successfully applied",
            "applied successfully"
        ]
        
        page_text = driver.page_source.lower()
        for indicator in success_indicators:
            if indicator in page_text:
                try:
                    success_elements = driver.find_elements(By.XPATH, 
                        f"//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{indicator}')]")
                    if success_elements:
                        return True
                except:
                    pass
        
        return False
    except Exception as e:
        print(f"Error checking apply success: {e}")
        return False


def get_question_phrases() -> Dict[str, List[str]]:
    """
    Define phrase groups for questions to handle variations.
    Each key is the canonical form that maps to the environment variable.
    """
    return {
        # Salary and Compensation
        'ctc': ['cost to company', 'ctc', 'total package', 'annual package'],
        'current ctc': ['current ctc', 'current salary', 'present ctc', 'present salary', 'current package'],
        'expected ctc': ['expected ctc', 'expected salary', 'salary expectation', 'expected package', 'salary expectation'],
        'expected salary': ['expected salary', 'salary expectation', 'salary requirements', 'desired salary'],
        'salary expectations': ['salary expectations', 'expected salary range', 'salary requirement', 'compensation expectation'],
        
        # Employment Details
        'current company': ['current company', 'present company', 'current employer', 'present employer', 'organization name', 'company name'],
        'current role': ['current role', 'current position', 'present role', 'present position', 'current designation', 'job title'],
        'experience': ['years of experience', 'total experience', 'work experience', 'professional experience', 'years in industry'],
        'are you currently working': ['are you currently working', 'currently employed', 'presently working', 'current employment status'],
        'currently serving notice period': ['serving notice period', 'currently in notice', 'serving notice', 'notice period running'],
        'notice period': ['notice period', 'notice duration', 'notice time', 'serving notice of'],
        'a career break': ['career break', 'employment gap', 'work gap', 'break in career'],
        'date of joining': ['date of joining', 'joining date', 'when can you join', 'availability to join'],
        
        # Personal Information
        'date of birth': ['date of birth', 'birth date', 'dob', 'birthday', 'when were you born'],
        'current location': ['current location', 'present location', 'currently located in', 'where do you live', 'your city'],
        'location': ['preferred location', 'job location', 'work location', 'office location'],
        'highest qualification': ['highest qualification', 'highest degree', 'education level', 'educational qualification', 'academic qualification'],
        'visa type': ['visa type', 'work visa', 'work permit', 'visa status', 'work authorization'],
        'country code': ['country code', 'phone code', 'calling code', 'mobile code'],
        'phone': ['phone number', 'contact number', 'mobile number', 'phone no', 'mobile no'],
        'email': ['email address', 'email id', 'e-mail', 'contact email'],
        'name': ['your name', 'full name', 'first and last name', 'complete name'],
        
        # Skills and Qualifications
        'skills': ['skills', 'technical skills', 'key skills', 'professional skills', 'skill set'],
        'github': ['github profile', 'github url', 'github username', 'github account'],
        'linkedin': ['linkedin profile', 'linkedin url', 'linkedin username', 'linkedin account'],
        
        # Work Authorization
        'legally authorized': ['legally authorized', 'work authorization', 'authorized to work', 'work permit'],
        'require sponsorship': ['require sponsorship', 'need visa sponsorship', 'sponsorship needed', 'need work visa'],
        'Have you been employed by': ['previously employed by', 'worked with us before', 'former employee', 'previously worked at'],
        'If Yes, Employee ID': ['employee id', 'staff id', 'employee number', 'company id'],
        
        # Relocation
        'willing to relocate': [
            'open to relocat', 'willing to relocat', 'relocation', 'relocate',
            'willing to move', 'ready to relocate', 'can relocate', 'relocation possible'
        ],
        
        # Miscellaneous
        'consent': ['consent', 'give consent', 'agree to terms', 'accept terms'],
        'acknowledge': ['acknowledge', 'confirm', 'verify', 'i understand'],
        'availability': ['availability', 'when available', 'start date', 'joining date']
    }

def retrieve_answer(message_text: str, get_user_input: Optional[Callable[[str], str]] = None) -> Optional[str]:
    """
    Retrieve answer from answer map based on message text using a multi-level matching strategy.
    
    Matching priority:
    1. Exact match of the entire question
    2. Phrase-based matching for known question variations
    3. Whole word matching of answer map keys
    4. Substring matching of answer map keys (fallback)
    
    Args:
        message_text: The question or prompt to find an answer for
        get_user_input: Optional callback function to get user input if no answer is found
        
    Returns:
        The answer string if found, or None if no answer found and no callback provided
    """
    if not message_text or not isinstance(message_text, str):
        return None
        
    message_text_lower = message_text.lower().strip()
    answer_map = load_answer_map()
    
    # Normalize the message: remove punctuation and normalize whitespace
    normalized_message = re.sub(r'[?.,!]', '', message_text_lower)
    normalized_message = ' '.join(normalized_message.split())
    
    # 1. Check for exact match of the entire question
    if normalized_message in answer_map and answer_map[normalized_message]:
        return answer_map[normalized_message]
    
    # 2. Phrase-based matching for known question variations
    question_phrases = get_question_phrases()
    for canonical_form, phrases in question_phrases.items():
        if any(phrase in normalized_message for phrase in phrases):
            if canonical_form in answer_map and answer_map[canonical_form]:
                return answer_map[canonical_form]
    
    # 3. Check for exact key matches in the message (whole words only)
    for key in answer_map:
        if answer_map[key]:
            # Match whole words only to prevent false positives
            if re.search(r'\b' + re.escape(key) + r'\b', normalized_message):
                return answer_map[key]
    
    # 4. Fallback to substring match if no exact match found (most permissive)
    for key in answer_map:
        if answer_map[key] and key in normalized_message:
            return answer_map[key]

    # If no answer found and callback is provided, get user input
    if get_user_input:
        print(f"No predefined answer for: {message_text}")
        print("Requesting user input via WebSocket...")
        user_answer = get_user_input(message_text)
        if user_answer and user_answer.strip():
            return user_answer.strip()
        return "Not specified"
    
    print(f"No predefined answer for: {message_text}")
    return "Not specified"


def handle_chatbot(driver, max_attempts: int = 20, get_user_input: Optional[Callable[[str], str]] = None):
    """Handle chatbot questions until no more questions or max attempts reached."""
    attempt = 0
    while attempt < max_attempts:
        attempt += 1
        try:
            chatbotMsgContainer = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CLASS_NAME, "chatbot_MessageContainer"))
            )

            messages = WebDriverWait(chatbotMsgContainer, 5).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "li.botItem.chatbot_ListItem"))
            )

            last_bot_message = None
            for msg in reversed(messages):
                if "botItem" in msg.get_attribute("class"):
                    last_bot_message = msg
                    break
            
            if not last_bot_message:
                print("No new bot messages found")
                break
                
            try:
                message_span = last_bot_message.find_element(By.CSS_SELECTOR, "div.msg span")
                message_text = message_span.text.strip()
                print(f"Chatbot question ({attempt}/{max_attempts}): {message_text}")
            except Exception as e:
                print(f"Could not extract message text: {e}")
                break
            
            # if "thank you" in message_text.lower():
            #     print("Chatbot conversation completed successfully")
            #     break

            # Check if this is a final "Thank you" message
            is_final_message = "thank you" in message_text.lower()
            
            if not is_final_message:
                # Process regular question
                answer = retrieve_answer(message_text, get_user_input)
                if not answer or answer == "Not specified":
                    print(f"No answer found for: {message_text}")
                    break

                print(f"Attempting to answer: {answer}")
                success = perform_action(driver, answer)
                
                if not success:
                    print("Failed to answer the question")
                    break

                # Handle the save button for regular questions
                try:
                    save_btn = WebDriverWait(driver, 5).until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, "div.sendMsg:not(.disabled)"))
                    )
                    save_btn.click()
                    print("Clicked save button")
                    
                    # Wait for next question or success state
                    try:
                        WebDriverWait(driver, 5).until(
                            lambda d: len(d.find_elements(By.CSS_SELECTOR, "li.botItem.chatbot_ListItem")) > len(messages)
                        )
                        time.sleep(1)  # Small delay for UI to update
                    except:
                        if check_apply_success(driver):
                            print("Apply completed successfully - no new messages expected")
                            break
                        else:
                            print("No new messages appeared after answering")
                            break
                            
                except Exception as e:
                    print(f"Save button not found or not clickable: {e}")
                    break
            else:
                # Handle final "Thank you" message
                print("Final message detected, checking for success...")
                time.sleep(3)  # Allow time for any navigation/processing
                if check_apply_success(driver):
                    print("Apply completed successfully after final message")
                    break
                else:
                    print("No success state detected after final message")
                    break
                
        except Exception as e:
            print(f"Error in chatbot handling attempt {attempt}: {e}")
            break
            
    print("Finished handling chatbot questions")


class NaukriAutomationService:
    """Service class for Naukri.com job application automation."""
    
    def __init__(self):
        self.driver: Optional[webdriver.Chrome] = None
        self.is_running = False
        self.jobs_applied = 0
        self.jobs_skipped = 0
        self.get_user_input: Optional[Callable[[str], str]] = None
        self._force_stop = False
    
    def initialize_driver(self):
        """Initialize Chrome WebDriver."""
        if self.driver is None:
            self.driver = webdriver.Chrome()
    
    def login(self, email: Optional[str] = None, password: Optional[str] = None):
        """Login to Naukri.com.
        
        Args:
            email: Naukri email/username. If not provided, falls back to env var.
            password: Naukri password. If not provided, falls back to env var.
        """
        # Use provided credentials or fall back to environment variables
        username = email or os.getenv('NAUKRI_EMAIL')
        pwd = password or os.getenv('NAUKRI_PASSWORD')
        
        # Validate credentials when actually needed
        if not username or not pwd:
            raise ValueError("Naukri credentials not provided. Please provide email and password, or set NAUKRI_EMAIL and NAUKRI_PASSWORD in your .env file")
        
        if not self.driver:
            self.initialize_driver()
        
        self.driver.get('https://www.naukri.com/')
        time.sleep(2)

        login_btn = self.driver.find_element(By.LINK_TEXT, 'Login')
        login_btn.click()
        time.sleep(2)

        email_input = self.driver.find_element(By.XPATH, '//input[@placeholder="Enter your active Email ID / Username"]')
        email_input.send_keys(username)
        password_input = self.driver.find_element(By.XPATH, '//input[@placeholder="Enter your password"]')
        password_input.send_keys(pwd)
        password_input.send_keys(Keys.RETURN)
        time.sleep(5)
    
    def search_jobs(self, keywords: Optional[List[str]] = None, experience_years: int = 3, 
                   locations: str = "Bengaluru, Kolkata, Hyderabad, Pune"):
        """Search for jobs with given criteria."""
        if not self.driver:
            self.initialize_driver()
        
        default_keywords = [
            'Java', 'Spring Boot', 'Microservices', 'Kafka', 'DSA', 'Rest', 'Redis', 'SQL', 'NoSQL', 'Hibernate',
            'Spring Security', 'Spring mvc', 'MySQL', 'JUnit', 'Docker', 'Kubernates', 'OOPS', 'Gradle', 'Spring', 'GIT',
            'J2Ee', 'HTML', 'CSS', 'AWS', 'Swagger'
        ]
        
        keywords = keywords or default_keywords
        
        self.driver.get('https://www.naukri.com/jobs')
        time.sleep(7)

        search_placeholder = self.driver.find_element(By.CLASS_NAME, 'nI-gNb-sb__placeholder')
        self.driver.execute_script("arguments[0].click();", search_placeholder)
        time.sleep(1)

        search_input = self.driver.find_element(By.XPATH, '//input[@placeholder="Enter keyword / designation / companies"]')
        search_input.clear()
        search_input.send_keys(', '.join(keywords) + ', ')

        try:
            exp_input = self.driver.find_element(By.ID, 'experienceDD')
            exp_input.click()
            time.sleep(1)

            exp_option = WebDriverWait(self.driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, f"//ul[contains(@class, 'suggestion-list') or contains(@class, 'dropdown')]/li[.//span[text()='{experience_years} years']]"))
            )
            exp_option.click()
            time.sleep(1)
        except Exception as e:
            print(f"Could not select experience from dropdown: {e}")

        self.driver.execute_script(f"document.querySelector('input[placeholder=\"Enter location\"]').value = '{locations}';")
        time.sleep(1)

        search_icon = self.driver.find_element(By.CLASS_NAME, 'ni-gnb-icn-search')
        self.driver.execute_script("arguments[0].click();", search_icon)
        time.sleep(7)
    
    def apply_to_jobs(self, min_experience: int = 1, max_experience: int = 4, stop_flag=None):
        """Apply to all jobs matching the criteria."""
        if not self.driver:
            raise ValueError("Driver not initialized. Please login first.")
        
        self.is_running = True
        self._force_stop = False  # Reset force stop flag
        self.jobs_applied = 0
        self.jobs_skipped = 0
        
        try:
            while not self._force_stop:
                if stop_flag and stop_flag.is_set():
                    print("Stop flag detected, stopping automation")
                    self._force_stop = True
                    break

                jobs = self.driver.find_elements(By.XPATH, "//a[contains(@href, '/job-listings-')]")
                if jobs:
                    for job in jobs:
                        if self._force_stop or (stop_flag and stop_flag.is_set()):
                            print("Stop flag set, stopping automation")
                            self.is_running = False
                            break

                        job_url = job.get_attribute('href')
                        self.driver.execute_script(f"window.open('{job_url}', '_blank', 'noopener,noreferrer,width=1200,height=800');")
                        time.sleep(2)
                        self.driver.switch_to.window(self.driver.window_handles[-1])
                        time.sleep(3)

                        # Check experience
                        try:
                            exp_span = self.driver.find_element(By.XPATH, "//div[contains(@class, 'exp')]/span")
                            exp_text = exp_span.text.strip()
                            match = re.search(r'(\d+)\s*-\s*(\d+)', exp_text)
                            if match:
                                min_exp = int(match.group(1))
                                max_exp = int(match.group(2))
                                if not (min_experience <= min_exp <= max_experience or min_experience <= max_exp <= max_experience):
                                    print(f'Skipped job with experience {exp_text}')
                                    self.jobs_skipped += 1
                                    self.driver.close()
                                    self.driver.switch_to.window(self.driver.window_handles[0])
                                    time.sleep(2)
                                    continue
                        except Exception:
                            print('Could not read experience, skipping job.')
                            self.jobs_skipped += 1
                            self.driver.close()
                            self.driver.switch_to.window(self.driver.window_handles[0])
                            time.sleep(2)
                            continue

                        # Check for external apply
                        try:
                            external_apply = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Apply on company website') or contains(text(), 'Apply on external site') or contains(text(), 'Apply on company site')]")
                            if external_apply:
                                print('Skipped external apply job.')
                                self.jobs_skipped += 1
                                self.driver.close()
                                self.driver.switch_to.window(self.driver.window_handles[0])
                                time.sleep(2)
                                continue
                        except Exception:
                            pass

                        # Click Apply button
                        try:
                            apply_btn = self.driver.find_element(By.XPATH, "//button[contains(text(), 'Apply') or contains(text(), 'Apply Now')]")
                            self.driver.execute_script("arguments[0].click();", apply_btn)
                            time.sleep(3)
                            print(f"Clicked Apply button for: {job_url}")
                        except Exception:
                            print('Apply button not found.')

                        if self._force_stop or (stop_flag and stop_flag.is_set()):
                            print("Stop requested, skipping chatbot handling")
                            break

                        try:
                            if check_apply_success(self.driver):
                                print("Apply completed successfully without chatbot")
                                self.jobs_applied += 1
                            else:
                                print('Chatbot detected. Handling chatbot questions...')
                                handle_chatbot(self.driver, get_user_input=self.get_user_input)
                                if check_apply_success(self.driver):
                                    self.jobs_applied += 1
                        except Exception as e:
                            print(f'Error in chatbot handling: {e}')
                            if stop_flag and stop_flag.is_set():
                                print("Stop requested during chatbot handling")
                                self._force_stop = True
                                break

                        self.driver.close()
                        self.driver.switch_to.window(self.driver.window_handles[0])
                        time.sleep(2)
                else:
                    print('No jobs found.')
                    break

                # Pagination
                try:
                    next_btn = self.driver.find_element(By.XPATH, "//a[contains(@class, 'styles_btn-secondary__2AsIP') and span[text()='Next']]")
                    if next_btn.is_enabled():
                        self.driver.execute_script("arguments[0].click();", next_btn)
                        time.sleep(5)
                    else:
                        print('Next button not enabled, ending pagination.')
                        break
                except Exception:
                    print('Next button not found, ending pagination.')
                    break

        except Exception as e:
            print(f"Error in apply_to_jobs: {e}")
            raise
        finally:
            self.is_running = False
            print("Automation stopped")
    
    def handle_chatbot(self, max_attempts: int = 20, get_user_input: Optional[Callable[[str], str]] = None):
        """Handle chatbot questions until no more questions or max attempts reached.

        Args:
            max_attempts: Maximum number of questions to answer before giving up
            get_user_input: Optional callback function to get user input if no answer is found
        """
        return handle_chatbot(self.driver, max_attempts, get_user_input or self.get_user_input)
    
    def stop(self):
        """Stop the automation gracefully."""
        self.is_running = False
        self._force_stop = True
        
    def close(self):
        """Close the driver."""
        if self.driver:
            self.driver.quit()
            self.driver = None
        self.is_running = False
