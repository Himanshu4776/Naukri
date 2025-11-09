import time
import selenium
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Replace with your Naukri credentials
USERNAME = 'krshubham.cse@gmail.com'
PASSWORD = 'Shusami@22'

# Set up Chrome WebDriver (make sure chromedriver.exe is in your PATH)
driver = webdriver.Chrome()
driver.get('https://www.naukri.com/')

time.sleep(2)

# Click on Login
login_btn = driver.find_element(By.LINK_TEXT, 'Login')
login_btn.click()
time.sleep(2)

# Enter credentials
email_input = driver.find_element(By.XPATH, '//input[@placeholder="Enter your active Email ID / Username"]')
email_input.send_keys(USERNAME)
password_input = driver.find_element(By.XPATH, '//input[@placeholder="Enter your password"]')
password_input.send_keys(PASSWORD)
password_input.send_keys(Keys.RETURN)
time.sleep(5)

# Search for jobs (customize your search)
driver.get('https://www.naukri.com/jobs')
time.sleep(7)  # Increased wait time for page load
# Fill keyword field
# keywords = [
#     'Java', 'Spring Boot', 'Microservices', 'Kafka', 'DSA', 'Rest', 'Redis', 'SQL', 'NoSQL', 'Hibernate',
#     'Spring Security', 'Spring MVC', 'MySQL', 'JUnit', 'Docker', 'Kubernates', 'OOPS', 'Gradle', 'Spring', 'GIT',
#     'J2EE', 'HTML', 'CSS', 'AWS', 'Swagger'
# ]
# search_input = driver.find_element(By.XPATH, '//input[contains(@placeholder, "keyword")]')
# search_input.send_keys(', '.join(keywords))

# # Fill experience dropdown (assume select element with experience)
# try:
#     exp_dropdown = driver.find_element(By.XPATH, '//select[contains(@placeholder, "experience")]')
#     exp_dropdown.click()
#     exp_option = driver.find_element(By.XPATH, '//option[contains(text(), "3")]')
#     exp_option.click()
# except Exception:
#     pass  # If dropdown not found, skip


# Click the search placeholder to open the input options

search_placeholder = driver.find_element(By.CLASS_NAME, 'nI-gNb-sb__placeholder')
driver.execute_script("arguments[0].click();", search_placeholder)
time.sleep(1)

# Fill keyword field

keywords = [
    'Java', 'Spring Boot', 'Microservices', 'Kafka', 'DSA', 'Rest', 'Redis', 'SQL', 'NoSQL', 'Hibernate',
    'Spring Security', 'Spring mvc', 'MySQL', 'JUnit', 'Docker', 'Kubernates', 'OOPS', 'Gradle', 'Spring', 'GIT',
    'J2Ee', 'HTML', 'CSS', 'AWS', 'Swagger'
]
search_input = driver.find_element(By.XPATH, '//input[@placeholder="Enter keyword / designation / companies"]')

# Input all keywords at once in the format: 'keyword1, keyword2, keyword3'
search_input.clear()
search_input.send_keys(', '.join(keywords) + ', ')

# # Select each keyword from dropdown options
# for kw in keywords:
#     search_input.send_keys(kw)
#     time.sleep(1)
#     try:
#         # Wait for dropdown option with matching title and click it
#         kw_option = WebDriverWait(driver, 5).until(
#             EC.element_to_be_clickable((By.XPATH, f"//div[contains(@class, 'opt') and @title='{kw}']"))
#         )
#         kw_option.click()
#         time.sleep(1)
#     except Exception as e:
#         print(f"Could not select keyword '{kw}': {e}")


# Fill experience field using JavaScript and verify

# Select experience from dropdown using Selenium
try:
    exp_input = driver.find_element(By.ID, 'experienceDD')
    exp_input.click()
    time.sleep(1)
    # Wait for dropdown option with <span>3 years</span> and click it

    exp_option = WebDriverWait(driver, 5).until(
        EC.element_to_be_clickable((By.XPATH, "//ul[contains(@class, 'suggestion-list') or contains(@class, 'dropdown')]/li[.//span[text()='3 years']]") )
    )
    exp_option.click()
    time.sleep(1)
