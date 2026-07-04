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
        self.setup_gui()
        self.results = []
        self.results_lock = Lock()
        self.is_running = False
        self.is_paused = False
        self.user_agent = UserAgent()
        self.session = self.setup_session()
        self.driver = None  # Initialize driver only when needed
        self.request_queue = Queue()
        self.rate_limit_delay = 1.0  # Default delay between requests
        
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

    @lru_cache(maxsize=1000)
    def get_driver(self):
        """Lazy initialization of webdriver with caching"""
        if not self.driver:
            try:
                chromedriver_autoinstaller.install()
                chrome_options = webdriver.ChromeOptions()
                chrome_options.add_argument('--headless')
                chrome_options.add_argument('--disable-gpu')
                chrome_options.add_argument('--no-sandbox')
                chrome_options.add_argument('--disable-dev-shm-usage')
                chrome_options.add_argument(f'user-agent={self.user_agent.random}')
                chrome_options.add_argument('--disable-blink-features=AutomationControlled')
                chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
                chrome_options.add_experimental_option('useAutomationExtension', False)
                
                self.driver = webdriver.Chrome(options=chrome_options)
                self.driver.set_page_load_timeout(20)
            except Exception as e:
                logging.error(f"Browser setup error: {str(e)}")
                return None
        return self.driver

    async def fetch_url(self, url, headers=None):
        """Asynchronous URL fetcher with retries"""
        async with aiohttp.ClientSession() as session:
            for attempt in range(3):
                try:
                    async with session.get(url, headers=headers or {}, timeout=15) as response:
                        if response.status == 200:
                            return await response.text()
                except Exception as e:
                    if attempt == 2:
                        logging.error(f"Failed to fetch {url}: {str(e)}")
                    await asyncio.sleep(1)
            return None

    def extract_contact_info(self, text):
        """Optimized contact information extraction"""
        if not text:
            return set(), set()

        # Compiled regex patterns for better performance
        email_patterns = [
            re.compile(r'[\w\.-]+@[\w\.-]+\.\w+', re.I),
            re.compile(r'[\w\.-]+\s*(?:@|\[at\]|\(at\))\s*[\w\.-]+\.\w+', re.I),
            re.compile(r'mailto:[\w\.-]+@[\w\.-]+\.\w+', re.I)
        ]
        
        phone_patterns = [
            re.compile(r'\+91[\s-]?\d{10}'),
            re.compile(r'91[\s-]?\d{10}'),
            re.compile(r'0?\d{10}'),
            re.compile(r'\(\d{3,4}\)[\s-]?\d{6,7}'),
            re.compile(r'\d{3}[\s-]?\d{3}[\s-]?\d{4}')
        ]

        emails = set()
        phones = set()

        # Process in chunks for large texts
        chunk_size = 5000
        for i in range(0, len(text), chunk_size):
            chunk = text[i:i + chunk_size]
            
            for pattern in email_patterns:
                found_emails = pattern.findall(chunk.lower())
                for email in found_emails:
                    email = re.sub(r'\s*(?:\[at\]|\(at\))\s*', '@', email)
                    email = email.replace('mailto:', '').strip()
                    if self.validate_email(email):
                        emails.add(email)

            for pattern in phone_patterns:
                found_phones = pattern.findall(chunk)
                for phone in found_phones:
                    clean_phone = self.clean_phone(phone)
                    if clean_phone:
                        phones.add(clean_phone)

        return emails, phones

    async def search_company(self, company_name):
        """Asynchronous company search with concurrent source checking"""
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

            # Create tasks for concurrent execution
            tasks = []
            for source_name, search_method in search_methods.items():
                tasks.append(self.execute_search(source_name, search_method, company_name))

            # Execute all searches concurrently
            results = await asyncio.gather(*tasks)

            # Process results
            for result in results:
                if result and result.get('success'):
                    source_name = result['source']
                    data = result['data']
                    
                    if data.get('emails') or data.get('phones') or data.get('website'):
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
        """Execute a single source search with error handling and retries"""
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

    def start_scraping(self):
        """Improved scraping initialization with better error handling"""
        if not self.validate_input():
            return

        try:
            # Read company names efficiently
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

            # Start scraping with improved threading
            self.is_running = True
            threading.Thread(target=self.scraping_thread, daemon=True).start()

        except Exception as e:
            messagebox.showerror("Error", f"Error loading file: {str(e)}")
            logging.error(f"Error starting scraping: {str(e)}")

    def scraping_thread(self):
        """Improved scraping thread with better resource management"""
        asyncio.set_event_loop(asyncio.new_event_loop())
        
        total = len(self.companies)
        batch_size = 5  # Process companies in batches
        
        try:
            for i in range(0, total, batch_size):
                if not self.is_running:
                    break

                while self.is_paused:
                    time.sleep(1)
                    if not self.is_running:
                        break

                # Process batch of companies
                batch = self.companies[i:i + batch_size]
                tasks = [self.search_company(company) for company in batch]
                
                # Run batch asynchronously
                loop = asyncio.get_event_loop()
                batch_results = loop.run_until_complete(asyncio.gather(*tasks))

                # Update results and GUI
                for result in batch_results:
                    with self.results_lock:
                        self.results.append(result)
                        self.root.after(0, self.add_result_to_tree, result)

                # Update progress
                self.root.after(0, self.update_progress, min(i + batch_size, total), total)
                
                # Controlled delay between batches
                time.sleep(self.rate_limit_delay)

        except Exception as e:
            logging.error(f"Error in scraping thread: {str(e)}")
        finally:
            self.root.after(0, self.scraping_completed)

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

if __name__ == "__main__":
    scraper = CompanyInfoScraper()
    scraper.run()