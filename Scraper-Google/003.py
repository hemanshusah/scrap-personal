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

class CompanyInfoScraper:
    def __init__(self):
        self.setup_logging()
        self.setup_gui()
        self.results = []
        self.is_running = False
        self.is_paused = False
        self.user_agent = UserAgent()
        self.session = self.setup_session()
        self.driver = self.setup_browser()
        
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
            chromedriver_autoinstaller.install()
            chrome_options = webdriver.ChromeOptions()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument(f'user-agent={self.user_agent.random}')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            
            driver = webdriver.Chrome(options=chrome_options)
            driver.set_page_load_timeout(20)
            return driver
        except Exception as e:
            logging.error(f"Browser setup error: {str(e)}")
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
        
        # File selection
        file_frame = ttk.LabelFrame(main_frame, text="Input File", padding="5")
        file_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=5)
        
        ttk.Label(file_frame, text="Select File:").grid(row=0, column=0, padx=5)
        self.file_path = tk.StringVar()
        ttk.Entry(file_frame, textvariable=self.file_path, width=70).grid(row=0, column=1, padx=5)
        ttk.Button(file_frame, text="Browse", command=self.browse_file).grid(row=0, column=2, padx=5)
        
        # Progress frame
        progress_frame = ttk.LabelFrame(main_frame, text="Progress", padding="5")
        progress_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=5)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            length=500
        )
        self.progress_bar.grid(row=0, column=0, columnspan=2, padx=5, pady=5)
        
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(progress_frame, textvariable=self.status_var).grid(row=1, column=0, columnspan=2)
        
        # Control buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=2, pady=5)
        
        self.start_button = ttk.Button(button_frame, text="Start", command=self.start_scraping)
        self.start_button.grid(row=0, column=0, padx=5)
        
        self.pause_button = ttk.Button(
            button_frame,
            text="Pause",
            command=self.toggle_pause,
            state=tk.DISABLED
        )
        self.pause_button.grid(row=0, column=1, padx=5)
        
        self.export_button = ttk.Button(
            button_frame,
            text="Export Results",
            command=self.export_results,
            state=tk.DISABLED
        )
        self.export_button.grid(row=0, column=2, padx=5)
        
        # Results tree
        self.setup_results_tree(main_frame)
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)

    def setup_results_tree(self, parent):
        columns = ('Company', 'Emails', 'Phones', 'Website', 'Sources', 'Social Links')
        self.tree = ttk.Treeview(parent, columns=columns, show='headings', height=20)
        
        # Column widths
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
        yscroll = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=self.tree.yview)
        xscroll = ttk.Scrollbar(parent, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        
        self.tree.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=5)
        yscroll.grid(row=3, column=2, sticky="ns", pady=5)
        xscroll.grid(row=4, column=0, columnspan=2, sticky="ew")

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
        if hasattr(self, 'driver') and self.driver:
            try:
                self.driver.quit()
            except:
                pass
        self.root.destroy()

if __name__ == "__main__":
    scraper = CompanyInfoScraper()
    scraper.run()
