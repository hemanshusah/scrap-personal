import tkinter as tk
from tkinter import messagebox, filedialog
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
    def __init__(self, status_callback=None):
        self.driver = None
        self.wait_time = random.uniform(2, 4)
        self.connected_profiles = []
        self.status_callback = status_callback
        
    def update_status(self, message):
        if self.status_callback:
            self.status_callback(message)
        print(message)  # Fallback for logging
        
    def initialize_driver(self):
        options = webdriver.ChromeOptions()
        options.add_argument('--disable-notifications')
        self.driver = webdriver.Chrome(options=options)
        self.driver.maximize_window()
        
    def login(self, email, password):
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
            
            # Wait for login to complete
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".feed-identity-module"))
                )
            except TimeoutException:
                raise Exception("Login failed - could not verify successful login")
                
            time.sleep(self.wait_time)
            return True
            
        except Exception as e:
            print(f"Login failed: {str(e)}")
            return False

    def get_profile_data(self, profile_element):
        """Extract profile data from the search result element."""
        try:
            # Get name with error handling
            name_elem = profile_element.find_element(By.CSS_SELECTOR, "span.entity-result__title-text")
            name_parts = name_elem.text.strip().split('\n')
            name = name_parts[0] if name_parts else "Unknown Name"

            # Get company
            company = "Not specified"
            try:
                company_elem = profile_element.find_element(By.CSS_SELECTOR, "div.entity-result__primary-subtitle")
                company = company_elem.text.strip()
            except NoSuchElementException:
                pass

            # Get profile URL
            profile_link = "Not available"
            try:
                link_elem = name_elem.find_element(By.CSS_SELECTOR, "a")
                profile_link = link_elem.get_attribute("href")
            except NoSuchElementException:
                pass

            return {
                "name": name,
                "company": company,
                "profile_url": profile_link,
                "connection_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        except Exception as e:
            print(f"Error extracting profile data: {str(e)}")
            return None
            
    def send_connection_requests(self, keywords, connection_note, max_requests=10):
        try:
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={keywords}"
            self.driver.get(search_url)
            time.sleep(self.wait_time)
        
            requests_sent = 0
            page = 1
        
            # Calculate timing
            total_seconds = 6 * 60 * 60  # 6 hours in seconds
            interval = total_seconds / max_requests if max_requests > 0 else 0
        
            self.update_status(f"Will send {max_requests} requests over 6 hours. Interval: {int(interval/60)} minutes")
        
            while requests_sent < max_requests:
                # Check for weekly limit
                if "You've reached the weekly invitation limit" in self.driver.page_source:
                    raise Exception("Weekly connection limit reached")
                    
                # Find all search results
                search_results = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "li.reusable-search__result-container"))
                )
            
                for result in search_results:
                    if requests_sent >= max_requests:
                        break

                    try:
                        # Get profile data before clicking connect
                        profile_data = self.get_profile_data(result)
                        if not profile_data:
                            continue

                        # Find and click connect button
                        try:
                            connect_button = WebDriverWait(result, 5).until(
                                EC.element_to_be_clickable((By.XPATH, ".//button[contains(.,'Connect')]"))
                            )
                        except TimeoutException:
                            continue  # Skip if no connect button found
                            
                        self.driver.execute_script("arguments[0].scrollIntoView();", connect_button)
                        time.sleep(self.wait_time)
                        connect_button.click()
                        time.sleep(self.wait_time)

                        try:
                            # Look for "Add a note" button
                            add_note_button = WebDriverWait(self.driver, 5).until(
                                EC.element_to_be_clickable((By.XPATH, "//button[contains(.,'Add a note')]"))
                            )
                            add_note_button.click()
                            time.sleep(self.wait_time)

                            # Add the custom note
                            note_field = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.ID, "custom-message"))
                            )
                            note_field.send_keys(connection_note)
                            time.sleep(self.wait_time)

                            # Click send
                            send_button = WebDriverWait(self.driver, 5).until(
                                EC.element_to_be_clickable((By.XPATH, "//button[contains(.,'Send')]"))
                            )
                            send_button.click()
                        except TimeoutException:
                            # If "Add a note" is not available, just send the request
                            send_button = WebDriverWait(self.driver, 5).until(
                                EC.element_to_be_clickable((By.XPATH, "//button[contains(.,'Send now')]"))
                            )
                            send_button.click()

                        # Store the profile data
                        self.connected_profiles.append(profile_data)
                        requests_sent += 1
                    
                        # Update status with time info
                        remaining_requests = max_requests - requests_sent
                        remaining_time = int((remaining_requests * interval) / 60)  # in minutes
                        self.update_status(f"Sent {requests_sent}/{max_requests} requests. {remaining_time} minutes remaining.")
                    
                        # Wait for the calculated interval before next request
                        if requests_sent < max_requests:
                            random_variation = random.uniform(-30, 30)  # ±30 seconds variation
                            wait_time = interval + random_variation
                            self.update_status(f"Waiting {int(wait_time/60)} minutes before next request...")
                            time.sleep(wait_time)

                    except Exception as e:
                        print(f"Error processing profile: {str(e)}")
                        # Don't use continue here as it's the last statement in the loop

                # Go to next page if needed
                if requests_sent < max_requests:
                    try:
                        next_button = WebDriverWait(self.driver, 5).until(
                            EC.element_to_be_clickable((By.XPATH, f"//button[@aria-label='Page {page + 1}']"))
                        )
                        next_button.click()
                        page += 1
                        time.sleep(self.wait_time)
                    except TimeoutException:
                        break

            return requests_sent

        except Exception as e:
            print(f"Error sending connection requests: {str(e)}")
            raise  # Re-raise the exception to be handled by the GUI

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
        self.root.geometry("600x800")
        
        # Set basic window configuration
        self.root.configure(bg='white')
        self.create_widgets()
        
    def create_widgets(self):
        # Create main container with padding
        container = tk.Frame(self.root, bg='white', padx=20, pady=20)
        container.pack(fill='both', expand=True)
        
        # Login Section
        tk.Label(container, text="Login Information", font=('Arial', 14, 'bold'), 
                bg='white').pack(pady=(0,10))
        
        tk.Label(container, text="Email:", bg='white').pack()
        self.email_entry = tk.Entry(container, width=40)
        self.email_entry.pack(pady=(0,10))
        
        tk.Label(container, text="Password:", bg='white').pack()
        self.password_entry = tk.Entry(container, show="*", width=40)
        self.password_entry.pack(pady=(0,20))
        
        tk.Button(container, text="Login", command=self.handle_login,
                 width=20).pack(pady=(0,20))
        
        # Connection Settings Section
        tk.Label(container, text="Connection Settings", font=('Arial', 14, 'bold'), 
                bg='white').pack(pady=(20,10))
        
        tk.Label(container, text="Search Keywords:", bg='white').pack()
        self.keywords_entry = tk.Entry(container, width=40)
        self.keywords_entry.pack(pady=(0,10))
        
        tk.Label(container, text="Connection Note:", bg='white').pack()
        self.note_entry = tk.Entry(container, width=40)
        self.note_entry.insert(0, "I'd like to connect with you on LinkedIn!")
        self.note_entry.pack(pady=(0,10))
        
        tk.Label(container, text="Max Requests:", bg='white').pack()
        self.max_requests_entry = tk.Entry(container, width=40)
        self.max_requests_entry.insert(0, "10")
        self.max_requests_entry.pack(pady=(0,20))
        
        tk.Button(container, text="Send Requests", 
                 command=self.handle_send_requests,
                 width=20).pack(pady=(0,20))
        
        # Export Section
        tk.Button(container, text="Export Connected Profiles", 
                 command=self.handle_export,
                 width=25).pack(pady=(0,20))
        
        # Status Section
        tk.Label(container, text="Status:", font=('Arial', 14, 'bold'), 
                bg='white').pack(pady=(20,5))
        self.status_label = tk.Label(container, text="Not logged in", 
                                   wraplength=400, bg='white')
        self.status_label.pack(pady=(0,20))
        
        # Quit Button
        tk.Button(container, text="Quit", 
                 command=self.quit_app,
                 width=20).pack(pady=(20,0))

    def handle_login(self):
        email = self.email_entry.get()
        password = self.password_entry.get()
        
        if not email or not password:
            messagebox.showerror("Error", "Please enter both email and password")
            return
            
        try:
            self.automater = LinkedInAutomater()
            self.automater.initialize_driver()
            if self.automater.login(email, password):
                self.status_label.config(text="Logged in successfully")
                messagebox.showinfo("Success", "Logged in to LinkedIn")
            else:
                self.status_label.config(text="Login failed")
                messagebox.showerror("Error", "Failed to login")
                
        except Exception as e:
            self.status_label.config(text="Login error")
            messagebox.showerror("Error", f"Login error: {str(e)}")
            
    def handle_send_requests(self):
        if not hasattr(self, 'automater'):
            messagebox.showerror("Error", "Please login first")
            return
            
        keywords = self.keywords_entry.get()
        connection_note = self.note_entry.get()
        
        try:
            max_requests = int(self.max_requests_entry.get())
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid number for max requests")
            return
            
        if not keywords:
            messagebox.showerror("Error", "Please enter search keywords")
            return
            
        try:
            requests_sent = self.automater.send_connection_requests(
                keywords, connection_note, max_requests)
            self.status_label.config(
                text=f"Sent {requests_sent} connection requests")
            messagebox.showinfo("Success", 
                              f"Sent {requests_sent} connection requests")
            
        except Exception as e:
            self.status_label.config(text=f"Error: {str(e)}")
            messagebox.showerror("Error", f"Error sending requests: {str(e)}")

    def handle_export(self):
        if not hasattr(self, 'automater') or not self.automater.connected_profiles:
            messagebox.showwarning("Warning", "No connection data to export")
            return

        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")],
                initialfile="linkedin_connections.csv"
            )
            
            if filename and self.automater.save_connected_profiles(filename):
                messagebox.showinfo("Success", "Successfully exported connection data")
            else:
                messagebox.showerror("Error", "Failed to export connection data")
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting data: {str(e)}")
            
    def quit_app(self):
        if hasattr(self, 'automater'):
            if self.automater.connected_profiles:
                if messagebox.askyesno("Export Data", 
                    "Would you like to export the connected profiles before quitting?"):
                    self.handle_export()
            self.automater.close()
        self.root.quit()
        
    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    try:
        app = LinkedInAutomaterGUI()
        app.run()
    except Exception as e:
        print(f"Fatal error: {str(e)}")