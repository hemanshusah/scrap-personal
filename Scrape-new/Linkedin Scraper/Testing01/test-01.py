import os
# Suppress deprecation warning
os.environ['TK_SILENCE_DEPRECATION'] = '1'

import tkinter as tk
from tkinter import messagebox, filedialog
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
import time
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
        # Add additional options for stability
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        # Initialize ChromeDriver using webdriver_manager
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=options)
        self.driver.maximize_window()
        
    def login(self, email, password):
        try:
            self.driver.get('https://www.linkedin.com/login')
            
            # Wait for email field and login
            email_field = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "username"))
            )
            email_field.clear()
            email_field.send_keys(email)
            
            # Find and fill password
            password_field = self.driver.find_element(By.ID, "password")
            password_field.clear()
            password_field.send_keys(password)
            
            # Click login button
            login_button = self.driver.find_element(By.CSS_SELECTOR, "[data-litms-control-urn='login-submit']")
            login_button.click()
            
            # Wait for successful login
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".feed-identity-module, .profile-rail-card"))
            )
            
            time.sleep(self.wait_time)
            return True
            
        except Exception as e:
            print(f"Login failed: {str(e)}")
            return False

    def send_connection_requests(self, keywords, connection_note, max_requests=10):
        try:
            # Encode keywords for URL
            from urllib.parse import quote
            encoded_keywords = quote(keywords)
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={encoded_keywords}&origin=GLOBAL_SEARCH_HEADER"
            self.driver.get(search_url)
            time.sleep(self.wait_time)
            
            requests_sent = 0
            page = 1
            
            # Calculate timing with some randomization
            base_interval = (6 * 60 * 60) / max_requests  # 6 hours divided by number of requests
            
            while requests_sent < max_requests:
                # Check for weekly limit
                if "You've reached the weekly invitation limit" in self.driver.page_source:
                    raise Exception("Weekly connection limit reached")
                
                # Wait for search results
                search_results = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "li.reusable-search__result-container"))
                )
                
                for result in search_results:
                    if requests_sent >= max_requests:
                        break
                        
                    try:
                        # Check if already connected or pending
                        if any(text in result.text.lower() for text in ['pending', 'following', 'connected']):
                            continue
                            
                        # Find connect button
                        connect_button = result.find_element(By.XPATH, ".//button[contains(.,'Connect')]")
                        
                        # Get profile data before clicking
                        profile_data = self.get_profile_data(result)
                        if not profile_data:
                            continue
                            
                        # Scroll to button and click
                        self.driver.execute_script("arguments[0].scrollIntoView();", connect_button)
                        time.sleep(1)
                        connect_button.click()
                        time.sleep(1)
                        
                        # Add note if possible
                        try:
                            add_note_button = WebDriverWait(self.driver, 3).until(
                                EC.element_to_be_clickable((By.XPATH, "//button[contains(.,'Add a note')]"))
                            )
                            add_note_button.click()
                            
                            note_field = WebDriverWait(self.driver, 3).until(
                                EC.presence_of_element_located((By.ID, "custom-message"))
                            )
                            note_field.send_keys(connection_note)
                            
                            send_button = WebDriverWait(self.driver, 3).until(
                                EC.element_to_be_clickable((By.XPATH, "//button[contains(.,'Send')]"))
                            )
                            send_button.click()
                        except TimeoutException:
                            # If no note option, just send
                            send_button = WebDriverWait(self.driver, 3).until(
                                EC.element_to_be_clickable((By.XPATH, "//button[contains(.,'Send now')]"))
                            )
                            send_button.click()
                            
                        # Record success
                        self.connected_profiles.append(profile_data)
                        requests_sent += 1
                        
                        # Random wait between requests
                        wait_time = base_interval + random.uniform(-30, 30)
                        self.update_status(f"Sent {requests_sent}/{max_requests} requests. Waiting {int(wait_time/60)} minutes...")
                        time.sleep(wait_time)
                        
                    except Exception as e:
                        print(f"Error processing profile: {str(e)}")
                        continue
                
                # Try next page if needed
                if requests_sent < max_requests:
                    try:
                        next_button = self.driver.find_element(By.XPATH, f"//button[@aria-label='Next']")
                        next_button.click()
                        page += 1
                        time.sleep(2)
                    except:
                        break
                        
            return requests_sent
            
        except Exception as e:
            print(f"Error sending connection requests: {str(e)}")
            raise

    def get_profile_data(self, profile_element):
        try:
            # Get name
            name_elem = profile_element.find_element(By.CSS_SELECTOR, ".entity-result__title-text a")
            name = name_elem.text.strip().split('\n')[0]
            
            # Get company
            company = "Not specified"
            try:
                company_elem = profile_element.find_element(By.CSS_SELECTOR, ".entity-result__primary-subtitle")
                company = company_elem.text.strip()
            except:
                pass
                
            # Get profile URL
            profile_url = name_elem.get_attribute("href").split("?")[0]
            
            return {
                "name": name,
                "company": company,
                "profile_url": profile_url,
                "connection_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        except Exception as e:
            print(f"Error extracting profile data: {str(e)}")
            return None

    def save_connected_profiles(self, filename):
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
        
        # Configure root window
        self.root.configure(bg='systemWindowBackgroundColor')
        self.root.geometry("600x800")
        
        # Create main frame with grid
        self.main_frame = tk.Frame(self.root)
        self.main_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        
        # Configure grid weights
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        
        self.create_widgets()
        
    def create_widgets(self):
        current_row = 0
        
        # Login Section
        tk.Label(self.main_frame, text="Email:").grid(row=current_row, column=0, sticky="w", pady=5)
        self.email_entry = tk.Entry(self.main_frame, width=40)
        self.email_entry.grid(row=current_row, column=1, sticky="ew", pady=5)
        
        current_row += 1
        tk.Label(self.main_frame, text="Password:").grid(row=current_row, column=0, sticky="w", pady=5)
        self.password_entry = tk.Entry(self.main_frame, show="*", width=40)
        self.password_entry.grid(row=current_row, column=1, sticky="ew", pady=5)
        
        current_row += 1
        tk.Button(self.main_frame, text="Login", command=self.handle_login, width=20).grid(
            row=current_row, column=0, columnspan=2, pady=10)
        
        current_row += 1
        tk.Label(self.main_frame, text="Search Keywords:").grid(row=current_row, column=0, sticky="w", pady=5)
        self.keywords_entry = tk.Entry(self.main_frame, width=40)
        self.keywords_entry.grid(row=current_row, column=1, sticky="ew", pady=5)
        
        current_row += 1
        tk.Label(self.main_frame, text="Connection Note:").grid(row=current_row, column=0, sticky="w", pady=5)
        self.note_entry = tk.Entry(self.main_frame, width=40)
        self.note_entry.insert(0, "I'd like to connect with you on LinkedIn!")
        self.note_entry.grid(row=current_row, column=1, sticky="ew", pady=5)
        
        current_row += 1
        tk.Label(self.main_frame, text="Max Requests:").grid(row=current_row, column=0, sticky="w", pady=5)
        self.max_requests_entry = tk.Entry(self.main_frame, width=40)
        self.max_requests_entry.insert(0, "10")
        self.max_requests_entry.grid(row=current_row, column=1, sticky="ew", pady=5)
        
        current_row += 1
        tk.Button(self.main_frame, text="Send Requests", 
                 command=self.handle_send_requests, width=20).grid(
            row=current_row, column=0, columnspan=2, pady=10)
        
        current_row += 1
        tk.Button(self.main_frame, text="Export Connected Profiles", 
                 command=self.handle_export, width=25).grid(
            row=current_row, column=0, columnspan=2, pady=10)
        
        current_row += 1
        self.status_label = tk.Label(self.main_frame, text="Not logged in", wraplength=400)
        self.status_label.grid(row=current_row, column=0, columnspan=2, pady=10)
        
        current_row += 1
        tk.Button(self.main_frame, text="Quit", 
                 command=self.quit_app, width=20).grid(
            row=current_row, column=0, columnspan=2, pady=10)
        
    def handle_login(self):
        email = self.email_entry.get()
        password = self.password_entry.get()
        
        if not email or not password:
            messagebox.showerror("Error", "Please enter both email and password")
            return
            
        try:
            self.automater = LinkedInAutomater(
                status_callback=lambda msg: self.status_label.config(text=msg))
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
            self.status_label.config(text=f"Sent {requests_sent} connection requests")
            messagebox.showinfo("Success", f"Sent {requests_sent} connection requests")
            
        except Exception as e:
            self.status_label.config(text=f"Error: {str(e)}")
            messagebox.showerror("Error", f"Error sending requests: {str(e)}")
            
        finally:
            if hasattr(self, 'automater') and self.automater.connected_profiles:
                self.handle_export()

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
        try:
            if hasattr(self, 'automater'):
                if self.automater.connected_profiles:
                    if messagebox.askyesno("Export Data", 
                        "Would you like to export the connected profiles before quitting?"):
                        self.handle_export()
                self.automater.close()
        except Exception as e:
            print(f"Error during cleanup: {str(e)}")
        finally:
            self.root.destroy()  # Changed from quit() to destroy()
        
    def run(self):
        try:
            # Center the window on screen
            self.root.update_idletasks()
            width = self.root.winfo_width()
            height = self.root.winfo_height()
            x = (self.root.winfo_screenwidth() // 2) - (width // 2)
            y = (self.root.winfo_screenheight() // 2) - (height // 2)
            self.root.geometry(f'{width}x{height}+{x}+{y}')
            
            # Handle window close button
            self.root.protocol("WM_DELETE_WINDOW", self.quit_app)
            
            # Start the main loop
            self.root.mainloop()
        except Exception as e:
            print(f"Error running application: {str(e)}")
            self.quit_app()

if __name__ == "__main__":
    try:
        app = LinkedInAutomaterGUI()
        app.run()
    except Exception as e:
        print(f"Fatal error: {str(e)}")
