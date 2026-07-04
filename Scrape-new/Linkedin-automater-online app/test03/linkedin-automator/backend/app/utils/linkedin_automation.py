# app/utils/linkedin_automation.py
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from datetime import datetime, timedelta
import time
import random
from ..models import db
from ..models.connection_log import ConnectionLog

def check_connection_limits(user_id):
    """Check if user has reached connection limits"""
    now = datetime.utcnow()
    twelve_hours_ago = now - timedelta(hours=12)
    
    # Check connections made in last 12 hours
    recent_connections = ConnectionLog.query.filter(
        ConnectionLog.user_id == user_id,
        ConnectionLog.created_at >= twelve_hours_ago
    ).count()
    
    # 30 connections per 12 hours limit
    if recent_connections >= 30:
        cooldown_ends = twelve_hours_ago + timedelta(hours=12)
        return False, cooldown_ends
    
    return True, None

def format_connection_message(template, name):
    """Format connection message with target's name"""
    return template.replace('{name}', name)

class LinkedInAutomation:
    _instance = None
    _is_logged_in = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(LinkedInAutomation, cls).__new__(cls)
            cls._instance.driver = None
            cls._instance.wait_time = random.uniform(2, 4)
        return cls._instance
    
    def initialize_driver(self):
        """Initialize the Chrome driver with appropriate options"""
        if not self.driver:
            options = webdriver.ChromeOptions()
            options.add_argument('--disable-notifications')
            self.driver = webdriver.Chrome(options=options)
            self.driver.maximize_window()
    
    def login(self, email, password):
        """Login to LinkedIn account"""
        if self._is_logged_in:
            return True
            
        try:
            self.driver.get('https://www.linkedin.com/login')
            time.sleep(self.wait_time)
            
            email_field = self.driver.find_element(By.ID, "username")
            password_field = self.driver.find_element(By.ID, "password")
            
            email_field.send_keys(email)
            password_field.send_keys(password)
            
            login_button = self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
            login_button.click()
            
            time.sleep(self.wait_time)
            self._is_logged_in = True
            return True
            
        except Exception as e:
            print(f"Login error: {str(e)}")
            return False
    
    def search_profiles(self, keywords, location=None):
        """Search for profiles based on keywords and location"""
        try:
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={keywords}"
            if location:
                search_url += f"&location={location}"
            
            self.driver.get(search_url)
            time.sleep(self.wait_time)
            
            profiles = []
            page = 1
            max_pages = 3  # Limit to 3 pages for safety
            
            while page <= max_pages:
                try:
                    # Wait for search results to load
                    WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.CLASS_NAME, "reusable-search__result-container"))
                    )
                    
                    # Find all profile cards
                    profile_cards = self.driver.find_elements(By.CLASS_NAME, "reusable-search__result-container")
                    
                    for card in profile_cards:
                        try:
                            profile = {}
                            
                            # Get name and profile URL
                            name_elem = card.find_element(By.CSS_SELECTOR, "span.entity-result__title-text a")
                            profile['name'] = name_elem.text.strip().split('\n')[0]
                            profile['profile_url'] = name_elem.get_attribute("href").split('?')[0]
                            
                            # Get title/designation
                            try:
                                title_elem = card.find_element(By.CSS_SELECTOR, "div.entity-result__primary-subtitle")
                                profile['title'] = title_elem.text.strip()
                            except:
                                profile['title'] = ""
                            
                            # Get company
                            try:
                                company_elem = card.find_element(By.CSS_SELECTOR, "div.entity-result__secondary-subtitle")
                                profile['company'] = company_elem.text.strip()
                            except:
                                profile['company'] = ""
                            
                            # Get location
                            try:
                                location_elem = card.find_element(By.CSS_SELECTOR, "div.entity-result__tertiary-subtitle")
                                profile['location'] = location_elem.text.strip()
                            except:
                                profile['location'] = ""
                            
                            # Only add if we got at least the name and URL
                            if profile['name'] and profile['profile_url']:
                                profiles.append(profile)
                            
                        except Exception as e:
                            print(f"Error extracting profile data: {str(e)}")
                            continue
                    
                    # Check if there's a next page
                    try:
                        next_button = self.driver.find_element(By.XPATH, f"//button[@aria-label='Page {page + 1}']")
                        next_button.click()
                        page += 1
                        time.sleep(random.uniform(3, 5))
                    except NoSuchElementException:
                        break
                        
                except TimeoutException:
                    print("Timeout waiting for search results")
                    break
                    
            print(f"Found {len(profiles)} profiles")
            return profiles
            
        except Exception as e:
            print(f"Search error: {str(e)}")
            return []

    def get_profile_info(self, profile_url):
        """Get detailed information from a profile page"""
        try:
            if not profile_url:
                return None
                
            self.driver.get(profile_url)
            time.sleep(self.wait_time)
            
            # Wait for profile content to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CLASS_NAME, "pv-text-details__left-panel"))
            )
            
            # Get name
            try:
                name = self.driver.find_element(By.CLASS_NAME, "text-heading-xlarge").text.strip()
            except:
                name = "Unknown Name"
            
            # Get designation/title
            try:
                designation = self.driver.find_element(By.CLASS_NAME, "text-body-medium").text.strip()
            except:
                designation = ""
            
            # Get company
            try:
                company = self.driver.find_elements(By.CLASS_NAME, "pv-text-details__right-panel-item")[0].text.strip()
            except:
                company = ""
            
            # Get location
            try:
                location = self.driver.find_element(By.CLASS_NAME, "pv-text-details__left-panel").text.split('\n')[-1]
            except:
                location = ""
            
            return {
                'name': name,
                'designation': designation,
                'company': company,
                'location': location,
                'profile_url': profile_url
            }
            
        except Exception as e:
            print(f"Error getting profile info: {str(e)}")
            return None

    def send_connection_request(self, profile_url, message=None):
        """Send a connection request to a profile"""
        try:
            self.driver.get(profile_url)
            time.sleep(self.wait_time)
            
            # Find and click connect button
            connect_button = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//button[contains(@aria-label, 'Connect') or contains(@aria-label, 'connect')]"))
            )
            connect_button.click()
            time.sleep(1)
            
            if message:
                try:
                    # Click 'Add a note' button
                    add_note_button = WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((By.XPATH, "//button[contains(.,'Add a note') or contains(@aria-label, 'Add a note')]"))
                    )
                    add_note_button.click()
                    time.sleep(1)
                    
                    # Enter custom message
                    message_field = self.driver.find_element(By.ID, "custom-message")
                    message_field.send_keys(message)
                    time.sleep(1)
                except:
                    print("Couldn't add note, sending without message")
            
            # Click send button
            send_button = WebDriverWait(self.driver, 5).until(
                EC.presence_of_element_located((By.XPATH, "//button[contains(.,'Send') and not(contains(.,'Send later'))]"))
            )
            send_button.click()
            
            return True
            
        except Exception as e:
            print(f"Connection request error: {str(e)}")
            return False

    def close(self):
        """Close the browser and clean up"""
        if self.driver:
            self.driver.quit()
            self.driver = None
            self._is_logged_in = False