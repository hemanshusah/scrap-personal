import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import time
import random
import csv
from datetime import datetime

class LinkedInAutomater:
    def __init__(self):
        self.driver = None
        self.connected_profiles = []

    def initialize_driver(self):
        options = webdriver.ChromeOptions()
        options.add_argument('--disable-notifications')
        options.add_argument('--start-maximized')
        self.driver = webdriver.Chrome(options=options)

    def login(self, email, password):
        try:
            self.driver.get("https://www.linkedin.com/login")
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "username"))
            ).send_keys(email)

            self.driver.find_element(By.ID, "password").send_keys(password)
            self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

            # Confirm login success
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "global-nav"))
            )
            return True
        except Exception as e:
            print(f"Error during login: {str(e)}")
            return False

    def send_connection_requests(self, keywords, connection_note, max_requests):
        try:
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={keywords}"
            self.driver.get(search_url)
            requests_sent = 0
            interval = 4 * 60 * 60 / max_requests

            while requests_sent < max_requests:
                search_results = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "li.reusable-search__result-container"))
                )

                for result in search_results:
                    if requests_sent >= max_requests:
                        break

                    try:
                        connect_button = result.find_element(By.XPATH, 
                            ".//button[contains(@aria-label, 'Connect')]")
                        self.driver.execute_script("arguments[0].scrollIntoView(true);", connect_button)
                        connect_button.click()

                        # Add note if required
                        try:
                            add_note_button = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.XPATH, "//button[contains(., 'Add a note')]"))
                            )
                            add_note_button.click()
                            WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.ID, "custom-message"))
                            ).send_keys(connection_note)
                            self.driver.find_element(By.XPATH, "//button[contains(., 'Send')]").click()
                        except TimeoutException:
                            # No note option, just send
                            self.driver.find_element(By.XPATH, "//button[contains(., 'Send')]").click()

                        requests_sent += 1
                        time.sleep(interval + random.uniform(-10, 10))  # Add randomness to avoid detection
                    except Exception as e:
                        print(f"Error sending request: {str(e)}")
                        continue
            return requests_sent
        except Exception as e:
            print(f"Error during connection requests: {str(e)}")
            return 0

    def save_connected_profiles(self, filename):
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
        self.automater = LinkedInAutomater()
        self.create_widgets()

    def create_widgets(self):
        ttk.Label(self.root, text="Email:").pack(pady=5)
        self.email_var = tk.StringVar()
        ttk.Entry(self.root, textvariable=self.email_var).pack()

        ttk.Label(self.root, text="Password:").pack(pady=5)
        self.password_var = tk.StringVar()
        ttk.Entry(self.root, textvariable=self.password_var, show="*").pack()

        ttk.Button(self.root, text="Login", command=self.handle_login).pack(pady=10)

        ttk.Label(self.root, text="Keywords:").pack(pady=5)
        self.keywords_var = tk.StringVar()
        ttk.Entry(self.root, textvariable=self.keywords_var).pack()

        ttk.Label(self.root, text="Connection Note:").pack(pady=5)
        self.note_var = tk.StringVar()
        ttk.Entry(self.root, textvariable=self.note_var).pack()

        ttk.Label(self.root, text="Max Requests:").pack(pady=5)
        self.max_requests_var = tk.StringVar(value="10")
        ttk.Entry(self.root, textvariable=self.max_requests_var).pack()

        ttk.Button(self.root, text="Send Requests", command=self.handle_send_requests).pack(pady=10)
        ttk.Button(self.root, text="Export Data", command=self.handle_export).pack(pady=10)
        ttk.Button(self.root, text="Quit", command=self.quit_app).pack(pady=10)

    def handle_login(self):
        email = self.email_var.get()
        password = self.password_var.get()
        if not email or not password:
            messagebox.showerror("Error", "Email and password are required")
            return

        try:
            self.automater.initialize_driver()
            if self.automater.login(email, password):
                messagebox.showinfo("Success", "Logged in successfully")
            else:
                messagebox.showerror("Error", "Login failed")
        except Exception as e:
            messagebox.showerror("Error", f"Login error: {str(e)}")

    def handle_send_requests(self):
        keywords = self.keywords_var.get()
        note = self.note_var.get()
        try:
            max_requests = int(self.max_requests_var.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid number of max requests")
            return

        if not keywords:
            messagebox.showerror("Error", "Keywords are required")
            return

        try:
            sent = self.automater.send_connection_requests(keywords, note, max_requests)
            messagebox.showinfo("Success", f"Sent {sent} requests")
        except Exception as e:
            messagebox.showerror("Error", f"Error sending requests: {str(e)}")

    def handle_export(self):
        filename = filedialog.asksaveasfilename(defaultextension=".csv")
        if filename and self.automater.save_connected_profiles(filename):
            messagebox.showinfo("Success", "Data exported successfully")
        else:
            messagebox.showerror("Error", "Failed to export data")

    def quit_app(self):
        self.automater.close()
        self.root.quit()

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = LinkedInAutomaterGUI()
    app.run()
