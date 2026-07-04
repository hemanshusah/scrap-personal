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
from fake_useragent import UserAgent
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
from fake_useragent.errors import FakeUserAgentError


class CompanyInfoScraper:
    def __init__(self):
            # Set up base directories for the app bundle
        if getattr(sys, 'frozen', False):
            # Running as compiled app
            self.base_path = os.path.dirname(sys._MEIPASS)
        else:
            # Running as script
            self.base_path = os.path.dirname(os.path.abspath(__file__))
            
        # Set up logging with absolute paths
        self.setup_logging()
        
        # Initialize user agent with fallback options
        try:
            # Try creating UserAgent with fallback and cache timeout
            self.user_agent = UserAgent(fallback='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
                                    verify_ssl=False,
                                    use_cache_server=False)
        except (FakeUserAgentError, Exception) as e:
            logging.warning(f"FakeUserAgent initialization failed: {str(e)}")
            # Set up fallback user agents
            self.user_agent = self.create_fallback_useragent()
        
        self.setup_gui()
        self.results = []
        self.is_running = False
        self.is_paused = False
        
        self.autosave_thread = None
        self.autosave_enabled = True
        
        try:
            self.session = self.setup_session()
            self.driver = self.setup_browser()
        except Exception as e:
            logging.error(f"Error setting up browser/session: {str(e)}")
            self.session = None
            self.driver = None

    def create_fallback_useragent(self):
        """Create a fallback UserAgent object with predefined user agents"""
        fallback_agents = [
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'
        ]
        
        # Create a simple class that mimics UserAgent's random property
        class FallbackUserAgent:
            def __init__(self, agents):
                self.agents = agents
                
            @property
            def random(self):
                return random.choice(self.agents)
        
        logging.info("Using fallback user agent list")
        return FallbackUserAgent(fallback_agents)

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

    def setup_logging(self):
        """Enhanced logging setup"""
        try:
            # Determine log directory
            if getattr(sys, 'frozen', False):
                log_dir = os.path.join(os.path.dirname(sys._MEIPASS), "scraper_logs")
            else:
                log_dir = "scraper_logs"
                
            os.makedirs(log_dir, exist_ok=True)
            log_file = os.path.join(log_dir, "scraper.log")
            
            logging.basicConfig(
                level=logging.DEBUG,  # Set to DEBUG for more detailed logging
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
                
    
    def __init__(self):
        self.setup_logging()
        self.setup_gui()
        self.results = []
        self.is_running = False
        self.is_paused = False
        self.user_agent = UserAgent()
        self.session = self.setup_session()
        self.driver = self.setup_browser()
        self.autosave_thread = None
        self.autosave_enabled = True
        
    def setup_logging(self):
        log_dir = "scraper_logs"
        os.makedirs(log_dir, exist_ok=True)
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(f"{log_dir}/scraper.log"),
                logging.StreamHandler()
            ]
        )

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
            
            # Log Chrome binary location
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
            self.log_error("Browser setup error", e)
            return None

    def extract_contact_info(self, text):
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
        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            return False
            
        invalid_domains = ['example', 'test', 'sample', 'domain']
        domain = email.split('@')[1]
        if any(inv in domain for inv in invalid_domains):
            return False
            
        return True

    def clean_phone(self, phone):
        digits = re.sub(r'\D', '', phone)
        if len(digits) >= 10:
            if not digits.startswith('91') and len(digits) == 10:
                digits = '91' + digits
            elif len(digits) > 12:
                digits = digits[-12:]
            return f"+{digits[-12:]}"
        return None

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

        # Use Selenium for dynamic content if available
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
                
                # Try to find company website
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
                
                # Extract website if available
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
            
            # Wait for results
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CLASS_NAME, "organization-card"))
            )
            
            # Click first result
            first_result = self.driver.find_element(By.CLASS_NAME, "organization-card")
            first_result.click()
            
            # Wait for company page
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CLASS_NAME, "company-details"))
            )
            
            # Extract information
            text = self.driver.page_source
            emails, phones = self.extract_contact_info(text)
            
            # Get social links and website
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

    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("Company Contact Information Scraper")
        self.root.geometry("1200x800")
        
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky="nsew")
        
        # Top control panel
        control_panel = ttk.LabelFrame(main_frame, text="Control Panel", padding="10")
        control_panel.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        
        # File selection frame
        file_frame = ttk.Frame(control_panel)
        file_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=5)
        
        ttk.Label(file_frame, text="Input File:").grid(row=0, column=0, padx=5)
        self.file_path = tk.StringVar()
        ttk.Entry(file_frame, textvariable=self.file_path, width=70).grid(row=0, column=1, padx=5)
        ttk.Button(file_frame, text="Browse", command=self.browse_file).grid(row=0, column=2, padx=5)
        
        # Settings frame
        settings_frame = ttk.Frame(control_panel)
        settings_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=5)
        
        # Autosave settings
        autosave_frame = ttk.LabelFrame(settings_frame, text="Auto Save Settings", padding="5")
        autosave_frame.grid(row=0, column=0, sticky="w", padx=(0, 10))
        
        self.autosave_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            autosave_frame,
            text="Enable Hourly Auto Save",
            variable=self.autosave_var,
            command=self.toggle_autosave
        ).grid(row=0, column=0, padx=5)
        
        self.last_autosave_var = tk.StringVar(value="Last autosave: Never")
        ttk.Label(autosave_frame, textvariable=self.last_autosave_var).grid(row=0, column=1, padx=5)
        
        # Control buttons frame
        button_frame = ttk.LabelFrame(settings_frame, text="Controls", padding="5")
        button_frame.grid(row=0, column=1, sticky="e")
        
        self.start_button = ttk.Button(button_frame, text="Start", command=self.start_scraping, width=15)
        self.start_button.grid(row=0, column=0, padx=5)
        
        self.pause_button = ttk.Button(
            button_frame,
            text="Pause",
            command=self.toggle_pause,
            state=tk.DISABLED,
            width=15
        )
        self.pause_button.grid(row=0, column=1, padx=5)
        
        self.export_button = ttk.Button(
            button_frame,
            text="Export Results",
            command=self.export_results,
            state=tk.DISABLED,
            width=15
        )
        self.export_button.grid(row=0, column=2, padx=5)
        
        # Progress frame
        progress_frame = ttk.LabelFrame(main_frame, text="Progress", padding="5")
        progress_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=10)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            length=500,
            mode='determinate'
        )
        self.progress_bar.grid(row=0, column=0, columnspan=2, padx=5, pady=5, sticky="ew")
        
        self.status_var = tk.StringVar(value="Ready")
        status_label = ttk.Label(progress_frame, textvariable=self.status_var)
        status_label.grid(row=1, column=0, columnspan=2)
        
        # Results tree
        results_frame = ttk.LabelFrame(main_frame, text="Results", padding="5")
        results_frame.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=5)
        
        # Configure results tree
        self.setup_results_tree(results_frame)
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(2, weight=1)
        progress_frame.columnconfigure(0, weight=1)
        control_panel.columnconfigure(1, weight=1)
        settings_frame.columnconfigure(1, weight=1)

    def setup_results_tree(self, parent):
        # Create a frame for the treeview and scrollbars
        tree_frame = ttk.Frame(parent)
        tree_frame.grid(row=0, column=0, sticky="nsew")
        
        # Configure columns
        columns = ('Company', 'Emails', 'Phones', 'Website', 'Sources', 'Social Links')
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=20)
        
        # Column widths and headings
        widths = {
            'Company': 200,
            'Emails': 250,
            'Phones': 200,
            'Website': 200,
            'Sources': 150,
            'Social Links': 150
        }
        
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=widths[col])
        
        # Scrollbars
        yscroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        xscroll = ttk.Scrollbar(parent, orient=tk.HORIZONTAL, command=self.tree.xview)
        
        # Configure scrollbar commands
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        
        # Grid layout
        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        
        # Configure grid weights
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)
        
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=widths[col])
        
        # Scrollbars
        yscroll = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=self.tree.yview)
        xscroll = ttk.Scrollbar(parent, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        
        self.tree.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=5)
        yscroll.grid(row=3, column=2, sticky="ns", pady=5)
        xscroll.grid(row=4, column=0, columnspan=2, sticky="ew")

    def setup_autosave(self):
        """Initialize autosave directory and start autosave thread"""
        self.autosave_dir = "autosaves"
        os.makedirs(self.autosave_dir, exist_ok=True)
        
        if self.autosave_thread is None or not self.autosave_thread.is_alive():
            self.autosave_thread = threading.Thread(target=self.autosave_loop, daemon=True)
            self.autosave_thread.start()

    def autosave_loop(self):
        """Main autosave loop that runs every hour"""
        while self.is_running and self.autosave_enabled:
            time.sleep(3600)  # Wait for 1 hour
            if self.results and self.autosave_enabled:
                self.perform_autosave()

    def perform_autosave(self):
        """Perform the actual autosave operation"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(self.autosave_dir, f"autosave_{timestamp}.xlsx")
            
            df = pd.DataFrame(self.results)
            df.to_excel(filename, index=False)
            
            self.last_autosave_var.set(f"Last autosave: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            logging.info(f"Auto-saved results to {filename}")
            
        except Exception as e:
            logging.error(f"Autosave error: {str(e)}")
            self.root.after(0, messagebox.showerror, "Autosave Error", f"Failed to auto-save: {str(e)}")

    def toggle_autosave(self):
        """Toggle autosave functionality"""
        self.autosave_enabled = self.autosave_var.get()
        if self.autosave_enabled and self.is_running:
            self.setup_autosave()
        logging.info(f"Autosave {'enabled' if self.autosave_enabled else 'disabled'}")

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
        if not self.results:
            messagebox.showwarning("Warning", "No results to export!")
            return
        
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx")]
            )
            
            if filename:
                df = pd.DataFrame(self.results)
                df.to_excel(filename, index=False)
                messagebox.showinfo("Success", f"Results exported to {filename}")
                
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting results: {str(e)}")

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

if __name__ == "__main__":
    scraper = CompanyInfoScraper()
    scraper.run()
