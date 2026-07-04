



import tkinter as tk
from tkinter import ttk, messagebox
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import time
import json
import random

class LinkedInAutomater:
    def __init__(self):
        self.driver = None
        self.wait_time = random.uniform(2, 4)  # Random delay between actions
        
    def initialize_driver(self):
        """Initialize the Chrome WebDriver with appropriate options."""
        options = webdriver.ChromeOptions()
        options.add_argument('--disable-notifications')
        self.driver = webdriver.Chrome(options=options)
        self.driver.maximize_window()
        
    def login(self, email, password):
        """Login to LinkedIn account."""
        try:
            self.driver.get('https://www.linkedin.com/login')
            
            # Wait for and fill email field
            email_field = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "username"))
            )
            email_field.send_keys(email)
            
            # Fill password field
            password_field = self.driver.find_element(By.ID, "password")
            password_field.send_keys(password)
            
            # Click login button
            login_button = self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
            login_button.click()
            
            time.sleep(self.wait_time)  # Wait for login to complete
            return True
            
        except Exception as e:
            print(f"Login failed: {str(e)}")
            return False
            
    def send_connection_requests(self, keywords, max_requests=10):
        """Send connection requests to people matching keywords."""
        try:
            # Navigate to search page
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={keywords}"
            self.driver.get(search_url)
            time.sleep(self.wait_time)
            
            requests_sent = 0
            page = 1
            
            while requests_sent < max_requests:
                # Find all connect buttons on current page
                connect_buttons = self.driver.find_elements(By.XPATH, 
                    "//button[contains(.,'Connect')]")
                
                for button in connect_buttons:
                    if requests_sent >= max_requests:
                        break
                        
                    try:
                        # Scroll button into view
                        self.driver.execute_script("arguments[0].scrollIntoView();", button)
                        time.sleep(self.wait_time)
                        
                        # Click connect button
                        button.click()
                        time.sleep(self.wait_time)
                        
                        # Click send button in popup
                        send_button = WebDriverWait(self.driver, 5).until(
                            EC.presence_of_element_located((By.CSS_SELECTOR, "button[aria-label='Send now']"))
                        )
                        send_button.click()
                        
                        requests_sent += 1
                        time.sleep(random.uniform(3, 5))  # Random delay between requests
                        
                    except Exception as e:
                        continue
                
                # Go to next page if needed
                if requests_sent < max_requests:
                    try:
                        next_button = self.driver.find_element(By.XPATH, 
                            f"//button[@aria-label='Page {page + 1}']")
                        next_button.click()
                        page += 1
                        time.sleep(self.wait_time)
                    except NoSuchElementException:
                        break
                        
            return requests_sent
            
        except Exception as e:
            print(f"Error sending connection requests: {str(e)}")
            return 0
            
    def close(self):
        """Close the browser and cleanup."""
        if self.driver:
            self.driver.quit()

class LinkedInAutomaterGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("LinkedIn Automater")
        self.root.geometry("400x500")
        
        self.automater = LinkedInAutomater()
        self.create_widgets()
        
    def create_widgets(self):
        """Create GUI elements."""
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
        
        ttk.Label(request_frame, text="Max Requests:").pack(fill="x")
        self.max_requests_var = tk.StringVar(value="10")
        ttk.Entry(request_frame, textvariable=self.max_requests_var).pack(fill="x")
        
        ttk.Button(request_frame, text="Send Requests", 
                  command=self.handle_send_requests).pack(pady=5)
        
        # Status Frame
        status_frame = ttk.LabelFrame(self.root, text="Status", padding="10")
        status_frame.pack(fill="x", padx=10, pady=5)
        
        self.status_var = tk.StringVar(value="Not logged in")
        ttk.Label(status_frame, textvariable=self.status_var).pack(fill="x")
        
        # Quit Button
        ttk.Button(self.root, text="Quit", command=self.quit_app).pack(pady=10)
        
    def handle_login(self):
        """Handle login button click."""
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
        """Handle send requests button click."""
        if not self.automater.driver:
            messagebox.showerror("Error", "Please login first")
            return
            
        keywords = self.keywords_var.get()
        try:
            max_requests = int(self.max_requests_var.get())
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid number for max requests")
            return
            
        if not keywords:
            messagebox.showerror("Error", "Please enter search keywords")
            return
            
        try:
            requests_sent = self.automater.send_connection_requests(keywords, max_requests)
            self.status_var.set(f"Sent {requests_sent} connection requests")
            messagebox.showinfo("Success", f"Sent {requests_sent} connection requests")
            
        except Exception as e:
            self.status_var.set("Error sending requests")
            messagebox.showerror("Error", f"Error sending requests: {str(e)}")
            
    def quit_app(self):
        """Clean up and quit application."""
        if self.automater:
            self.automater.close()
        self.root.quit()
        
    def run(self):
        """Start the GUI application."""
        self.root.mainloop()

if __name__ == "__main__":
    app = LinkedInAutomaterGUI()
    app.run()