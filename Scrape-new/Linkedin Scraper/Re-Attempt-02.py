import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (TimeoutException, 
                                      NoSuchElementException, 
                                      ElementClickInterceptedException,
                                      WebDriverException)
import time
import json
import random
import csv
import threading
import os
from datetime import datetime
from tkinter.scrolledtext import ScrolledText

# Configuration Constants
MAX_RETRIES = 3
BASE_DELAY = 2  # seconds
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
COOKIES_FILE = "linkedin_cookies.json"

class LinkedInAutomater:
    def __init__(self):
        self.driver = None
        self.connected_profiles = []
        self.running = False
        self._setup_driver_options()
        self.rate_limit_delay = 0
        self.last_action_time = time.time()

    def _setup_driver_options(self):
        self.options = webdriver.ChromeOptions()
        self.options.add_argument("--disable-blink-features=AutomationControlled")
        self.options.add_argument("--disable-infobars")
        self.options.add_argument("--disable-notifications")
        self.options.add_argument("--disable-popup-blocking")
        self.options.add_argument("--disable-extensions")
        self.options.add_argument(f"user-agent={USER_AGENT}")
        self.options.add_experimental_option("excludeSwitches", ["enable-automation"])
        self.options.add_experimental_option("useAutomationExtension", False)

    def _apply_stealth_settings(self):
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        self.driver.execute_cdp_cmd("Network.setUserAgentOverride", {"userAgent": USER_AGENT})
        self.driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument", {
                "source": """
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Object;
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
                    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Proxy;
                """
            }
        )

    def initialize_driver(self):
        try:
            self.driver = webdriver.Chrome(options=self.options)
            self.driver.maximize_window()
            self._apply_stealth_settings()
            return True
        except WebDriverException as e:
            print(f"Driver initialization failed: {str(e)}")
            return False

    def save_cookies(self):
        try:
            cookies = self.driver.get_cookies()
            with open(COOKIES_FILE, 'w') as f:
                json.dump(cookies, f)
            return True
        except Exception as e:
            print(f"Error saving cookies: {str(e)}")
            return False

    def load_cookies(self):
        try:
            if os.path.exists(COOKIES_FILE):
                with open(COOKIES_FILE, 'r') as f:
                    cookies = json.load(f)
                self.driver.get("https://www.linkedin.com")
                for cookie in cookies:
                    self.driver.add_cookie(cookie)
                return True
        except Exception as e:
            print(f"Error loading cookies: {str(e)}")
        return False

    def human_delay(self, min_delay=1, max_delay=3):
        delay = random.uniform(min_delay, max_delay)
        time.sleep(delay)

    def login(self, email, password):
        try:
            self.driver.get("https://www.linkedin.com/login")
            self.human_delay(2, 4)

            # Try using cookies first
            if self.load_cookies():
                self.driver.refresh()
                if self._is_logged_in():
                    return True

            # Manual login
            email_field = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.ID, "username"))
            )
            self._human_type(email_field, email)
            
            password_field = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.ID, "password"))
            )
            self._human_type(password_field, password)
            
            self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            
            if WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".global-nav__me")):
                self.save_cookies()
                return True
            return False

        except Exception as e:
            print(f"Login failed: {str(e)}")
            return False

    def _is_logged_in(self):
        try:
            self.driver.find_element(By.CSS_SELECTOR, ".global-nav__me")
            return True
        except NoSuchElementException:
            return False

    def _human_type(self, element, text):
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.1, 0.3))

    def _scroll_into_view(self, element):
        self.driver.execute_script(
            "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center', inline: 'center'});",
            element
        )
        self.human_delay(0.5, 1.5)

    def _get_element_with_retry(self, by, value, retries=3, parent=None):
        for _ in range(retries):
            try:
                return (parent or self.driver).find_element(by, value)
            except NoSuchElementException:
                self.human_delay(0.5, 1)
        return None

    def send_connection_requests(self, keywords, connection_note, max_requests, progress_callback=None):
        try:
            self.running = True
            encoded_keywords = '+'.join(keywords.split())
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={encoded_keywords}"
            self.driver.get(search_url)
            self.human_delay(3, 5)

            requests_sent = 0
            total_attempts = 0
            max_attempts = max_requests * 2  # Allow for some failed attempts

            while requests_sent < max_requests and total_attempts < max_attempts and self.running:
                results = self._get_search_results()
                if not results:
                    break

                for result in results:
                    if not self.running or requests_sent >= max_requests:
                        break

                    total_attempts += 1
                    if self._process_single_result(result, connection_note):
                        requests_sent += 1
                        if progress_callback:
                            progress_callback(requests_sent, max_requests)

                if requests_sent < max_requests and self.running:
                    if not self._go_to_next_page():
                        break

            return requests_sent

        except Exception as e:
            print(f"Connection error: {str(e)}")
            return requests_sent
        finally:
            self.running = False

    def _process_single_result(self, result, connection_note):
        try:
            self._scroll_into_view(result)
            
            connect_button = self._find_connect_button(result)
            if not connect_button:
                return False

            profile_data = self._get_profile_data(result)
            if not profile_data:
                return False

            if self._send_connection(connect_button, connection_note):
                self.connected_profiles.append(profile_data)
                self._random_delay_between_requests()
                return True
            return False

        except Exception as e:
            print(f"Profile processing error: {str(e)}")
            return False

    def _find_connect_button(self, parent_element):
        selectors = [
            "button[aria-label^='Connect']",
            "button:has(> span:contains('Connect'))",
            ".artdeco-button--secondary"
        ]
        for selector in selectors:
            button = self._get_element_with_retry(By.CSS_SELECTOR, selector, parent=parent_element)
            if button and "Connect" in button.text:
                return button
        return None

    def _send_connection(self, button, note):
        try:
            button.click()
            self.human_delay(1, 2)
            
            add_note_btn = self._get_element_with_retry(
                By.CSS_SELECTOR, "button[aria-label='Add a note']", retries=3
            )
            if add_note_btn:
                add_note_btn.click()
                self.human_delay(1, 2)
                
                note_field = self._get_element_with_retry(By.ID, "custom-message")
                if note_field:
                    self._human_type(note_field, note)
                    self.human_delay(1, 2)
                
            send_btn = self._get_element_with_retry(
                By.CSS_SELECTOR, "button[aria-label*='Send']", retries=3
            )
            if send_btn:
                send_btn.click()
                self.human_delay(2, 3)
                return True
            return False

        except Exception as e:
            print(f"Connection failed: {str(e)}")
            return False

    def _random_delay_between_requests(self):
        delay = random.randint(300, 900)  # 5-15 minutes
        print(f"Waiting {delay//60} minutes before next request")
        time.sleep(delay)

    def _get_search_results(self):
        try:
            return WebDriverWait(self.driver, 15).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, 
                    "li.reusable-search__result-container:not(.message-anywhere-button)"))
            )
        except TimeoutException:
            return []

    def _go_to_next_page(self):
        try:
            current_page = self.driver.find_element(By.CSS_SELECTOR, 
                "li.active .artdeco-pagination__indicator").text
            next_page = int(current_page) + 1
            
            next_btn = self.driver.find_element(By.CSS_SELECTOR,
                f"button[aria-label='Page {next_page}']")
            self._scroll_into_view(next_btn)
            next_btn.click()
            self.human_delay(3, 5)
            return True
        except Exception as e:
            print(f"Pagination error: {str(e)}")
            return False

    def _get_profile_data(self, element):
        try:
            name = element.find_element(By.CSS_SELECTOR,
                "span.entity-result__title-text a").text.strip()
            company = element.find_element(By.CSS_SELECTOR,
                ".entity-result__primary-subtitle").text.strip()
            link = element.find_element(By.CSS_SELECTOR,
                "a.app-aware-link").get_attribute("href").split('?')[0]
            
            return {
                "name": name,
                "company": company,
                "profile_url": link,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            print(f"Profile data error: {str(e)}")
            return None

    def export_connections(self, filename):
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=["name", "company", "profile_url", "timestamp"])
                writer.writeheader()
                writer.writerows(self.connected_profiles)
            return True
        except Exception as e:
            print(f"Export error: {str(e)}")
            return False

    def close(self):
        if self.driver:
            self.driver.quit()

class LinkedInAutomaterGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("LinkedIn Automation Suite")
        self.root.geometry("750x800")
        
        self.automater = LinkedInAutomater()
        self._setup_ui()
        self._running = False
        
    def _setup_ui(self):
        style = ttk.Style()
        style.configure("TFrame", padding=10)
        style.configure("TButton", padding=5)
        style.configure("TLabel", padding=5)

        # Login Section
        login_frame = ttk.LabelFrame(self.root, text="Authentication", padding=15)
        login_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(login_frame, text="Email:").grid(row=0, column=0, sticky="w")
        self.email_entry = ttk.Entry(login_frame, width=40)
        self.email_entry.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(login_frame, text="Password:").grid(row=1, column=0, sticky="w")
        self.password_entry = ttk.Entry(login_frame, show="*", width=40)
        self.password_entry.grid(row=1, column=1, padx=5, pady=2)
        
        ttk.Button(login_frame, text="Initialize & Login", 
                  command=self._threaded_login).grid(row=2, columnspan=2, pady=5)

        # Connection Settings
        conn_frame = ttk.LabelFrame(self.root, text="Connection Automation", padding=15)
        conn_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(conn_frame, text="Search Keywords:").grid(row=0, column=0, sticky="w")
        self.keywords_entry = ttk.Entry(conn_frame, width=40)
        self.keywords_entry.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(conn_frame, text="Connection Note:").grid(row=1, column=0, sticky="w")
        self.note_text = ScrolledText(conn_frame, width=40, height=4, wrap=tk.WORD)
        self.note_text.grid(row=1, column=1, padx=5, pady=2)
        self.note_text.insert("1.0", "Hi {name}, I'd like to connect with you!")
        
        ttk.Label(conn_frame, text="Max Requests:").grid(row=2, column=0, sticky="w")
        self.max_requests_entry = ttk.Entry(conn_frame, width=10)
        self.max_requests_entry.insert(0, "20")
        self.max_requests_entry.grid(row=2, column=1, padx=5, pady=2, sticky="w")
        
        self.progress = ttk.Progressbar(conn_frame, orient="horizontal", length=200, mode="determinate")
        self.progress.grid(row=3, columnspan=2, pady=5)
        
        ttk.Button(conn_frame, text="Start Automation", 
                  command=self._threaded_start_automation).grid(row=4, columnspan=2, pady=5)

        # Export Section
        export_frame = ttk.LabelFrame(self.root, text="Data Management", padding=15)
        export_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Button(export_frame, text="Export Connections", 
                  command=self._export_data).grid(row=0, column=0, padx=5)
        ttk.Button(export_frame, text="Stop Automation", 
                  command=self._stop_automation).grid(row=0, column=1, padx=5)

        # Status Console
        status_frame = ttk.LabelFrame(self.root, text="Activity Log", padding=15)
        status_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.console = ScrolledText(status_frame, height=10, state="disabled")
        self.console.pack(fill="both", expand=True)

    def _threaded_login(self):
        if not self._validate_credentials():
            return
        threading.Thread(target=self._perform_login, daemon=True).start()

    def _perform_login(self):
        email = self.email_entry.get()
        password = self.password_entry.get()
        
        self._update_console("Initializing browser...")
        if not self.automater.initialize_driver():
            self._update_console("Failed to initialize browser", error=True)
            return
            
        self._update_console("Attempting login...")
        if self.automater.login(email, password):
            self._update_console("Login successful!")
        else:
            self._update_console("Login failed", error=True)

    def _threaded_start_automation(self):
        if not self._validate_automation_params():
            return
        threading.Thread(target=self._perform_automation, daemon=True).start()

    def _perform_automation(self):
        keywords = self.keywords_entry.get()
        note = self.note_text.get("1.0", tk.END).strip()
        max_requests = int(self.max_requests_entry.get())
        
        self._update_console(f"Starting automation for: {keywords}")
        self.progress["maximum"] = max_requests
        
        def update_progress(current, total):
            self.progress["value"] = current
            self._update_console(f"Sent {current}/{total} requests")
            
        sent = self.automater.send_connection_requests(
            keywords, note, max_requests, update_progress
        )
        self._update_console(f"Completed! Total connections: {sent}")

    def _export_data(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            title="Save Connection Data"
        )
        if filename:
            if self.automater.export_connections(filename):
                messagebox.showinfo("Success", "Data exported successfully")
            else:
                messagebox.showerror("Error", "Failed to export data")

    def _stop_automation(self):
        self.automater.running = False
        self._update_console("Stopping automation...")

    def _validate_credentials(self):
        if not self.email_entry.get() or not self.password_entry.get():
            messagebox.showerror("Error", "Please enter email and password")
            return False
        return True

    def _validate_automation_params(self):
        try:
            int(self.max_requests_entry.get())
            if not self.keywords_entry.get():
                raise ValueError
            return True
        except ValueError:
            messagebox.showerror("Error", "Invalid parameters")
            return False

    def _update_console(self, message, error=False):
        self.console.config(state="normal")
        timestamp = datetime.now().strftime("%H:%M:%S")
        tag = "error" if error else "info"
        self.console.insert("end", f"[{timestamp}] {message}\n", tag)
        self.console.config(state="disabled")
        self.console.see("end")

    def run(self):
        self.console.tag_config("error", foreground="red")
        self.console.tag_config("info", foreground="blue")
        self.root.protocol("WM_DELETE_WINDOW", self._safe_exit)
        self.root.mainloop()

    def _safe_exit(self):
        self.automater.close()
        self.root.destroy()

if __name__ == "__main__":
    app = LinkedInAutomaterGUI()
    app.run()