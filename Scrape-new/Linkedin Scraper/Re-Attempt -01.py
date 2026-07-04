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
        self.connected_profiles = []
        
    def initialize_driver(self):
        options = webdriver.ChromeOptions()
        options.add_argument('--disable-notifications')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--disable-extensions')
        options.add_experimental_option('excludeSwitches', ['enable-automation'])
        options.add_experimental_option('useAutomationExtension', False)
        self.driver = webdriver.Chrome(options=options)
        self.driver.maximize_window()
        
        # Execute CDP commands to prevent detection
        self.driver.execute_cdp_cmd('Network.setUserAgentOverride', {
            "userAgent": 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
    def login(self, email, password):
        try:
            self.driver.get('https://www.linkedin.com/login')
            time.sleep(self.wait_time)
            
            email_field = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.ID, "username"))
            )
            email_field.clear()
            email_field.send_keys(email)
            time.sleep(random.uniform(0.5, 1.5))
            
            password_field = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.ID, "password"))
            )
            password_field.clear()
            password_field.send_keys(password)
            time.sleep(random.uniform(0.5, 1.5))
            
            login_button = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit']"))
            )
            login_button.click()
            
            # Verify login success
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".feed-shared-update-v2,.authentication-outlet"))
            )
            
            return True
            
        except Exception as e:
            print(f"Login failed: {str(e)}")
            return False

    def get_profile_data(self, profile_element):
        try:
            name = ""
            try:
                name_elem = WebDriverWait(profile_element, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 
                        "span.entity-result__title-text a, span.entity-result__title-line a, .app-aware-link span"))
                )
                name = name_elem.text.strip().split('\n')[0]
            except:
                print("Could not find name element")
                return None

            company = "Not specified"
            company_selectors = [
                "div.entity-result__primary-subtitle",
                "div.entity-result__secondary-subtitle",
                ".entity-result__summary"
            ]
            
            for selector in company_selectors:
                try:
                    company_elem = profile_element.find_element(By.CSS_SELECTOR, selector)
                    company = company_elem.text.strip()
                    if company:
                        break
                except:
                    continue

            profile_link = "Not available"
            try:
                link_elem = profile_element.find_element(By.CSS_SELECTOR, 
                    "span.entity-result__title-text a, span.entity-result__title-line a, .app-aware-link")
                profile_link = link_elem.get_attribute("href")
                if '?' in profile_link:
                    profile_link = profile_link.split('?')[0]
            except:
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
            encoded_keywords = '+'.join(keywords.split())
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={encoded_keywords}&origin=GLOBAL_SEARCH_HEADER"
            self.driver.get(search_url)
            time.sleep(random.uniform(3, 5))
            
            requests_sent = 0
            page = 1
            
            base_interval = (4 * 60 * 60) / max_requests
            
            while requests_sent < max_requests:
                search_results = None
                retry_count = 0
                while retry_count < 3:
                    try:
                        search_results = WebDriverWait(self.driver, 10).until(
                            EC.presence_of_all_elements_located((By.CSS_SELECTOR, 
                                "li.reusable-search__result-container"))
                        )
                        break
                    except TimeoutException:
                        retry_count += 1
                        self.driver.refresh()
                        time.sleep(random.uniform(2, 4))
                
                if not search_results:
                    print("Failed to load search results after retries")
                    break

                for result in search_results:
                    if requests_sent >= max_requests:
                        break

                    try:
                        self.driver.execute_script(
                            "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", 
                            result
                        )
                        time.sleep(random.uniform(1, 2))

                        connect_button = None
                        button_selectors = [
                            ".artdeco-button--secondary",
                            "button[aria-label*='Connect']",
                            "button[aria-label*='connect']",
                            ".connect-button"
                        ]
                        
                        for selector in button_selectors:
                            try:
                                connect_button = result.find_element(By.CSS_SELECTOR, selector)
                                if "Connect" in connect_button.text or "connect" in connect_button.get_attribute("aria-label"):
                                    break
                            except:
                                continue
                        
                        if not connect_button:
                            print("No connect button found")
                            continue

                        profile_data = self.get_profile_data(result)
                        if not profile_data:
                            continue

                        retry_count = 0
                        while retry_count < 3:
                            try:
                                connect_button.click()
                                break
                            except:
                                retry_count += 1
                                time.sleep(1)
                                try:
                                    self.driver.execute_script("arguments[0].click();", connect_button)
                                    break
                                except:
                                    pass

                        time.sleep(random.uniform(1, 2))

                        try:
                            add_note_button = WebDriverWait(self.driver, 5).until(
                                EC.element_to_be_clickable((By.CSS_SELECTOR, 
                                    "button[aria-label*='Add a note']"))
                            )
                            add_note_button.click()
                            time.sleep(random.uniform(1, 2))

                            note_field = WebDriverWait(self.driver, 5).until(
                                EC.element_to_be_clickable((By.ID, "custom-message"))
                            )
                            note_field.clear()
                            
                            for char in connection_note:
                                note_field.send_keys(char)
                                time.sleep(random.uniform(0.1, 0.3))

                            time.sleep(random.uniform(1, 2))

                            send_button = WebDriverWait(self.driver, 5).until(
                                EC.element_to_be_clickable((By.CSS_SELECTOR, 
                                    "button[aria-label*='Send now']"))
                            )
                            send_button.click()

                        except TimeoutException:
                            try:
                                send_button = WebDriverWait(self.driver, 5).until(
                                    EC.element_to_be_clickable((By.CSS_SELECTOR, 
                                        "button[aria-label*='Send now'], button[aria-label*='Connect']"))
                                )
                                send_button.click()
                            except:
                                print("Could not find send button")
                                continue

                        self.connected_profiles.append(profile_data)
                        requests_sent += 1
                        
                        if requests_sent < max_requests:
                            wait_time = base_interval + random.uniform(-60, 60)
                            print(f"Waiting {int(wait_time/60)} minutes before next request...")
                            time.sleep(wait_time)

                    except Exception as e:
                        print(f"Error processing profile: {str(e)}")
                        continue

                if requests_sent < max_requests:
                    try:
                        next_button = WebDriverWait(self.driver, 5).until(
                            EC.element_to_be_clickable((By.CSS_SELECTOR, 
                                f"button[aria-label='Page {page + 1}']"))
                        )
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth'});", next_button)
                        time.sleep(random.uniform(1, 2))
                        next_button.click()
                        page += 1
                        time.sleep(random.uniform(3, 5))
                    except:
                        print("No more pages available")
                        break

            return requests_sent

        except Exception as e:
            print(f"Error in send_connection_requests: {str(e)}")
            return 0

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
        ttk.Entry(request_frame, textvariable=self.note_var).pack(fill="x")
        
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
            # Update status before starting
            self.status_var.set("Sending connection requests...")
            self.root.update()
            
            requests_sent = self.automater.send_connection_requests(keywords, connection_note, max_requests)
            self.status_var.set(f"Sent {requests_sent} connection requests")
            messagebox.showinfo("Success", f"Sent {requests_sent} connection requests")
            
        except Exception as e:
            self.status_var.set("Error sending requests")
            messagebox.showerror("Error", f"Error sending requests: {str(e)}")

    def handle_export(self):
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
        self.root.protocol("WM_DELETE_WINDOW", self.quit_app)  # Handle window close button
        self.root.mainloop()

if __name__ == "__main__":
    app = LinkedInAutomaterGUI()
    app.run()