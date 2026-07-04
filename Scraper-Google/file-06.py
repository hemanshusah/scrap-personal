import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import pickle
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import pdfplumber
import threading
import os
from datetime import datetime
import sys
import subprocess
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from concurrent.futures import ThreadPoolExecutor
import aiohttp
import asyncio
from fake_useragent import UserAgent
import sqlite3
from urllib.parse import urlparse
import logging
from tqdm import tqdm
import json

class CompanyInfoScraper:
    def __init__(self):
        self.processed_companies = set()
        self.results = []
        self.is_paused = False
        self.drivers = {}  # Pool of WebDriver instances
        self.current_company_index = 0
        self.total_companies = 0
        self.start_time = None
        self.setup_logging()
        self.setup_database()
        self.setup_gui()
        self.max_threads = 5  # Configurable number of parallel threads
        self.rate_limit = 1.0  # Seconds between requests
        self.last_request_time = {}
        self.user_agent = UserAgent()
        
    def setup_database(self):
        """Initialize SQLite database for caching and persistence"""
        self.db_path = os.path.join("scraper_logs", "scraper_cache.db")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS company_cache (
                    company_name TEXT PRIMARY KEY,
                    email TEXT,
                    phone TEXT,
                    website TEXT,
                    last_updated TIMESTAMP
                )
            ''')
            
            conn.execute('''
                CREATE TABLE IF NOT EXISTS domain_blacklist (
                    domain TEXT PRIMARY KEY,
                    reason TEXT,
                    added_date TIMESTAMP
                )
            ''')
    
    def setup_logging(self):
        """Enhanced logging setup with rotation and different log levels"""
        self.log_dir = "scraper_logs"
        os.makedirs(self.log_dir, exist_ok=True)
        
        # Configure logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(os.path.join(self.log_dir, "scraper.log")),
                logging.StreamHandler()
            ]
        )
        
        # Create separate error log
        error_handler = logging.FileHandler(os.path.join(self.log_dir, "error.log"))
        error_handler.setLevel(logging.ERROR)
        logging.getLogger().addHandler(error_handler)

    async def get_company_info_async(self, company_name):
        """Asynchronous version of company info retrieval"""
        if company_name in self.processed_companies:
            return None
            
        # Check cache first
        cached_info = self.get_cached_info(company_name)
        if cached_info:
            return cached_info
            
        contact_info = {
            'company_name': company_name,
            'email': set(),
            'phone': set(),
            'website': None
        }
        
        async with aiohttp.ClientSession() as session:
            tasks = [
                self._search_business_directories_async(session, company_name),
                self._search_company_website_async(session, company_name),
                self._search_linkedin_async(session, company_name),
                self._search_google_async(session, company_name)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, dict):
                    contact_info['email'].update(result.get('email', set()))
                    contact_info['phone'].update(result.get('phone', set()))
                    if result.get('website'):
                        contact_info['website'] = result['website']
        
        # Cache the results
        self.cache_company_info(contact_info)
        self.processed_companies.add(company_name)
        return contact_info

    def get_cached_info(self, company_name):
        """Retrieve cached company information"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT * FROM company_cache WHERE company_name = ? AND last_updated > datetime('now', '-30 day')",
                (company_name,)
            )
            result = cursor.fetchone()
            
            if result:
                return {
                    'company_name': result[0],
                    'email': set(result[1].split(';')) if result[1] else set(),
                    'phone': set(result[2].split(';')) if result[2] else set(),
                    'website': result[3]
                }
        return None

    def cache_company_info(self, info):
        """Cache company information to database"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO company_cache
                (company_name, email, phone, website, last_updated)
                VALUES (?, ?, ?, ?, datetime('now'))
                """,
                (
                    info['company_name'],
                    ';'.join(info['email']),
                    ';'.join(info['phone']),
                    info.get('website'),
                )
            )

    async def _search_business_directories_async(self, session, company_name):
        """Asynchronous business directory search"""
        directories = [
            f"https://www.zaubacorp.com/company-search/{company_name}",
            f"https://www.indiamart.com/{company_name.lower().replace(' ', '-')}",
            f"https://www.justdial.com/search/{company_name}"
        ]
        
        contact_info = {'email': set(), 'phone': set()}
        
        for url in directories:
            try:
                headers = {'User-Agent': self.user_agent.random}
                await self._respect_rate_limit(urlparse(url).netloc)
                
                async with session.get(url, headers=headers, timeout=10) as response:
                    if response.status == 200:
                        content = await response.text()
                        soup = BeautifulSoup(content, 'html.parser')
                        self._extract_contact_info_enhanced(soup, contact_info)
            except Exception as e:
                logging.error(f"Directory search failed for {url}: {str(e)}")
                continue
                
        return contact_info

    async def _search_company_website_async(self, session, company_name):
        """Asynchronous company website search with improved extraction"""
        try:
            search_url = f"https://www.google.com/search?q={company_name} official website"
            headers = {'User-Agent': self.user_agent.random}
            await self._respect_rate_limit('google.com')
            
            async with session.get(search_url, headers=headers) as response:
                if response.status == 200:
                    content = await response.text()
                    soup = BeautifulSoup(content, 'html.parser')
                    
                    results = soup.select('.g')
                    contact_info = {'email': set(), 'phone': set(), 'website': None}
                    
                    for result in results[:3]:
                        try:
                            link = result.select_one('a')['href']
                            if self._is_company_website(link, company_name):
                                contact_info['website'] = link
                                await self._scrape_contact_pages_async(session, link, contact_info)
                        except Exception as e:
                            logging.error(f"Error processing search result: {str(e)}")
                            continue
                    
                    return contact_info
                    
        except Exception as e:
            logging.error(f"Company website search failed: {str(e)}")
            return None

    async def _scrape_contact_pages_async(self, session, base_url, contact_info):
        """Asynchronously scrape contact pages from company website"""
        contact_paths = ['contact', 'contact-us', 'about-us', 'about']
        
        for path in contact_paths:
            try:
                url = f"{base_url.rstrip('/')}/{path}"
                headers = {'User-Agent': self.user_agent.random}
                await self._respect_rate_limit(urlparse(url).netloc)
                
                async with session.get(url, headers=headers, timeout=10) as response:
                    if response.status == 200:
                        content = await response.text()
                        soup = BeautifulSoup(content, 'html.parser')
                        self._extract_contact_info_enhanced(soup, contact_info)
            except Exception as e:
                logging.error(f"Error scraping contact page {url}: {str(e)}")
                continue

    def _extract_contact_info_enhanced(self, soup, contact_info):
        """Enhanced contact information extraction with additional patterns"""
        # Extract emails
        email_patterns = [
            r'[\w\.-]+@[\w\.-]+\.\w+',
            r'mailto:[\w\.-]+@[\w\.-]+\.\w+',
            r'[\w\.-]+\s*@\s*[\w\.-]+\.\w+',
            r'[\w\.-]+\[at\][\w\.-]+\.\w+',
            r'[\w\.-]+\(at\)[\w\.-]+\.\w+'
        ]
        
        # Look for emails in text content
        text_content = soup.get_text()
        for pattern in email_patterns:
            emails = re.findall(pattern, text_content, re.IGNORECASE)
            contact_info['email'].update(self._clean_emails(emails))
        
        # Look for emails in specific HTML elements
        email_elements = soup.select('a[href^="mailto:"], .email, .contact-email')
        for element in email_elements:
            if 'href' in element.attrs:
                email = element['href'].replace('mailto:', '')
                if self._is_valid_email(email):
                    contact_info['email'].add(email)
        
        # Extract phone numbers with international formats
        phone_patterns = [
            r'(?:\+?91[-. ]?)?\(?([0-9]{3})\)?[-. ]?([0-9]{3})[-. ]?([0-9]{4})',
            r'(?:\+?1[-. ]?)?\(?([0-9]{3})\)?[-. ]?([0-9]{3})[-. ]?([0-9]{4})',
            r'([0-9]{4})[-. ]?([0-9]{3})[-. ]?([0-9]{3})',
            r'(\+\d{1,3}[-. ]?)?\(?([0-9]{3})\)?[-. ]?([0-9]{3})[-. ]?([0-9]{4})',
            r'([0-9]{10})'
        ]
        
        # Look for phone numbers in text content
        for pattern in phone_patterns:
            phones = re.findall(pattern, text_content)
            contact_info['phone'].update(self._format_phone_numbers(phones))
        
        # Look for phone numbers in specific HTML elements
        phone_elements = soup.select('a[href^="tel:"], .phone, .contact-phone')
        for element in phone_elements:
            if 'href' in element.attrs:
                phone = element['href'].replace('tel:', '')
                formatted_phone = self._format_phone_number(phone)
                if formatted_phone:
                    contact_info['phone'].add(formatted_phone)

    async def _respect_rate_limit(self, domain):
        """Implement rate limiting per domain"""
        if domain in self.last_request_time:
            elapsed = time.time() - self.last_request_time[domain]
            if elapsed < self.rate_limit:
                await asyncio.sleep(self.rate_limit - elapsed)
        self.last_request_time[domain] = time.time()

    def start_scraping_enhanced(self):
        """Enhanced scraping with progress tracking and error handling"""
        try:
            self.load_progress()
            self.companies = self.extract_companies_from_pdf()
            self.total_companies = len(self.companies)
            
            if not self.companies:
                raise ValueError("No company names found in the PDF!")
            
            self.progress_bar['value'] = 0
            self.start_time = time.time()
            
            # Create thread pool
            with ThreadPoolExecutor(max_workers=self.max_threads) as executor:
                # Process companies in batches
                batch_size = 10
                for i in range(0, len(self.companies), batch_size):
                    if self.is_paused:
                        return
                    
                    batch = self.companies[i:i + batch_size]
                    futures = []
                    
                    for company in batch:
                        if company not in self.processed_companies:
                            future = executor.submit(
                                asyncio.run,
                                self.get_company_info_async(company)
                            )
                            futures.append((company, future))
                    
                    # Process completed futures
                    for company, future in futures:
                        try:
                            info = future.result()
                            if info:
                                self.results.append(info)
                                self.update_stats()
                                self.save_progress()
                        except Exception as e:
                            logging.error(f"Error processing {company}: {str(e)}")
                            continue
                        
                        self.update_progress(company)
            
            self.cleanup_drivers()
            self.log_message("Scraping completed successfully!")
            
        except Exception as e:
            error_msg = f"Error during scraping: {str(e)}"
            logging.error(error_msg)
            messagebox.showerror("Error", error_msg)
            
        finally:
            self.pause_button.config(state=tk.DISABLED)
            self.start_button.config(state=tk.NORMAL)

    def cleanup_drivers(self):
        """Clean up WebDriver instances"""
        for driver in self.drivers.values():
            try:
                driver.quit()
            except:
                pass
        self.drivers.clear()

    def export_results_enhanced(self):
        """Enhanced export functionality with additional formats and features"""
        if not self.results:
            messagebox.showwarning("Warning", "No results to export!")
            return
        
        try:
            # Create DataFrame with additional metadata
            rows = []
            for result in self.results:
                company_name = result['company_name']
                emails = result['email']
                phones = result['phone']
                website = result.get('website', '')
                
                if not emails and not phones:
                    rows.append({
                        'Company Name': company_name,
                        'Email': '',
                        'Phone': '',
                        'Website': website,
                        'DIPP Number': self.get_dipp_number(company_name),
                        'Source': 'PDF Extract',
                        'Last Updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                else:
                    for email in (emails if emails else ['']):
                        for phone in (phones if phones else ['']):
                            rows.append({
                                'Company Name': company_name,
                                'Email': email,
                                'Phone': phone,
                                'Website': website,
                                'DIPP Number': self.get_dipp_number(company_name),
                                'Source': 'Web Scraping',
                                'Last Updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            })
            
            df = pd.DataFrame(rows)
            
            # Get export format from user
            export_formats = {
                'Excel (.xlsx)': ('.xlsx', self._export_excel),
                'CSV (.csv)': ('.csv', self._export_csv),
                'JSON (.json)': ('.json', self._export_json)
            }
            
            format_choice = messagebox.askquestion(
                "Export Format",
                "Would you like to export in multiple formats?",
                icon='question'
            )
            
            if format_choice == 'yes':
                # Export in all formats
                self._export_all_formats(df, export_formats)
            else:
                # Let user choose single format
                format_window = tk.Toplevel(self.root)
                format_window.title("Choose Export Format")
                format_window.geometry("300x150")
                
                selected_format = tk.StringVar(value=list(export_formats.keys())[0])
                
                for format_name in export_formats.keys():
                    ttk.Radiobutton(
                        format_window,
                        text=format_name,
                        variable=selected_format,
                        value=format_name
                    ).pack(pady=5)
                
                def export_selected():
                    format_name = selected_format.get()
                    ext, export_func = export_formats[format_name]
                    self._export_single_format(df, format_name, ext, export_func)
                    format_window.destroy()
                
                ttk.Button(
                    format_window,
                    text="Export",
                    command=export_selected
                ).pack(pady=10)
            
        except Exception as e:
            error_msg = f"Error exporting results: {str(e)}"
            logging.error(error_msg)
            messagebox.showerror("Error", error_msg)

    def _export_all_formats(self, df, export_formats):
        """Export data in all available formats"""
        try:
            # Create export directory
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            export_dir = os.path.join("exports", f"export_{timestamp}")
            os.makedirs(export_dir, exist_ok=True)
            
            # Export in each format
            for format_name, (ext, export_func) in export_formats.items():
                filename = f"company_info_{timestamp}{ext}"
                filepath = os.path.join(export_dir, filename)
                export_func(df, filepath)
            
            messagebox.showinfo(
                "Success",
                f"Results exported to multiple formats in:\n{export_dir}"
            )
            self._open_export_directory(export_dir)
            
        except Exception as e:
            raise Exception(f"Error in multi-format export: {str(e)}")

    def _export_single_format(self, df, format_name, ext, export_func):
        """Export data in a single format"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_filename = f"company_info_{timestamp}{ext}"
            
            export_path = filedialog.asksaveasfilename(
                defaultextension=ext,
                filetypes=[(format_name, f"*{ext}")],
                initialfile=default_filename
            )
            
            if export_path:
                export_func(df, export_path)
                messagebox.showinfo(
                    "Success",
                    f"Results exported successfully to {export_path}"
                )
                self._open_export_directory(os.path.dirname(export_path))
                
        except Exception as e:
            raise Exception(f"Error in single-format export: {str(e)}")

    def _export_excel(self, df, filepath):
        """Export to Excel with enhanced formatting"""
        try:
            writer = pd.ExcelWriter(filepath, engine='xlsxwriter')
            df.to_excel(writer, index=False, sheet_name='Company Information')
            
            workbook = writer.book
            worksheet = writer.sheets['Company Information']
            
            # Add formats
            header_format = workbook.add_format({
                'bold': True,
                'bg_color': '#4F81BD',
                'font_color': 'white',
                'border': 1,
                'text_wrap': True,
                'valign': 'vcenter',
                'align': 'center'
            })
            
            data_format = workbook.add_format({
                'border': 1,
                'text_wrap': True,
                'valign': 'vcenter'
            })
            
            # Format headers
            for col_num, value in enumerate(df.columns.values):
                worksheet.write(0, col_num, value, header_format)
            
            # Format data cells
            for row_num in range(1, len(df) + 1):
                for col_num in range(len(df.columns)):
                    worksheet.write(row_num, col_num, df.iloc[row_num-1, col_num], data_format)
            
            # Add auto-filter
            worksheet.autofilter(0, 0, len(df), len(df.columns) - 1)
            
            # Adjust column widths
            for idx, col in enumerate(df.columns):
                series = df[col]
                max_len = max(
                    series.astype(str).apply(len).max(),
                    len(str(series.name))
                ) + 2
                worksheet.set_column(idx, idx, min(max_len, 50))
            
            # Add summary sheet
            summary_sheet = workbook.add_worksheet('Summary')
            summary_data = {
                'Total Companies': len(df['Company Name'].unique()),
                'Companies with Email': len(df[df['Email'] != '']['Company Name'].unique()),
                'Companies with Phone': len(df[df['Phone'] != '']['Company Name'].unique()),
                'Total Emails Found': len(df[df['Email'] != '']),
                'Total Phone Numbers Found': len(df[df['Phone'] != '']),
                'Export Date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            summary_format = workbook.add_format({
                'bold': True,
                'border': 1,
                'align': 'center'
            })
            
            for i, (key, value) in enumerate(summary_data.items()):
                summary_sheet.write(i, 0, key, summary_format)
                summary_sheet.write(i, 1, value)
                
            summary_sheet.set_column(0, 0, 25)
            summary_sheet.set_column(1, 1, 15)
            
            writer.close()
            
        except Exception as e:
            raise Exception(f"Error in Excel export: {str(e)}")

    def _export_csv(self, df, filepath):
        """Export to CSV with proper encoding"""
        df.to_csv(filepath, index=False, encoding='utf-8-sig')

    def _export_json(self, df, filepath):
        """Export to JSON with additional metadata"""
        export_data = {
            'metadata': {
                'export_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'total_records': len(df),
                'unique_companies': len(df['Company Name'].unique())
            },
            'data': df.to_dict(orient='records')
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

    def _open_export_directory(self, directory):
        """Open the export directory based on OS"""
        try:
            if sys.platform == 'darwin':  # macOS
                subprocess.run(['open', directory])
            elif sys.platform == 'win32':  # Windows
                os.startfile(directory)
            else:  # Linux
                subprocess.run(['xdg-open', directory])
        except Exception as e:
            logging.error(f"Error opening export directory: {str(e)}")

    def run(self):
        """Start the application with enhanced error handling"""
        try:
            self.root.protocol("WM_DELETE_WINDOW", self.cleanup)
            self.root.mainloop()
        except Exception as e:
            logging.error(f"Application error: {str(e)}")
            messagebox.showerror("Error", "Application encountered an error and needs to close.")
        finally:
            self.cleanup()

if __name__ == "__main__":
    try:
        scraper = CompanyInfoScraper()
        scraper.run()
    except Exception as e:
        logging.error(f"Failed to start application: {str(e)}")
        messagebox.showerror("Error", "Failed to start the application.")