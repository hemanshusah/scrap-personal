# company_scraper.py

import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import threading
import os
from datetime import datetime
import logging
import json
import urllib.parse
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import chromedriver_autoinstaller
from urllib.parse import urljoin
import concurrent.futures
import sys
import traceback
import random
import shutil
from pathlib import Path

class CustomUserAgent:
    """Simple user agent rotator"""
    def __init__(self):
        self.user_agents = [
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'
        ]
    
    @property
    def random(self):
        return random.choice(self.user_agents)
    
class CompanyInfoScraper:
    def __init__(self):
        if getattr(sys, 'frozen', False):
            self.base_path = os.path.dirname(sys._MEIPASS)
        else:
            self.base_path = os.path.dirname(os.path.abspath(__file__))
        
        # Initialize basic variables
        self.results = []
        self.is_running = False
        self.is_paused = False
        self.autosave_enabled = True
        self.autosave_thread = None
        
        # Setup components in correct order
        self.setup_directories()
        self.setup_logging()
        self.setup_rate_limiter()
        self.user_agent = CustomUserAgent()
        
        try:
            self.session = self.setup_session()
            self.driver = self.setup_browser()
        except Exception as e:
            logging.error(f"Error setting up browser/session: {str(e)}")
            self.session = None
            self.driver = None

        # Setup GUI last
        self.setup_gui()
        
        # Start autosave if enabled
        if self.autosave_enabled:
            self.setup_autosave()
        
        # Rest of your existing init code...

    def save_results(self, is_autosave=False):
        """Central method for saving results"""
        try:
            if not self.results:
                if not is_autosave:
                    messagebox.showwarning("Warning", "No results to export!")
                return False

            if is_autosave:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                save_path = os.path.join(self.autosave_dir, f"autosave_{timestamp}.xlsx")
            else:
                save_path = filedialog.asksaveasfilename(
                    initialdir=self.export_dir,
                    defaultextension=".xlsx",
                    filetypes=[("Excel files", "*.xlsx")]
                )
                if not save_path:
                    return False

            # Create DataFrame and save
            df = pd.DataFrame(self.results)
            df.to_excel(save_path, index=False)

            # Update UI
            save_msg = f"{'Auto-saved' if is_autosave else 'Exported'} to: {save_path}"
            self.status_var.set(save_msg)
            if is_autosave:
                self.last_autosave_var.set(f"Last autosave: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            logging.info(save_msg)
            
            if not is_autosave:
                messagebox.showinfo("Success", save_msg)
            return True

        except Exception as e:
            error_msg = f"{'Auto-save' if is_autosave else 'Export'} failed: {str(e)}"
            logging.error(error_msg)
            if not is_autosave:
                messagebox.showerror("Error", error_msg)
            return False

    def export_results(self):
        """Export results to Excel"""
        self.save_results(is_autosave=False)

    def perform_autosave(self):
        """Handle autosave operation"""
        if self.results:
            self.root.after(0, lambda: self.save_results(is_autosave=True))

    def autosave_loop(self):
        """Background autosave loop"""
        while True:
            try:
                if self.autosave_enabled and self.results:
                    self.perform_autosave()
                time.sleep(3600)  # Save every minute (change to 3600 for hourly)
            except Exception as e:
                logging.error(f"Autosave loop error: {e}")
                time.sleep(60)

    def setup_autosave(self):
        """Initialize autosave"""
        try:
            if not hasattr(self, 'autosave_thread') or not self.autosave_thread or not self.autosave_thread.is_alive():
                self.autosave_thread = threading.Thread(target=self.autosave_loop, daemon=True)
                self.autosave_thread.start()
                logging.info(f"Autosave initialized - Directory: {self.autosave_dir}")
        except Exception as e:
            logging.error(f"Autosave setup failed: {e}")

    def toggle_autosave(self):
        """Toggle autosave functionality"""
        self.autosave_enabled = self.autosave_var.get()
        if self.autosave_enabled:
            self.setup_autosave()
        logging.info(f"Autosave {'enabled' if self.autosave_enabled else 'disabled'}")
    








    def setup_directories(self):
        """Setup working directories in user's Documents folder"""
        try:
            # Get user's Documents directory
            self.user_docs = os.path.expanduser('~/Documents/DazuScraper')
            
            # Create main app directory and subdirectories
            self.logs_dir = os.path.join(self.user_docs, "logs")
            self.autosave_dir = os.path.join(self.user_docs, "autosaves")
            self.export_dir = os.path.join(self.user_docs, "exports")
            
            # Create all directories with explicit error checking
            for directory in [self.user_docs, self.logs_dir, self.autosave_dir, self.export_dir]:
                if not os.path.exists(directory):
                    os.makedirs(directory)
                    logging.info(f"Created directory: {directory}")
            
            # Verify directories exist and are writable
            for directory in [self.autosave_dir, self.export_dir]:
                if not os.access(directory, os.W_OK):
                    raise PermissionError(f"Directory not writable: {directory}")
                    
            logging.info(f"Directories setup complete. Autosave path: {self.autosave_dir}")
        except Exception as e:
            error_msg = f"Failed to setup directories: {str(e)}"
            logging.error(error_msg)
            raise Exception(error_msg)

    def setup_logging(self):
        """Set up logging with new directory structure"""
        try:
            log_file = os.path.join(self.logs_dir, "scraper.log")
            logging.basicConfig(
                level=logging.DEBUG,
                format='%(asctime)s - %(levelname)s - %(message)s',
                handlers=[
                    logging.FileHandler(log_file),
                    logging.StreamHandler()
                ]
            )
            logging.info(f"Logging initialized. Log file: {log_file}")
        except Exception as e:
            print(f"Error setting up logging: {str(e)}")
            traceback.print_exc()

    def setup_session(self):
        session = requests.Session()
        session.headers.update({
            'User-Agent': self.user_agent.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        return session

    def setup_browser(self):
        try:
            logging.info("Setting up Chrome browser...")
            chromedriver_autoinstaller.install()
            chrome_options = webdriver.ChromeOptions()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument(f'user-agent={self.user_agent.random}')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            
            chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
            if os.path.exists(chrome_path):
                chrome_options.binary_location = chrome_path
                logging.info(f"Chrome binary found at: {chrome_path}")
            else:
                logging.warning("Chrome binary not found in default location")
            
            driver = webdriver.Chrome(options=chrome_options)
            driver.set_page_load_timeout(20)
            logging.info("Chrome browser setup successful")
            return driver
        except Exception as e:
            logging.error(f"Browser setup error: {str(e)}")
            return None
        
    def setup_gui(self):
        # Create main window with modern styling
        self.root = tk.Tk()
        self.root.title("Company Contact Information Scraper")
        self.root.geometry("1200x800")
        
        # Configure ttk style
        self.style = ttk.Style()
        self.style.configure("Title.TLabel", font=("Helvetica", 24, "bold"), padding=10)
        self.style.configure("Header.TLabel", font=("Helvetica", 16, "bold"))
        self.style.configure("Info.TLabel", font=("Helvetica", 12))
        self.style.configure("Card.TFrame", relief="solid", borderwidth=1)
        self.style.configure("Action.TButton", padding=5, font=("Helvetica", 11))
        
        # Main container
        main_container = ttk.Frame(self.root, padding=20)
        main_container.grid(row=0, column=0, sticky="nsew")
        
        # Title
        title = ttk.Label(main_container, text="Company Information Scraper", style="Title.TLabel")
        title.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 20))
        
        # Input Section
        input_frame = ttk.LabelFrame(main_container, text="Input Settings", padding=15)
        input_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 20))
        
        # File Selection
        ttk.Label(input_frame, text="Input File:", style="Info.TLabel").grid(row=0, column=0, padx=5)
        self.file_path = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.file_path, width=70).grid(row=0, column=1, padx=5)
        ttk.Button(input_frame, text="Browse", command=self.browse_file, style="Action.TButton").grid(row=0, column=2, padx=5)
        
        # Control Section
        control_frame = ttk.LabelFrame(main_container, text="Controls", padding=15)
        control_frame.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 20))
        
        # Buttons with improved layout
        button_frame = ttk.Frame(control_frame)
        button_frame.grid(row=0, column=0, sticky="ew")
        
        self.start_button = ttk.Button(button_frame, text="▶ Start Scraping", 
                                     command=self.start_scraping, 
                                     style="Action.TButton", width=20)
        self.start_button.pack(side="left", padx=5)
        
        self.pause_button = ttk.Button(button_frame, text="⏸ Pause", 
                                     command=self.toggle_pause, 
                                     state=tk.DISABLED, 
                                     style="Action.TButton", width=15)
        self.pause_button.pack(side="left", padx=5)
        
        self.export_button = ttk.Button(button_frame, text="📥 Export", 
                                      command=self.export_results, 
                                      state=tk.DISABLED, 
                                      style="Action.TButton", width=15)
        self.export_button.pack(side="left", padx=5)
        
        # Autosave Settings
        autosave_frame = ttk.Frame(control_frame)
        autosave_frame.grid(row=1, column=0, sticky="ew", pady=10)
        
        self.autosave_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(autosave_frame, text="Enable Hourly Auto Save", 
                       variable=self.autosave_var, 
                       command=self.toggle_autosave).pack(side="left")
        
        self.last_autosave_var = tk.StringVar(value="Last autosave: Never")
        ttk.Label(autosave_frame, textvariable=self.last_autosave_var, 
                 style="Info.TLabel").pack(side="right")
        
        # Progress Section
        progress_frame = ttk.LabelFrame(main_container, text="Progress", padding=15)
        progress_frame.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 20))
        
        self.status_var = tk.StringVar(value="Ready to start")
        ttk.Label(progress_frame, textvariable=self.status_var, 
                 style="Info.TLabel").pack(fill="x", pady=(0, 10))
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, 
                                          variable=self.progress_var, 
                                          mode='determinate')
        self.progress_bar.pack(fill="x")
        
        # Results Section
        results_frame = ttk.LabelFrame(main_container, text="Results", padding=15)
        results_frame.grid(row=4, column=0, columnspan=2, sticky="nsew")
        
        # Configure weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_container.columnconfigure(0, weight=1)
        main_container.rowconfigure(4, weight=1)
        
        # Setup the results tree
        self.setup_results_tree(results_frame)

    def setup_results_tree(self, parent):
        columns = ('Company', 'Emails', 'Phones', 'Website', 'Sources', 'Social Links')
        
        self.tree = ttk.Treeview(parent, columns=columns, show='headings')
        
        self.style.configure("Treeview", 
                           font=('Helvetica', 11),
                           rowheight=25)
        self.style.configure("Treeview.Heading", 
                           font=('Helvetica', 11, 'bold'))
        
        widths = {
            'Company': 200,
            'Emails': 250,
            'Phones': 200,
            'Website': 200,
            'Sources': 150,
            'Social Links': 200
        }
        
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=widths[col], minwidth=100)
        
        vsb = ttk.Scrollbar(parent, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)

    def search_company(self, company_name):
        sources = []
        all_emails = set()
        all_phones = set()
        website = None
        social_links = {}

        # Search multiple sources concurrently
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            future_to_source = {
                executor.submit(self.search_google, company_name): "Google",
                executor.submit(self.search_indiamart, company_name): "IndiaMart",
                executor.submit(self.search_justdial, company_name): "JustDial",
                executor.submit(self.search_zaubacorp, company_name): "Zaubacorp"
            }
            
            for future in concurrent.futures.as_completed(future_to_source):
                source = future_to_source[future]
                try:
                    result = future.result()
                    if result:
                        sources.append(source)
                        all_emails.update(result.get('emails', set()))
                        all_phones.update(result.get('phones', set()))
                        if not website and result.get('website'):
                            website = result['website']
                        social_links.update(result.get('social_links', {}))
                except Exception as e:
                    logging.error(f"Error in {source}: {str(e)}")

        # Use Selenium for dynamic content
        if self.driver:
            try:
                crunchbase_result = self.search_crunchbase(company_name)
                if crunchbase_result:
                    sources.append("Crunchbase")
                    all_emails.update(crunchbase_result.get('emails', set()))
                    all_phones.update(crunchbase_result.get('phones', set()))
                    if not website and crunchbase_result.get('website'):
                        website = crunchbase_result['website']
                    social_links.update(crunchbase_result.get('social_links', {}))
            except Exception as e:
                logging.error(f"Crunchbase error: {str(e)}")

        return {
            'company': company_name,
            'emails': list(all_emails),
            'phones': list(all_phones),
            'website': website,
            'sources': ', '.join(sources),
            'social_links': social_links
        }

    def search_google(self, company_name):
        try:
            search_url = f"https://www.google.com/search?q={company_name} contact india email phone"
            response = self.session.get(search_url, timeout=10)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                text = soup.get_text()
                emails, phones = self.extract_contact_info(text)
                
                # Find company website
                website = None
                for link in soup.find_all('a'):
                    href = link.get('href', '')
                    if 'google' not in href.lower() and company_name.lower() in href.lower():
                        website = href
                        break
                
                return {
                    'emails': emails,
                    'phones': phones,
                    'website': website
                }
        except Exception as e:
            logging.error(f"Google search error: {str(e)}")
        return None

    def search_indiamart(self, company_name):
        try:
            search_url = f"https://dir.indiamart.com/search.mp?ss={urllib.parse.quote(company_name)}"
            response = self.session.get(search_url, timeout=15)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                text = soup.get_text()
                emails, phones = self.extract_contact_info(text)
                
                website = None
                website_elem = soup.find('a', {'class': 'company-website'})
                if website_elem:
                    website = website_elem.get('href')
                
                return {
                    'emails': emails,
                    'phones': phones,
                    'website': website
                }
        except Exception as e:
            logging.error(f"IndiaMart search error: {str(e)}")
        return None

    def search_justdial(self, company_name):
        try:
            search_url = f"https://www.justdial.com/Search?q={urllib.parse.quote(company_name)}"
            response = self.session.get(
                search_url,
                headers={'User-Agent': self.user_agent.random},
                timeout=15
            )
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                text = soup.get_text()
                emails, phones = self.extract_contact_info(text)
                
                return {
                    'emails': emails,
                    'phones': phones
                }
        except Exception as e:
            logging.error(f"JustDial search error: {str(e)}")
        return None

    def search_zaubacorp(self, company_name):
        try:
            search_url = f"https://www.zaubacorp.com/company-search/{company_name}"
            response = self.session.get(search_url, timeout=10)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                company_div = soup.find('div', {'class': 'company-details'})
                
                if company_div:
                    text = company_div.get_text()
                    emails, phones = self.extract_contact_info(text)
                    
                    return {
                        'emails': emails,
                        'phones': phones
                    }
        except Exception as e:
            logging.error(f"Zaubacorp search error: {str(e)}")
        return None

    def search_crunchbase(self, company_name):
        if not self.driver:
            return None
            
        try:
            search_url = f"https://www.crunchbase.com/organizations/search/organizations/field/organizations/location_identifiers/india-in?q={urllib.parse.quote(company_name)}"
            self.driver.get(search_url)
            
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CLASS_NAME, "organization-card"))
            )
            
            first_result = self.driver.find_element(By.CLASS_NAME, "organization-card")
            first_result.click()
            
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CLASS_NAME, "company-details"))
            )
            
            text = self.driver.page_source
            emails, phones = self.extract_contact_info(text)
            
            social_links = {}
            website = None
            for link in self.driver.find_elements(By.TAG_NAME, "a"):
                href = link.get_attribute('href')
                if href:
                    if 'linkedin.com' in href:
                        social_links['linkedin'] = href
                    elif 'twitter.com' in href:
                        social_links['twitter'] = href
                    elif 'facebook.com' in href:
                        social_links['facebook'] = href
                    elif not website and 'crunchbase.com' not in href:
                        website = href
            
            return {
                'emails': emails,
                'phones': phones,
                'website': website,
                'social_links': social_links
            }
            
        except Exception as e:
            logging.error(f"Crunchbase search error: {str(e)}")
        return None
    
    def browse_file(self):
        filetypes = (
            ('Excel files', '*.xlsx'),
            ('CSV files', '*.csv'),
            ('All files', '*.*')
        )
        filename = filedialog.askopenfilename(filetypes=filetypes)
        if filename:
            self.file_path.set(filename)

    def start_scraping(self):
        if not self.validate_input():
            return
        
        try:
            # Read company names
            if self.file_path.get().endswith('.xlsx'):
                df = pd.read_excel(self.file_path.get())
            else:
                df = pd.read_csv(self.file_path.get())
            
            self.companies = df.iloc[:, 0].tolist()
            
            # Clear previous results
            self.results = []
            for item in self.tree.get_children():
                self.tree.delete(item)
            
            # Update button states
            self.start_button.configure(state=tk.DISABLED)
            self.pause_button.configure(state=tk.NORMAL)
            self.export_button.configure(state=tk.DISABLED)
            
            # Start scraping
            self.is_running = True
            if self.autosave_enabled:
                self.setup_autosave()
            threading.Thread(target=self.scraping_thread, daemon=True).start()
            
        except Exception as e:
            messagebox.showerror("Error", f"Error loading file: {str(e)}")

    def scraping_thread(self):
        total = len(self.companies)
        for i, company in enumerate(self.companies):
            if not self.is_running:
                break
            
            while self.is_paused:
                time.sleep(1)
                if not self.is_running:
                    break
            
            self.status_var.set(f"Processing: {company}")
            result = self.search_company(company)
            self.results.append(result)
            
            # Update GUI
            self.root.after(0, self.update_progress, i + 1, total)
            self.root.after(0, self.add_result_to_tree, result)
            
            # Delay between requests
            time.sleep(2)
        
        self.root.after(0, self.scraping_completed)

    def update_progress(self, current, total):
        progress = (current / total) * 100
        self.progress_var.set(progress)

    def add_result_to_tree(self, result):
        social_links = ', '.join([f"{k}: {v}" for k, v in result.get('social_links', {}).items()])
        self.tree.insert('', 'end', values=(
            result['company'],
            ', '.join(result['emails']) if result['emails'] else 'Not found',
            ', '.join(result['phones']) if result['phones'] else 'Not found',
            result['website'] or 'Not found',
            result['sources'],
            social_links
        ))

    def scraping_completed(self):
        self.is_running = False
        self.start_button.configure(state=tk.NORMAL)
        self.pause_button.configure(state=tk.DISABLED)
        self.export_button.configure(state=tk.NORMAL)
        self.status_var.set("Completed!")
        messagebox.showinfo("Complete", "Scraping completed!")

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        self.pause_button.configure(text="Resume" if self.is_paused else "Pause")
        self.status_var.set("Paused" if self.is_paused else "Running")

    def validate_input(self):
        if not self.file_path.get():
            messagebox.showerror("Error", "Please select an input file")
            return False
        
        if not os.path.exists(self.file_path.get()):
            messagebox.showerror("Error", "Selected file does not exist")
            return False
        
        return True

    def export_results(self):
        """Updated export with new directory structure"""
        if not self.results:
            messagebox.showwarning("Warning", "No results to export!")
            return
        
        try:
            # Set initial directory to exports folder
            filename = filedialog.asksaveasfilename(
                initialdir=self.export_dir,
                defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx")]
            )
            
            if filename:
                df = pd.DataFrame(self.results)
                df.to_excel(filename, index=False)
                messagebox.showinfo("Success", f"Results exported to {filename}")
                
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting results: {str(e)}")
    
    # def setup_autosave(self):
    #     """Initialize autosave directory and start autosave thread"""
    #     try:
    #         if self.autosave_thread is None or not self.autosave_thread.is_alive():
    #             self.autosave_thread = threading.Thread(target=self.autosave_loop, daemon=True)
    #             self.autosave_thread.start()
    #             logging.info(f"Autosave thread started, saving to {self.autosave_dir}")
    #             self.perform_autosave()  # First autosave immediately
    #     except Exception as e:
    #         logging.error(f"Error setting up autosave: {str(e)}")

    # def autosave_loop(self):
    #     """Main autosave loop that runs every hour"""
    #     while True:
    #         try:
    #             if self.is_running and self.autosave_enabled and self.results:
    #                 self.perform_autosave()
    #             time.sleep(36)  # One hour interval
    #         except Exception as e:
    #             logging.error(f"Autosave loop error: {str(e)}")
    #             time.sleep(6)

    # def perform_autosave(self):
    #     """Perform autosave operation"""
    #     if not self.results:
    #         return
            
    #     try:
    #         timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    #         filename = os.path.join(self.autosave_dir, f"autosave_{timestamp}.xlsx")
            
    #         df = pd.DataFrame(self.results)
    #         df.to_excel(filename, index=False)
            
    #         save_message = f"Auto-saved to: {filename}"
    #         self.last_autosave_var.set(f"Last autosave: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    #         self.status_var.set(save_message)
    #         logging.info(save_message)
            
    #     except Exception as e:
    #         error_msg = f"Failed to auto-save: {str(e)}"
    #         logging.error(error_msg)
    #         self.root.after(0, lambda: messagebox.showerror("Autosave Error", error_msg))

    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self.cleanup)
        self.root.mainloop()

    def cleanup(self):
        self.is_running = False
        self.autosave_enabled = False
        if hasattr(self, 'driver') and self.driver:
            try:
                self.driver.quit()
            except:
                pass
        self.root.destroy()

    def log_error(self, context, error):
        """Log errors with full traceback"""
        error_msg = f"{context}: {str(error)}\n{traceback.format_exc()}"
        logging.error(error_msg)
        self.show_error(error_msg)

    def show_error(self, message):
        """Show error message to user"""
        if hasattr(self, 'root'):
            self.root.after(0, messagebox.showerror, "Error", message)
        else:
            print(f"Error: {message}")

    def clean_phone(self, phone):
        """Clean and format phone numbers"""
        digits = re.sub(r'\D', '', phone)
        if len(digits) >= 10:
            if not digits.startswith('91') and len(digits) == 10:
                digits = '91' + digits
            elif len(digits) > 12:
                digits = digits[-12:]
            return f"+{digits[-12:]}"
        return None

    def extract_contact_info(self, text):
        """Extract email and phone information from text"""
        # Email extraction with advanced patterns
        email_patterns = [
            r'[\w\.-]+@[\w\.-]+\.\w+',
            r'[\w\.-]+\s*(?:@|\[at\]|\(at\))\s*[\w\.-]+\.\w+',
            r'mailto:[\w\.-]+@[\w\.-]+\.\w+'
        ]
        
        emails = set()
        for pattern in email_patterns:
            found_emails = re.findall(pattern, text.lower())
            for email in found_emails:
                email = re.sub(r'\s*(?:\[at\]|\(at\))\s*', '@', email)
                email = email.replace('mailto:', '').strip()
                if self.validate_email(email):
                    emails.add(email)

        # Phone extraction with Indian patterns
        phone_patterns = [
            r'\+91[\s-]?\d{10}',
            r'91[\s-]?\d{10}',
            r'0?\d{10}',
            r'\(\d{3,4}\)[\s-]?\d{6,7}',
            r'\d{3}[\s-]?\d{3}[\s-]?\d{4}'
        ]
        
        phones = set()
        for pattern in phone_patterns:
            found_phones = re.findall(pattern, text)
            for phone in found_phones:
                clean_phone = self.clean_phone(phone)
                if clean_phone:
                    phones.add(clean_phone)

        return emails, phones

    def validate_email(self, email):
        """Validate email addresses"""
        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            return False
            
        invalid_domains = ['example', 'test', 'sample', 'domain']
        domain = email.split('@')[1]
        if any(inv in domain for inv in invalid_domains):
            return False
            
        return True
    
    def make_request(self, url, timeout=10, use_selenium=False):
        """Handle web requests with proper error handling"""
        try:
            if use_selenium and self.driver:
                self.driver.get(url)
                return self.driver.page_source
            else:
                response = self.session.get(url, timeout=timeout)
                response.raise_for_status()  # Raise exception for bad status codes
                return response.text
        except requests.RequestException as e:
            logging.error(f"Request failed for {url}: {str(e)}")
            return None
        except Exception as e:
            logging.error(f"Error accessing {url}: {str(e)}")
            return None
        
    def setup_rate_limiter(self):
        """Initialize rate limiting"""
        self.last_request_time = {}
        self.min_request_interval = 2  # Minimum seconds between requests to same domain
        
    def wait_for_rate_limit(self, domain):
        """Ensure minimum time between requests to same domain"""
        if domain in self.last_request_time:
            elapsed = time.time() - self.last_request_time[domain]
            if elapsed < self.min_request_interval:
                time.sleep(self.min_request_interval - elapsed)
        self.last_request_time[domain] = time.time()

    def cleanup_temp_files(self):
        """Clean up temporary files and directories"""
        try:
            # Clean up temporary ChromeDriver files
            if hasattr(self, 'driver') and self.driver:
                temp_dir = self.driver.capabilities.get('chrome').get('userDataDir')
                if temp_dir and os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
            
            # Clean up old log files (keep last 5)
            log_dir = os.path.join(self.base_path, "scraper_logs")
            if os.path.exists(log_dir):
                log_files = sorted(
                    [f for f in os.listdir(log_dir) if f.endswith('.log')],
                    key=lambda x: os.path.getmtime(os.path.join(log_dir, x))
                )
                for old_log in log_files[:-5]:  # Keep last 5 logs
                    os.remove(os.path.join(log_dir, old_log))
                    
        except Exception as e:
            logging.error(f"Cleanup error: {str(e)}")

    def cleanup(self):
        """Enhanced cleanup method"""
        self.is_running = False
        self.autosave_enabled = False
        
        # Cleanup browser
        if hasattr(self, 'driver') and self.driver:
            try:
                self.driver.quit()
            except:
                pass
        
        # Cleanup session
        if hasattr(self, 'session'):
            try:
                self.session.close()
            except:
                pass
        
        # Cleanup temporary files
        self.cleanup_temp_files()
        
        # Destroy GUI
        if hasattr(self, 'root'):
            self.root.destroy()

if __name__ == "__main__":
    scraper = CompanyInfoScraper()
    scraper.run()