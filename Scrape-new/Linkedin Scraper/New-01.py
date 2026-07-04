
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import time
import json
import random
import csv
from datetime import datetime

class LinkedInAutomater:
    def __init__(self):
        self.driver = None
        self.wait_time = random.uniform(2, 4)
        self.connected_profiles = []  # Store profiles we've connected with
        
    def initialize_driver(self):
        options = webdriver.ChromeOptions()
        options.add_argument('--disable-notifications')
        self.driver = webdriver.Chrome(options=options)
        self.driver.maximize_window()
        
    def login(self, email, password):
        try:
            self.driver.get('https://www.linkedin.com/login')
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "username"))
            ).send_keys(email)

            self.driver.find_element(By.ID, "password").send_keys(password)
            self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

            # Check for successful login
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "nav.global-nav"))
            )
            print("Logged in successfully.")
            return True
        except TimeoutException:
            print("Login timeout: Check credentials or network connection.")
            return False
        except Exception as e:
            print(f"Unexpected error during login: {str(e)}")
            return False


    def get_profile_data(self, profile_element):
        """Extract profile data from the search result element."""
        try:
            # Get name using updated selectors
            name_elem = profile_element.find_element(By.CSS_SELECTOR, 
                "span.entity-result__title-text a, span.entity-result__title-line a")
            name = name_elem.text.strip().split('\n')[0]  # Remove connection degree

            # Get company with fallback selectors
            company = "Not specified"
            try:
                company_elem = profile_element.find_element(By.CSS_SELECTOR, 
                    "div.entity-result__primary-subtitle, div.entity-result__secondary-subtitle")
                company = company_elem.text.strip()
            except NoSuchElementException:
                pass

            # Get profile URL
            try:
                profile_link = name_elem.get_attribute("href")
                # Clean the URL to remove tracking parameters
                if '?' in profile_link:
                    profile_link = profile_link.split('?')[0]
            except:
                profile_link = "Not available"

            profile_data = {
                "name": name,
                "company": company,
                "profile_url": profile_link,
                "connection_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        
            print(f"Extracted profile data: {profile_data}")
            return profile_data
        
        except Exception as e:
            print(f"Error extracting profile data: {str(e)}")
            return None
            
    def send_connection_requests(self, keywords, connection_note, max_requests=10):
     #Send connection requests spread over 6 hours."""
        try:
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={keywords}"
            self.driver.get(search_url)
            time.sleep(self.wait_time)
        
            requests_sent = 0
            page = 1
        
            # Calculate timing
            total_seconds = 4 * 60 * 60  # 4 hours in seconds
            interval = total_seconds / max_requests if max_requests > 0 else 0
        
            print(f"Will send {max_requests} requests over 6 hours. Interval: {int(interval/60)} minutes")
        
            while requests_sent < max_requests:
                # Refresh the page to get new results if needed
                if page > 1:
                    self.driver.refresh()
                    time.sleep(self.wait_time)
            
                # Wait for search results to load
                search_results = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "li.reusable-search__result-container"))
                )
            
                for result in search_results:
                    if requests_sent >= max_requests:
                        break

                    try:
                        # Check if connect button exists for this result
                        try:
                            connect_button = result.find_element(By.XPATH, 
                                ".//button[contains(@aria-label, 'Connect') or contains(@aria-label, 'connect')]")
                        except NoSuchElementException:
                            print("No connect button found for this profile, skipping...")
                            continue

                        # Get profile data before clicking connect
                        profile_data = self.get_profile_data(result)
                        if not profile_data:
                            print("Couldn't get profile data, skipping...")
                            continue

                        # Scroll to and click connect button
                        self.driver.execute_script("arguments[0].scrollIntoView(true);", connect_button)
                        time.sleep(self.wait_time)
                    
                        # Try to click with JavaScript if regular click fails
                        try:
                            connect_button.click()
                        except:
                            self.driver.execute_script("arguments[0].click();", connect_button)
                    
                        time.sleep(self.wait_time)

                        # Handle the connection note
                        try:
                            # Look for "Add a note" button
                            add_note_button = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.XPATH, 
                                    "//button[contains(.,'Add a note') or contains(@aria-label, 'Add a note')]"))
                            )
                        
                            # Click add note button using JavaScript
                            self.driver.execute_script("arguments[0].click();", add_note_button)
                            time.sleep(self.wait_time)

                            # Add the custom note
                            note_field = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.ID, "custom-message"))
                            )
                            note_field.clear()
                            note_field.send_keys(connection_note)
                            time.sleep(self.wait_time)

                            # Click send button
                            send_button = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.XPATH, 
                                    "//button[contains(.,'Send') and not(contains(.,'Send later'))]"))
                            )
                            send_button.click()
                        
                        except TimeoutException:
                            # If "Add a note" is not available, just send the request
                            send_button = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.XPATH, 
                                    "//button[contains(.,'Send') or contains(.,'Connect')]"))
                            )
                            send_button.click()

                        print(f"Successfully sent connection request to: {profile_data['name']}")
                    
                        # Store the profile data
                        self.connected_profiles.append(profile_data)
                        requests_sent += 1
                    
                        # Print status update
                        remaining_requests = max_requests - requests_sent
                        remaining_time = int((remaining_requests * interval) / 10)  # in minutes
                        print(f"Sent {requests_sent}/{max_requests} requests. {remaining_time} minutes remaining.")
                    
                        # Wait for the calculated interval before next request
                        if requests_sent < max_requests:
                            random_variation = random.uniform(-30, 30)  # ±30 seconds variation
                            wait_time = interval + random_variation
                            print(f"Waiting {int(wait_time/60)} minutes before next request...")
                            time.sleep(wait_time)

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
                        time.sleep(3)  # Wait for new page to load
                    except NoSuchElementException:
                        print("No more pages available")
                        break

            print(f"Completed sending connection requests. Total sent: {requests_sent}")
            return requests_sent

        except Exception as e:
            print(f"Error in send_connection_requests: {str(e)}")
            return 0

    def save_connected_profiles(self, filename):
        """Save connected profiles to a CSV file."""
        if not self.connected_profiles:
            return False

        try:
            with open(filename, 'w', newline='', encoding='utf-8') as file:
                writer = csv.DictWriter(file, fieldnames=["name", "company", "profile_url", "connection_time"])
                writer.writeheader()
                writer.writerows(self.connected_profiles)
            return True
        except Exception as e:
            print(f"Error saving profiles: {str(e)}")
            return False

    def close(self):
        if self.driver:
            self.driver.quit()

class LinkedInAutomaterGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("LinkedIn Automater")
        self.root.geometry("500x700")
        
        self.automater = LinkedInAutomater()
        self.create_widgets()
        
    def create_widgets(self):
        # Login Frame
        login_frame = ttk.LabelFrame(self.root, text="Login", padding="10")
        login_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(login_frame, text="Email:").pack(fill="x")
        self.email_var = tk.StringVar()
        ttk.Entry(login_frame, textvariable=self.email_var).pack(fill="x")
        
        ttk.Label(login_frame, text="Password:").pack(fill="x")
        self.password_var = tk.StringVar()
        ttk.Entry(login_frame, textvariable=self.password_var, show="*").pack(fill="x")
        
        ttk.Button(login_frame, text="Login", command=self.handle_login).pack(pady=5)
        
        # Connection Request Frame
        request_frame = ttk.LabelFrame(self.root, text="Send Connection Requests", padding="10")
        request_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(request_frame, text="Search Keywords:").pack(fill="x")
        self.keywords_var = tk.StringVar()
        ttk.Entry(request_frame, textvariable=self.keywords_var).pack(fill="x")
        
        ttk.Label(request_frame, text="Connection Note:").pack(fill="x")
        self.note_var = tk.StringVar(value="I'd like to connect with you on LinkedIn!")
        note_entry = ttk.Entry(request_frame, textvariable=self.note_var)
        note_entry.pack(fill="x")
        
        ttk.Label(request_frame, text="Max Requests:").pack(fill="x")
        self.max_requests_var = tk.StringVar(value="10")
        ttk.Entry(request_frame, textvariable=self.max_requests_var).pack(fill="x")
        
        ttk.Button(request_frame, text="Send Requests", 
                  command=self.handle_send_requests).pack(pady=5)

        # Export Frame
        export_frame = ttk.LabelFrame(self.root, text="Export Data", padding="10")
        export_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Button(export_frame, text="Export Connected Profiles", 
                  command=self.handle_export).pack(pady=5)
        
        # Status Frame
        status_frame = ttk.LabelFrame(self.root, text="Status", padding="10")
        status_frame.pack(fill="x", padx=10, pady=5)
        
        self.status_var = tk.StringVar(value="Not logged in")
        ttk.Label(status_frame, textvariable=self.status_var).pack(fill="x")
        
        # Quit Button
        ttk.Button(self.root, text="Quit", command=self.quit_app).pack(pady=10)
        
    def handle_login(self):
        email = self.email_var.get()
        password = self.password_var.get()
         
        if not email or not password:
            messagebox.showerror("Error", "Please enter both email and password")
            return
            
        try:
            self.automater.initialize_driver()
            if self.automater.login(email, password):
                self.status_var.set("Logged in successfully")
                messagebox.showinfo("Success", "Logged in to LinkedIn")
            else:
                self.status_var.set("Login failed")
                messagebox.showerror("Error", "Failed to login")
                
        except Exception as e:
            self.status_var.set("Login error")
            messagebox.showerror("Error", f"Login error: {str(e)}")
            
    def handle_send_requests(self):
        if not self.automater.driver:
            messagebox.showerror("Error", "Please login first")
            return
            
        keywords = self.keywords_var.get()
        connection_note = self.note_var.get()
        
        try:
            max_requests = int(self.max_requests_var.get())
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid number for max requests")
            return
            
        if not keywords:
            messagebox.showerror("Error", "Please enter search keywords")
            return
            
        try:
            requests_sent = self.automater.send_connection_requests(keywords, connection_note, max_requests)
            self.status_var.set(f"Sent {requests_sent} connection requests")
            messagebox.showinfo("Success", f"Sent {requests_sent} connection requests")
            
        except Exception as e:
            self.status_var.set("Error sending requests")
            messagebox.showerror("Error", f"Error sending requests: {str(e)}")

    def handle_export(self):
        """Handle exporting connected profiles to CSV."""
        if not self.automater.connected_profiles:
            messagebox.showwarning("Warning", "No connection data to export")
            return

        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")],
                initialfile="linkedin_connections.csv"
            )
            
            if filename:
                if self.automater.save_connected_profiles(filename):
                    messagebox.showinfo("Success", "Successfully exported connection data")
                else:
                    messagebox.showerror("Error", "Failed to export connection data")
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting data: {str(e)}")
            
    def quit_app(self):
        if self.automater:
            self.automater.close()
        self.root.quit()
        
    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = LinkedInAutomaterGUI()
    app.run()