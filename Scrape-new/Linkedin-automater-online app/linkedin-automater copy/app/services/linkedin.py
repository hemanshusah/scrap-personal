from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import time
import random
from datetime import datetime
from typing import Dict, Optional

class LinkedInAutomater:
    def __init__(self):
        self.driver = None
        self.wait_time = random.uniform(2, 4)
        self.connected_profiles = []
        
    def initialize_driver(self):
        """Initialize the Selenium WebDriver"""
        options = webdriver.ChromeOptions()
        options.add_argument('--disable-notifications')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        # Add headless mode for production
        # options.add_argument('--headless')
        self.driver = webdriver.Chrome(options=options)
        self.driver.maximize_window()
        
    def login(self, email: str, password: str) -> bool:
        """Login to LinkedIn"""
        try:
            self.driver.get('https://www.linkedin.com/login')
            
            email_field = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "username"))
            )
            email_field.send_keys(email)
            
            password_field = self.driver.find_element(By.ID, "password")
            password_field.send_keys(password)
            
            login_button = self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
            login_button.click()
            
            time.sleep(self.wait_time)
            return True
            
        except Exception as e:
            print(f"Login failed: {str(e)}")
            return False

    def is_premium_profile(self, profile_element) -> bool:
        """Check if profile is premium"""
        try:
            premium_indicators = profile_element.find_elements(By.CSS_SELECTOR, 
                "span.premium-icon, span.gold-badge, span.premium-badge")
            return len(premium_indicators) > 0
        except:
            return False

    def get_profile_data(self, profile_element) -> Optional[Dict]:
        """Extract profile data"""
        try:
            name_elem = profile_element.find_element(By.CSS_SELECTOR, 
                "span.entity-result__title-text a, span.entity-result__title-line a")
            name = name_elem.text.strip().split('\n')[0]

            company = "Not specified"
            try:
                company_elem = profile_element.find_element(By.CSS_SELECTOR, 
                    "div.entity-result__primary-subtitle, div.entity-result__secondary-subtitle")
                company = company_elem.text.strip()
            except NoSuchElementException:
                pass

            profile_link = name_elem.get_attribute("href").split('?')[0]

            return {
                "name": name,
                "company": company,
                "profile_url": profile_link,
                "is_premium": self.is_premium_profile(profile_element),
                "connection_time": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            print(f"Error extracting profile data: {str(e)}")
            return None

    def send_connection_requests(self, keywords: str, connection_note: str, max_requests: int = 10) -> Dict:
        """Send connection requests"""
        try:
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={keywords}"
            self.driver.get(search_url)
            time.sleep(self.wait_time)
        
            requests_sent = 0
            skipped_premium = 0
            page = 1
            
            while requests_sent < max_requests:
                if page > 1:
                    self.driver.refresh()
                    time.sleep(self.wait_time)
            
                search_results = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "li.reusable-search__result-container"))
                )
            
                for result in search_results:
                    if requests_sent >= max_requests:
                        break

                    try:
                        profile_data = self.get_profile_data(result)
                        if not profile_data:
                            continue

                        if profile_data["is_premium"]:
                            skipped_premium += 1
                            continue

                        connect_button = result.find_element(By.XPATH, 
                            ".//button[contains(@aria-label, 'Connect') or contains(@aria-label, 'connect')]")
                        
                        self.driver.execute_script("arguments[0].scrollIntoView(true);", connect_button)
                        time.sleep(self.wait_time)
                        connect_button.click()
                        time.sleep(self.wait_time)

                        # Handle connection note
                        try:
                            add_note_button = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.XPATH, 
                                    "//button[contains(.,'Add a note') or contains(@aria-label, 'Add a note')]"))
                            )
                            add_note_button.click()
                            time.sleep(self.wait_time)

                            note_field = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.ID, "custom-message"))
                            )
                            note_field.clear()
                            note_field.send_keys(connection_note)
                            time.sleep(self.wait_time)

                            send_button = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.XPATH, 
                                    "//button[contains(.,'Send')]"))
                            )
                            send_button.click()
                            
                        except TimeoutException:
                            # If "Add a note" is not available, just send the request
                            send_button = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.XPATH, 
                                    "//button[contains(.,'Send') or contains(.,'Connect')]"))
                            )
                            send_button.click()

                        self.connected_profiles.append(profile_data)
                        requests_sent += 1
                        
                        # Random delay between requests
                        delay = random.uniform(45, 75)
                        time.sleep(delay)

                    except Exception as e:
                        print(f"Error processing profile: {str(e)}")
                        continue

                # Go to next page if needed
                if requests_sent < max_requests:
                    try:
                        next_button = self.driver.find_element(By.XPATH, 
                            f"//button[@aria-label='Page {page + 1}']")
                        self.driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                        time.sleep(self.wait_time)
                        next_button.click()
                        page += 1
                        time.sleep(3)
                    except NoSuchElementException:
                        break

            return {
                "sent": requests_sent,
                "skipped_premium": skipped_premium,
                "profiles": self.connected_profiles
            }

        except Exception as e:
            print(f"Error in send_connection_requests: {str(e)}")
            return {
                "sent": 0,
                "skipped_premium": 0,
                "profiles": []
            }

    def close(self):
        """Close the browser"""
        if self.driver:
            self.driver.quit()