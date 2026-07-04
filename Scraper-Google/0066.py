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
from functools import lru_cache
import aiohttp
import asyncio
from queue import Queue
from threading import Lock

class CompanyInfoScraper:
    def __init__(self):
        self.setup_logging()
        self.results = []
        self.results_lock = Lock()
        self.is_running = False
        self.is_paused = False
        self.user_agent = UserAgent()
        self.session = self.setup_session()
        self.driver = None  # Initialize driver only when needed
        self.request_queue = Queue()
        self.rate_limit_delay = 1.0  # Default delay between requests
        self.setup_gui()  # Setup GUI after initializing other variables
        
    def setup_logging(self):
        log_dir = "scraper_logs"
        os.makedirs(log_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(f"{log_dir}/scraper_{timestamp}.log"),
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

    def validate_input(self):
        if not self.file_path.get():
            messagebox.showerror("Error", "Please select an input file")
            return False
        
        if not os.path.exists(self.file_path.get()):
            messagebox.showerror("Error", "Selected file does not exist")
            return False
        
        return True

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

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        self.pause_button.configure(text="Resume" if self.is_paused else "Pause")
        self.status_var.set("Paused" if self.is_paused else "Running")

    def update_progress(self, current, total):
        progress = (current / total) * 100
        self.progress_var.set(progress)
        self.status_var.set(f"Processed {current} of {total} companies")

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

    def scraping_completed(self):
        self.is_running = False
        self.start_button.configure(state=tk.NORMAL)
        self.pause_button.configure(state=tk.DISABLED)
        self.export_button.configure(state=tk.NORMAL)
        self.status_var.set("Completed!")
        messagebox.showinfo("Complete", "Scraping completed!")

    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self.cleanup)
        self.root.mainloop()

    def cleanup(self):
        """Improved cleanup with proper resource management"""
        self.is_running = False
        if self.driver:
            try:
                self.driver.quit()
            except Exception as e:
                logging.error(f"Error closing driver: {str(e)}")
        
        # Close any remaining sessions
        try:
            self.session.close()
        except:
            pass
            
        self.root.destroy()

    # Add all the search methods from the previous implementation here
    async def search_google(self, company_name):
        try:
            search_queries = [
                f"{company_name} contact details india",
                f"{company_name} company email phone contact",
                f"{company_name} official contact information"
            ]
            
            all_emails = set()
            all_phones = set()
            website = None
            
            for query in search_queries:
                search_url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
                response = await self.fetch_url(
                    search_url,
                    headers={'User-Agent': self.user_agent.random}
                )
                
                if response:
                    soup = BeautifulSoup(response, 'html.parser')
                    text = soup.get_text()
                    
                    emails, phones = self.extract_contact_info(text)
                    all_emails.update(emails)
                    all_phones.update(phones)
                    
                    if not website:
                        for link in soup.find_all('a'):
                            href = link.get('href', '')
                            if ('google' not in href.lower() and 
                                company_name.lower() in href.lower()):
                                website = href
                                break
                
                await asyncio.sleep(self.rate_limit_delay)
            
            return {
                'emails': all_emails,
                'phones': all_phones,
                'website': website
            }
        except Exception as e:
            logging.error(f"Google search error: {str(e)}")
        return None

    # Implement other search methods similarly with async support
    async def search_indiamart(self, company_name):
        try:
            search_url = f"https://dir.indiamart.com/search.mp?ss={urllib.parse.quote(company_name)}"
            response = await self.fetch_url(
                search_url,
                headers={
                    'User-Agent': self.user_agent.random,
                    'Referer': 'https://dir.indiamart.com'
                }
            )
            
            if response:
                soup = BeautifulSoup(response, 'html.parser')
                text = soup.get_text()
                
                emails, phones = self.extract_contact_info(text)
                
                # Extract website if available
                website = None
                website_elements = soup.find_all('a', href=True)
                for elem in website_elements:
                    href = elem.get('href', '')
                    if ('indiamart.com' not in href.lower() and 
                        any(ext in href.lower() for ext in ['.com', '.in', '.org', '.net'])):
                        website = href
                        break
                
                return {
                    'emails': emails,
                    'phones': phones,
                    'website': website
                }
        except Exception as e:
            logging.error(f"IndiaMart search error: {str(e)}")
        return None

    async def search_justdial(self, company_name):
        try:
            search_url = f"https://www.justdial.com/Search?q={urllib.parse.quote(company_name)}"
            response = await self.fetch_url(
                search_url,
                headers={
                    'User-Agent': self.user_agent.random,
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'Referer': 'https://www.justdial.com'
                }
            )
            
            if response:
                soup = BeautifulSoup(response, 'html.parser')
                # JustDial specific class for contact information
                contact_divs = soup.find_all('div', {'class': ['contact-info', 'store-details']})
                
                all_emails = set()
                all_phones = set()
                website = None
                
                for div in contact_divs:
                    text = div.get_text()
                    emails, phones = self.extract_contact_info(text)
                    all_emails.update(emails)
                    all_phones.update(phones)
                
                # Look for website links
                website_links = soup.find_all('a', {'class': ['web-link', 'website-link']})
                if website_links:
                    for link in website_links:
                        href = link.get('href', '')
                        if 'justdial.com' not in href.lower():
                            website = href
                            break
                
                return {
                    'emails': all_emails,
                    'phones': all_phones,
                    'website': website
                }
        except Exception as e:
            logging.error(f"JustDial search error: {str(e)}")
        return None

    async def search_zaubacorp(self, company_name):
        try:
            search_url = f"https://www.zaubacorp.com/company-search/{urllib.parse.quote(company_name)}"
            response = await self.fetch_url(
                search_url,
                headers={
                    'User-Agent': self.user_agent.random,
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'
                }
            )
            
            if response:
                soup = BeautifulSoup(response, 'html.parser')
                # Find company details div
                company_div = soup.find('div', {'class': ['company-details', 'company-info']})
                
                if company_div:
                    text = company_div.get_text()
                    emails, phones = self.extract_contact_info(text)
                    
                    # Look for website in company information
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
            logging.error(f"Zaubacorp search error: {str(e)}")
        return None

    async def search_linkedin(self, company_name):
        try:
            # Format company name for LinkedIn URL
            formatted_name = company_name.lower().replace(' ', '-')
            search_url = f"https://www.linkedin.com/company/{formatted_name}"
            
            # LinkedIn requires proper headers to avoid blocks
            response = await self.fetch_url(
                search_url,
                headers={
                    'User-Agent': self.user_agent.random,
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'Referer': 'https://www.linkedin.com'
                }
            )
            
            if response:
                soup = BeautifulSoup(response, 'html.parser')
                
                # Extract contact information
                contact_info = soup.find_all(['div', 'span'], {'class': ['contact-info', 'website-url']})
                
                all_emails = set()
                all_phones = set()
                website = None
                social_links = {}
                
                for info in contact_info:
                    text = info.get_text()
                    emails, phones = self.extract_contact_info(text)
                    all_emails.update(emails)
                    all_phones.update(phones)
                
                # Try to find website
                website_elem = soup.find('a', {'class': ['website-url', 'org-website']})
                if website_elem:
                    website = website_elem.get('href')
                
                social_links['linkedin'] = search_url
                
                return {
                    'emails': all_emails,
                    'phones': all_phones,
                    'website': website,
                    'social_links': social_links
                }
        except Exception as e:
            logging.error(f"LinkedIn search error: {str(e)}")
        return None

    async def search_tradeindia(self, company_name):
        try:
            search_url = f"https://www.tradeindia.com/search.html?keyword={urllib.parse.quote(company_name)}"
            response = await self.fetch_url(
                search_url,
                headers={
                    'User-Agent': self.user_agent.random,
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'Referer': 'https://www.tradeindia.com'
                }
            )
            
            if response:
                soup = BeautifulSoup(response, 'html.parser')
                
                # Find company listings
                listings = soup.find_all('div', {'class': ['listing-item', 'supplier-info']})
                
                all_emails = set()
                all_phones = set()
                website = None
                
                for listing in listings:
                    text = listing.get_text()
                    emails, phones = self.extract_contact_info(text)
                    all_emails.update(emails)
                    all_phones.update(phones)
                    
                    # Look for website
                    if not website:
                        website_elem = listing.find('a', {'class': ['visit-website', 'website-link']})
                        if website_elem:
                            website = website_elem.get('href')
                
                return {
                    'emails': all_emails,
                    'phones': all_phones,
                    'website': website
                }
        except Exception as e:
            logging.error(f"TradeIndia search error: {str(e)}")
        return None

    async def search_yellowpages(self, company_name):
        try:
            search_url = f"https://www.yellowpages.com/search?search_terms={urllib.parse.quote(company_name)}&geo_location_terms=India"
            response = await self.fetch_url(
                search_url,
                headers={
                    'User-Agent': self.user_agent.random,
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'
                }
            )
            
            if response:
                soup = BeautifulSoup(response, 'html.parser')
                
                # Find business listings
                listings = soup.find_all('div', {'class': ['business-card', 'listing']})
                
                all_emails = set()
                all_phones = set()
                website = None
                
                for listing in listings:
                    text = listing.get_text()
                    emails, phones = self.extract_contact_info(text)
                    all_emails.update(emails)
                    all_phones.update(phones)
                    
                    # Try to find website
                    if not website:
                        website_elem = listing.find('a', {'class': ['website', 'track-visit-website']})
                        if website_elem:
                            website = website_elem.get('href')
                
                return {
                    'emails': all_emails,
                    'phones': all_phones,
                    'website': website
                }
        except Exception as e:
            logging.error(f"YellowPages search error: {str(e)}")
        return None
    
    async def scraping_worker(self, company_name):
        """Worker function to process a single company"""
        try:
            self.status_var.set(f"Processing: {company_name}")
            result = await self.search_company(company_name)
            with self.results_lock:
                self.results.append(result)
                self.root.after(0, self.add_result_to_tree, result)
        except Exception as e:
            logging.error(f"Error processing company {company_name}: {str(e)}")

    async def process_companies_batch(self, companies):
        """Process a batch of companies concurrently"""
        tasks = [self.scraping_worker(company) for company in companies]
        await asyncio.gather(*tasks)

    def start_scraping(self):
        """Start the scraping process"""
        if not self.validate_input():
            return

        try:
            # Read company names
            file_path = self.file_path.get()
            if file_path.endswith('.xlsx'):
                df = pd.read_excel(file_path, engine='openpyxl')
            else:
                df = pd.read_csv(file_path)

            self.companies = df.iloc[:, 0].dropna().tolist()

            if not self.companies:
                messagebox.showerror("Error", "No company names found in the file")
                return

            # Clear previous results
            self.results = []
            for item in self.tree.get_children():
                self.tree.delete(item)

            # Update button states
            self.start_button.configure(state=tk.DISABLED)
            self.pause_button.configure(state=tk.NORMAL)
            self.export_button.configure(state=tk.DISABLED)

            # Start scraping in a separate thread
            self.is_running = True
            self.is_paused = False
            threading.Thread(target=self.scraping_thread, daemon=True).start()

        except Exception as e:
            messagebox.showerror("Error", f"Error loading file: {str(e)}")
            logging.error(f"Error starting scraping: {str(e)}")

    def scraping_thread(self):
        """Main scraping thread"""
        try:
            # Set up asyncio event loop for this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            total_companies = len(self.companies)
            batch_size = 5  # Process 5 companies at a time

            # Process companies in batches
            for i in range(0, total_companies, batch_size):
                if not self.is_running:
                    break

                while self.is_paused:
                    time.sleep(1)
                    if not self.is_running:
                        break

                # Get the current batch
                batch = self.companies[i:i + batch_size]
                
                # Process batch
                loop.run_until_complete(self.process_companies_batch(batch))

                # Update progress
                self.root.after(0, self.update_progress, min(i + batch_size, total_companies), total_companies)

                # Delay between batches
                time.sleep(self.rate_limit_delay)

        except Exception as e:
            logging.error(f"Error in scraping thread: {str(e)}")
        finally:
            loop.close()
            self.root.after(0, self.scraping_completed)

    async def search_company(self, company_name):
        """Search for company information across all sources"""
        try:
            sources = []
            all_emails = set()
            all_phones = set()
            website = None
            social_links = {}

            # Define search methods
            search_methods = {
                'Google': self.search_google,
                'IndiaMart': self.search_indiamart,
                'JustDial': self.search_justdial,
                'Zaubacorp': self.search_zaubacorp,
                'LinkedIn': self.search_linkedin,
                'TradeIndia': self.search_tradeindia,
                'YellowPages': self.search_yellowpages
            }

            # Execute all searches concurrently
            tasks = []
            for source_name, search_method in search_methods.items():
                task = asyncio.create_task(self.execute_search(source_name, search_method, company_name))
                tasks.append(task)

            results = await asyncio.gather(*tasks)

            # Process results
            for result in results:
                if result and result.get('success'):
                    source_name = result['source']
                    data = result['data']
                    
                    if data and (data.get('emails') or data.get('phones') or data.get('website')):
                        sources.append(source_name)
                        all_emails.update(data.get('emails', set()))
                        all_phones.update(data.get('phones', set()))
                        if not website and data.get('website'):
                            website = data.get('website')
                        social_links.update(data.get('social_links', {}))

            return {
                'company': company_name,
                'emails': list(all_emails) if all_emails else ['Not found'],
                'phones': list(all_phones) if all_phones else ['Not found'],
                'website': website if website else 'Not found',
                'sources': ', '.join(sources) if sources else 'No sources found',
                'social_links': social_links
            }

        except Exception as e:
            logging.error(f"Error processing company {company_name}: {str(e)}")
            return {
                'company': company_name,
                'emails': ['Error occurred'],
                'phones': ['Error occurred'],
                'website': 'Error occurred',
                'sources': 'Error',
                'social_links': {}
            }

    async def execute_search(self, source_name, search_method, company_name):
        """Execute a single source search with retries"""
        for attempt in range(3):
            try:
                result = await search_method(company_name)
                if result:
                    return {'success': True, 'source': source_name, 'data': result}
                break
            except Exception as e:
                logging.error(f"Error in {source_name} search (attempt {attempt + 1}): {str(e)}")
                await asyncio.sleep(1)
        return {'success': False, 'source': source_name}

if __name__ == "__main__":
    scraper = CompanyInfoScraper()
    scraper.run()