except Exception as e:
    print(f"Could not select experience from dropdown: {e}")

# Fill location field using JavaScript and verify
driver.execute_script("document.querySelector('input[placeholder=\"Enter location\"]').value = 'Bengaluru, Kolkata, Hyderabad, Pune';")
time.sleep(1)

# Click Search icon
search_icon = driver.find_element(By.CLASS_NAME, 'ni-gnb-icn-search')

driver.execute_script("arguments[0].click();", search_icon)
time.sleep(7)

# Find job results and apply to all jobs

while True:
    jobs = driver.find_elements(By.XPATH, "//a[contains(@href, '/job-listings-')]")
    if jobs:
        for job in jobs:
            # Open job link in a new window
            job_url = job.get_attribute('href')
            driver.execute_script(f"window.open('{job_url}', '_blank', 'noopener,noreferrer,width=1200,height=800');")
            time.sleep(2)
            # Switch to new window
            driver.switch_to.window(driver.window_handles[-1])
            time.sleep(3)
            # Check experience on job detail page
            try:
                exp_span = driver.find_element(By.XPATH, "//div[contains(@class, 'exp')]/span")
                exp_text = exp_span.text.strip()
                import re
                match = re.search(r'(\d+)\s*-\s*(\d+)', exp_text)
                if match:
                    min_exp = int(match.group(1))
                    max_exp = int(match.group(2))
                    if not (1 <= min_exp <= 4 or 1 <= max_exp <= 4):
                        print(f'Skipped job with experience {exp_text}')
                        driver.close()
                        driver.switch_to.window(driver.window_handles[0])
                        time.sleep(2)
                        continue
            except Exception:
                print('Could not read experience, skipping job.')
                driver.close()
                driver.switch_to.window(driver.window_handles[0])
                time.sleep(2)
                continue
            # Check for external apply link
            try:
                external_apply = driver.find_elements(By.XPATH, "//*[contains(text(), 'Apply on company website') or contains(text(), 'Apply on external site') or contains(text(), 'Apply on company site')]")
                if external_apply:
                    print('Skipped external apply job.')
                    driver.close()
                    driver.switch_to.window(driver.window_handles[0])
                    time.sleep(2)
                    continue
            except Exception:
                pass
            # Try to find and click the Apply button
            try:
                apply_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Apply') or contains(text(), 'Apply Now')]")
                driver.execute_script("arguments[0].click();", apply_btn)
                time.sleep(3)  # Wait for confirmation
                print(f"Applied successfully: {job_url}")
            except Exception:
                print('Apply button not found.')
            
            # Handle chatbot if it appears
            try:
                # Wait for chatbot to appear
                WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.CLASS_NAME, 'chatbot_MessageContainer'))
                )
                print('Chatbot detected. Handling chatbot questions...')
                
                # Answer expected CTC question
                ctc_input = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.ID, 'userInput__jpqjq9vzfInputBox'))
                )
                ctc_input.send_keys("15")
                
                # Click save button
                save_btn = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "#sendMsg__jpqjq9vzfInputBox .sendMsg"))
                )
                save_btn.click()
                time.sleep(2)
                
                print('Successfully handled chatbot questions')
                
            except Exception as e:
                print(f'No chatbot or error handling chatbot: {e}')
            
            # Close the tab and switch back
            driver.close()
            driver.switch_to.window(driver.window_handles[0])
            time.sleep(2)
    else:
        print('No jobs found.')
        break
    # Pagination: look for Next button
    try:
        next_btn = driver.find_element(By.XPATH, "//a[contains(@class, 'styles_btn-secondary__2AsIP') and span[text()='Next']]")
        if next_btn.is_enabled():
            driver.execute_script("arguments[0].click();", next_btn)
            time.sleep(5)
        else:
            print('Next button not enabled, ending pagination.')
            break
    except Exception:
        print('Next button not found, ending pagination.')
        break