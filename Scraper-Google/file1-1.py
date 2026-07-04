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
import json
import logging
from concurrent.futures import ThreadPoolExecutor
import asyncio
import aiohttp
from urllib.parse import urlparse
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

class CompanyInfoScraper:
    def __init__(self):
        """Initialize the scraper with basic configuration"""
        try:
            # Initialize basic variables
            self.processed_companies = set()
            self.results = []
            self.is_paused = False
            self.drivers = {}
            self.current_company_index = 0
            self.total_companies = 0
            self.start_time = None
            self.pdf_path = None
            self.companies = []
            
            # Update max_threads based on CPU cores
            self.max_threads = min(5, (os.cpu_count() or 1))
            self.rate_limit = 1.0
            self.last_request_time = {}
            
            # Setup logging first
            self.setup_logging()
            
            # Create necessary directories
            self.create_directories()
            
            # Initialize GUI
            self.setup_gui()
            
            # Initialize browser settings
            self.setup_browser()
            
            logging.info("Scraper initialized successfully")
            self.log_message("Application started successfully")
            
        except Exception as e:
            logging.error(f"Initialization error: {str(e)}")
            raise
    
    def select_pdf(self):
        """Handle PDF file selection"""
        try:
            # Open file dialog for PDF selection
            self.pdf_path = filedialog.askopenfilename(
                title="Select PDF File",
                filetypes=[("PDF files", "*.pdf")]
            )
            
            if self.pdf_path:
                # Update GUI with selected file
                self.file_label.config(text=f"Selected: {os.path.basename(self.pdf_path)}")
                self.log_message(f"Selected PDF file: {self.pdf_path}")
                
                # Extract companies for preview
                companies = self.extract_companies_from_pdf()
                if companies:
                    self.total_companies = len(companies)
                    self.progress_counter.config(
                        text=f"Found {self.total_companies} companies in PDF"
                    )
                    
                    # Show sample of found companies
                    sample_size = min(5, len(companies))
                    sample_text = "\n".join([f"- {companies[i]}" for i in range(sample_size)])
                    self.log_message(
                        f"Sample of found companies:\n{sample_text}\n" + 
                        f"... and {len(companies) - sample_size} more"
                    )
                    
                    # Enable start button
                    self.start_button.config(state=tk.NORMAL)
                else:
                    self.log_message("No companies found in the selected PDF", "WARNING")
                    self.progress_counter.config(text="No companies found in PDF")
                    self.start_button.config(state=tk.DISABLED)
                
        except Exception as e:
            error_msg = f"Error selecting PDF: {str(e)}"
            self.log_message(error_msg, "ERROR")
            messagebox.showerror("Error", error_msg)
            self.start_button.config(state=tk.DISABLED)
            
        finally:
            # Update GUI
            self.progress_bar['value'] = 0
            self.current_company_label.config(text="Current Company: None")
            self.stats_label.config(
                text="Companies Processed: 0\nEmails Found: 0\nPhones Found: 0"
            )
            self.root.update()

    def start_scraping_thread(self):
        """Start scraping in a separate thread"""
        try:
            if not hasattr(self, 'pdf_path') or not self.pdf_path:
                messagebox.showerror("Error", "Please select a PDF file first!")
                return
            
            # Disable start button and enable pause button
            self.start_button.config(state=tk.DISABLED)
            self.pause_button.config(state=tk.NORMAL)
            
            # Reset progress tracking
            self.current_company_index = 0
            self.start_time = time.time()
            
            # Start scraping in a separate thread
            thread = threading.Thread(target=self.start_scraping)
            thread.daemon = True
            thread.start()
            
            self.log_message("Started scraping process")
            
        except Exception as e:
            error_msg = f"Error starting scraping thread: {str(e)}"
            self.log_message(error_msg, "ERROR")
            messagebox.showerror("Error", error_msg)
            self.start_button.config(state=tk.NORMAL)
            self.pause_button.config(state=tk.DISABLED)

    def start_scraping(self):
        """Main scraping function"""
        try:
            # Extract companies if not already done
            if not hasattr(self, 'companies') or not self.companies:
                self.companies = self.extract_companies_from_pdf()
            
            self.total_companies = len(self.companies)
            
            if not self.companies:
                self.log_message("No companies found in PDF!", "ERROR")
                return
            
            self.log_message(f"Starting to process {self.total_companies} companies")
            self.progress_bar['value'] = 0
            
            # Create and run event loop
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            async def process_companies():
                # Process companies in batches to manage memory
                batch_size = 5
                for i in range(0, len(self.companies), batch_size):
                    if self.is_paused:
                        self.log_message("Scraping paused")
                        return
                    
                    batch = self.companies[i:i + batch_size]
                    tasks = []
                    
                    for company in batch:
                        if company not in self.processed_companies:
                            tasks.append(self.get_company_info(company))
                    
                    if tasks:
                        results = await asyncio.gather(*tasks, return_exceptions=True)
                        
                        for result in results:
                            if isinstance(result, dict):  # Successful result
                                self.results.append(result)
                                self.update_progress(result['company_name'])
                                self.update_stats()
                                
                        # Save progress periodically
                        self.save_progress()
                    
                    # Brief pause between batches to prevent overloading
                    await asyncio.sleep(1)
            
            # Run the async function
            loop.run_until_complete(process_companies())
            loop.close()
            
            self.log_message("Scraping completed successfully!")
            
        except Exception as e:
            error_msg = f"Error during scraping: {str(e)}"
            self.log_message(error_msg, "ERROR")
            messagebox.showerror("Error", error_msg)
        finally:
            self.pause_button.config(state=tk.DISABLED)
            self.start_button.config(state=tk.NORMAL)
            self.progress_bar['value'] = 100
            self.root.update()

    def update_progress(self, company_name):
        """Update progress indicators"""
        try:
            self.current_company_index += 1
            progress = (self.current_company_index / self.total_companies) * 100
            
            self.progress_bar['value'] = progress
            self.progress_counter.config(
                text=f"Progress: {self.current_company_index}/{self.total_companies} companies"
            )
            self.current_company_label.config(text=f"Current Company: {company_name}")
            
            # Update estimated time remaining
            if self.start_time:
                elapsed_time = time.time() - self.start_time
                if elapsed_time > 0:
                    rate = self.current_company_index / (elapsed_time / 60)  # companies per minute
                    remaining = (self.total_companies - self.current_company_index) / rate if rate > 0 else 0
                    
                    hours = int(remaining // 60)
                    minutes = int(remaining % 60)
                    time_text = f"Estimated time remaining: {hours:02d}:{minutes:02d}"
                    
                    if hasattr(self, 'time_label'):
                        self.time_label.config(text=time_text)
            
            self.root.update()
            
        except Exception as e:
            self.log_message(f"Error updating progress: {str(e)}", "ERROR")

    def update_stats(self):
        """Update statistics display"""
        try:
            total_emails = sum(len(result.get('email', [])) for result in self.results)
            total_phones = sum(len(result.get('phone', [])) for result in self.results)
            
            stats_text = (
                f"Companies Processed: {self.current_company_index}\n"
                f"Emails Found: {total_emails}\n"
                f"Phones Found: {total_phones}"
            )
            
            self.stats_label.config(text=stats_text)
            self.root.update()
            
        except Exception as e:
            self.log_message(f"Error updating stats: {str(e)}", "ERROR")

    def toggle_pause(self):
        """Handle pause/resume functionality"""
        try:
            self.is_paused = not self.is_paused
            button_text = "Resume" if self.is_paused else "Pause"
            self.pause_button.config(text=button_text)
            
            if self.is_paused:
                self.save_progress()
                self.log_message("Scraping paused")
            else:
                self.log_message("Resuming scraping")
                
                # Restart scraping in a new thread if paused
                if hasattr(self, 'companies') and self.companies:
                    thread = threading.Thread(target=self.start_scraping)
                    thread.daemon = True
                    thread.start()
            
        except Exception as e:
            error_msg = f"Error toggling pause: {str(e)}"
            self.log_message(error_msg, "ERROR")
            messagebox.showerror("Error", error_msg)

    def extract_text_from_pdf(self, pdf_path):
        """Extract text from PDF file"""
        try:
            text = ""
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    text += page.extract_text() + "\n"
            return text
        except Exception as e:
            self.log_message(f"Error extracting text from PDF: {str(e)}", "ERROR")
            return ""

    def is_valid_company_name(self, name):
        """Validate company name"""
        if not name:
            return False
            
        # Basic validation rules
        invalid_names = ['company name', 'name', 'entity name', 'n/a', 'none']
        name = name.lower().strip()
        
        return (
            len(name) > 2 and
            name not in invalid_names and
            not name.isdigit() and
            not all(c in '.-_/ ' for c in name)
        )

    def setup_browser(self):
        """Setup browser configurations"""
        self.chrome_options = webdriver.ChromeOptions()
        self.chrome_options.add_argument('--headless')
        self.chrome_options.add_argument('--disable-gpu')
        self.chrome_options.add_argument('--no-sandbox')
        self.chrome_options.add_argument('--disable-dev-shm-usage')
        self.chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        self.chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        self.chrome_options.add_experimental_option('useAutomationExtension', False)

    def create_directories(self):
        """Create necessary directories for the application"""
        try:
            directories = ['scraper_logs', 'exports', 'cache']
            for directory in directories:
                os.makedirs(directory, exist_ok=True)
            logging.info("Directories created successfully")
        except Exception as e:
            logging.error(f"Error creating directories: {str(e)}")
            raise

    def setup_logging(self):
        """Setup logging configuration"""
        try:
            os.makedirs('scraper_logs', exist_ok=True)
            logging.basicConfig(
                level=logging.INFO,
                format='%(asctime)s - %(levelname)s - %(message)s',
                handlers=[
                    logging.FileHandler('scraper_logs/app.log'),
                    logging.StreamHandler()
                ]
            )
            logging.info("Logging setup completed")
        except Exception as e:
            print(f"Error setting up logging: {str(e)}")
            raise

    def setup_gui(self):
        """Initialize the GUI with error handling"""
        try:
            self.root = tk.Tk()
            self.root.title("Company Information Scraper")
            self.root.geometry("800x600")
            
            # Main container
            main_container = ttk.Frame(self.root, padding="10")
            main_container.pack(fill=tk.BOTH, expand=True)
            
            # File Selection Frame
            file_frame = ttk.LabelFrame(main_container, text="File Selection", padding="5")
            file_frame.pack(fill=tk.X, pady=5)
            
            self.file_label = ttk.Label(file_frame, text="No file selected", wraplength=700)
            self.file_label.pack(side=tk.LEFT, padx=5)
            
            ttk.Button(file_frame, text="Select PDF", command=self.select_pdf).pack(side=tk.RIGHT, padx=5)
            
            # Progress Frame
            progress_frame = ttk.LabelFrame(main_container, text="Progress", padding="5")
            progress_frame.pack(fill=tk.X, pady=5)
            
            self.progress_counter = ttk.Label(progress_frame, text="Progress: 0/0 companies")
            self.progress_counter.pack(pady=2)
            
            self.progress_bar = ttk.Progressbar(
                progress_frame,
                orient='horizontal',
                length=300,
                mode='determinate'
            )
            self.progress_bar.pack(fill=tk.X, pady=2)
            
            self.current_company_label = ttk.Label(progress_frame, text="Current Company: None")
            self.current_company_label.pack(pady=2)
            
            # Control Buttons
            control_frame = ttk.Frame(main_container)
            control_frame.pack(fill=tk.X, pady=5)
            
            self.start_button = ttk.Button(
                control_frame,
                text="Start Scraping",
                command=self.start_scraping_thread
            )
            self.start_button.pack(side=tk.LEFT, padx=5)
            
            self.pause_button = ttk.Button(
                control_frame,
                text="Pause",
                command=self.toggle_pause,
                state=tk.DISABLED
            )
            self.pause_button.pack(side=tk.LEFT, padx=5)
            
            self.export_button = ttk.Button(
                control_frame,
                text="Export Results",
                command=self.export_results
            )
            self.export_button.pack(side=tk.LEFT, padx=5)
            
            # Stats Frame
            stats_frame = ttk.LabelFrame(main_container, text="Statistics", padding="5")
            stats_frame.pack(fill=tk.X, pady=5)
            
            self.stats_label = ttk.Label(
                stats_frame,
                text="Companies Processed: 0\nEmails Found: 0\nPhones Found: 0",
                justify=tk.LEFT
            )
            self.stats_label.pack(pady=2)
            
            # Log Frame
            log_frame = ttk.LabelFrame(main_container, text="Log", padding="5")
            log_frame.pack(fill=tk.BOTH, expand=True, pady=5)
            
            self.log_text = tk.Text(log_frame, height=10, wrap=tk.WORD)
            scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
            self.log_text.configure(yscrollcommand=scrollbar.set)
            
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            
            logging.info("GUI setup completed")
            
        except Exception as e:
            logging.error(f"GUI setup error: {str(e)}")
            raise

    def extract_companies_from_pdf(self):
        """Extract company names from PDF"""
        companies = set()
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    self.log_message(f"Processing page {page_num}")
                    text = page.extract_text()
                    
                    # Look for company names in different formats
                    patterns = [
                        r'DIPP\d+\s+([^\n]+)',
                        r'Company Name:\s*([^\n]+)',
                        r'Name of Company:\s*([^\n]+)'
                    ]
                    
                    for pattern in patterns:
                        matches = re.finditer(pattern, text)
                        for match in matches:
                            company_name = match.group(1).strip()
                            if company_name and len(company_name) > 2:  # Basic validation
                                companies.add(company_name)
                    
                    # Also try to extract from tables
                    tables = page.extract_tables()
                    for table in tables:
                        for row in table:
                            if row and len(row) > 1:
                                # Look for company names in each cell
                                for cell in row:
                                    if cell and isinstance(cell, str):
                                        if "DIPP" in cell:
                                            # Extract company name after DIPP number
                                            company_match = re.search(r'DIPP\d+\s+([^\n]+)', cell)
                                            if company_match:
                                                companies.add(company_match.group(1).strip())
            
            return sorted(list(companies))
        except Exception as e:
            self.log_message(f"Error extracting companies: {str(e)}", "ERROR")
            return []

    async def get_company_info(self, company_name):
        """Get company information using multiple sources"""
        if company_name in self.processed_companies:
            return None
            
        contact_info = {
            'company_name': company_name,
            'email': set(),
            'phone': set(),
            'website': None,
            'dipp_number': self.get_dipp_number(company_name)
        }
        
        async with aiohttp.ClientSession() as session:
            tasks = [
                self.search_google(session, company_name),
                self.search_business_directories(session, company_name),
                self.search_linkedin(session, company_name)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, dict):
                    contact_info['email'].update(result.get('email', set()))
                    contact_info['phone'].update(result.get('phone', set()))
                    if result.get('website'):
                        contact_info['website'] = result['website']
        
        self.processed_companies.add(company_name)
        return contact_info
    async def search_google(self, session, company_name):
        """Search Google for company information"""
        try:
            search_url = f"https://www.google.com/search?q={company_name} contact information"
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/91.0.4472.124'}
            
            async with session.get(search_url, headers=headers) as response:
                if response.status == 200:
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    contact_info = {
                        'email': set(),
                        'phone': set(),
                        'website': None
                    }
                    
                    # Extract information from search results
                    search_results = soup.select('.g')
                    for result in search_results[:3]:
                        try:
                            link = result.select_one('a')['href']
                            if self.is_valid_website(link):
                                contact_info['website'] = link
                                # Get contact info from the website
                                website_info = await self.extract_website_info(session, link)
                                contact_info['email'].update(website_info.get('email', set()))
                                contact_info['phone'].update(website_info.get('phone', set()))
                        except Exception as e:
                            continue
                    
                    return contact_info
            
        except Exception as e:
            self.log_message(f"Google search error: {str(e)}", "ERROR")
            return None

    async def search_business_directories(self, session, company_name):
        """Search business directories for company information"""
        directories = [
            f"https://www.indiamart.com/search.html?ss={company_name}",
            f"https://www.justdial.com/Search/{company_name}",
            f"https://www.zaubacorp.com/company-search/{company_name}"
        ]
        
        contact_info = {'email': set(), 'phone': set()}
        
        for url in directories:
            try:
                headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/91.0.4472.124'}
                async with session.get(url, headers=headers) as response:
                    if response.status == 200:
                        html = await response.text()
                        soup = BeautifulSoup(html, 'html.parser')
                        # Extract contact information
                        info = await self.extract_website_info(session, url)
                        contact_info['email'].update(info.get('email', set()))
                        contact_info['phone'].update(info.get('phone', set()))
            except Exception as e:
                self.log_message(f"Directory search error for {url}: {str(e)}", "ERROR")
                continue
        
        return contact_info

    async def search_linkedin(self, session, company_name):
        """Search LinkedIn for company information"""
        try:
            search_url = f"https://www.google.com/search?q=site:linkedin.com {company_name} company"
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/91.0.4472.124'}
            
            async with session.get(search_url, headers=headers) as response:
                if response.status == 200:
                    html = await response.text()
                    return await self.extract_website_info(session, search_url)
        except Exception as e:
            self.log_message(f"LinkedIn search error: {str(e)}", "ERROR")
            return None

    def export_results(self):
        """Export scraped results to file"""
        if not self.results:
            messagebox.showwarning("Warning", "No results to export!")
            return
        
        try:
            # Prepare data for export
            export_data = []
            for result in self.results:
                company_name = result['company_name']
                emails = list(result['email'])
                phones = list(result['phone'])
                website = result.get('website', '')
                dipp_number = result.get('dipp_number', '')
                
                # Create at least one row even if no contacts found
                if not emails and not phones:
                    export_data.append({
                        'Company Name': company_name,
                        'Email': '',
                        'Phone': '',
                        'Website': website,
                        'DIPP Number': dipp_number,
                        'Extraction Date': datetime.now().strftime('%Y-%m-%d')
                    })
                else:
                    # Create rows for all email-phone combinations
                    for email in (emails if emails else ['']):
                        for phone in (phones if phones else ['']):
                            export_data.append({
                                'Company Name': company_name,
                                'Email': email,
                                'Phone': phone,
                                'Website': website,
                                'DIPP Number': dipp_number,
                                'Extraction Date': datetime.now().strftime('%Y-%m-%d')
                            })
            
            df = pd.DataFrame(export_data)
            
            # Get export path from user
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"company_info_{timestamp}.xlsx"
            export_path = filedialog.asksaveasfilename(
                defaultextension='.xlsx',
                filetypes=[("Excel files", "*.xlsx")],
                initialfile=filename
            )
            
            if export_path:
                # Export to Excel with formatting
                writer = pd.ExcelWriter(export_path, engine='xlsxwriter')
                df.to_excel(writer, index=False, sheet_name='Company Information')
                
                # Get workbook and worksheet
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
                
                # Format headers
                for col_num, value in enumerate(df.columns.values):
                    worksheet.write(0, col_num, value, header_format)
                    worksheet.set_column(col_num, col_num, 15)  # Set column width
                
                # Add autofilter
                worksheet.autofilter(0, 0, len(df), len(df.columns) - 1)
                
                writer.close()
                
                self.log_message(f"Results exported to: {export_path}")
                messagebox.showinfo("Success", "Results exported successfully!")
                
                # Open export directory
                export_dir = os.path.dirname(export_path)
                if sys.platform == 'darwin':  # macOS
                    subprocess.run(['open', export_dir])
                elif sys.platform == 'win32':  # Windows
                    os.startfile(export_dir)
                else:  # Linux
                    subprocess.run(['xdg-open', export_dir])
                
        except Exception as e:
            error_msg = f"Error exporting results: {str(e)}"
            self.log_message(error_msg, "ERROR")
            messagebox.showerror("Error", error_msg)

    def get_dipp_number(self, company_name):
        """Extract DIPP number for a company"""
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    pattern = rf'(DIPP\d+).*?{re.escape(company_name)}'
                    match = re.search(pattern, text)
                    if match:
                        return match.group(1)
        except Exception as e:
            self.log_message(f"Error extracting DIPP number: {str(e)}", "ERROR")
        return ''

    def cleanup(self):
        """Cleanup resources before closing"""
        try:
            if self.is_paused:
                self.save_progress()
            
            # Clean up browser instances
            if hasattr(self, 'drivers'):
                for driver in self.drivers.values():
                    try:
                        driver.quit()
                    except:
                        pass
            
            # Close main window
            self.root.destroy()
            
        except Exception as e:
            logging.error(f"Cleanup error: {str(e)}")

    def save_progress(self):
        """Save current progress to file"""
        try:
            progress_data = {
                'processed_companies': list(self.processed_companies),
                'results': self.results,
                'current_index': self.current_company_index
            }
            
            with open('cache/progress.pkl', 'wb') as f:
                pickle.dump(progress_data, f)
                
            self.log_message("Progress saved successfully")
            
        except Exception as e:
            self.log_message(f"Error saving progress: {str(e)}", "ERROR")

    def log_message(self, message, level="INFO"):
        """Add message to GUI log and file log"""
        try:
            # Get timestamp
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            log_message = f"[{timestamp}] [{level}] {message}\n"
            
            # Update GUI log if text widget exists
            if hasattr(self, 'log_text') and self.log_text:
                self.log_text.insert(tk.END, log_message)
                self.log_text.see(tk.END)
                self.root.update()
            
            # Write to file log
            log_level = getattr(logging, level.upper(), logging.INFO)
            logging.log(log_level, message)
            
            # If it's an error, write to separate error log
            if level.upper() == "ERROR":
                error_log_path = os.path.join(self.log_dir, "error.log")
                with open(error_log_path, "a", encoding="utf-8") as f:
                    f.write(log_message)
                    
        except Exception as e:
            # Fallback to print if logging fails
            print(f"Logging error: {str(e)}")
            print(f"Original message: {message}")

    def setup_gui(self):
        """Initialize the GUI with error handling"""
        try:
            self.root = tk.Tk()
            self.root.title("Company Information Scraper")
            self.root.geometry("800x600")
            
            # Main container
            main_container = ttk.Frame(self.root, padding="10")
            main_container.pack(fill=tk.BOTH, expand=True)
            
            # File Selection Frame
            file_frame = ttk.LabelFrame(main_container, text="File Selection", padding="5")
            file_frame.pack(fill=tk.X, pady=5)
            
            self.file_label = ttk.Label(file_frame, text="No file selected", wraplength=700)
            self.file_label.pack(side=tk.LEFT, padx=5)
            
            ttk.Button(file_frame, text="Select PDF", command=self.select_pdf).pack(side=tk.RIGHT, padx=5)
            
            # Progress Frame
            progress_frame = ttk.LabelFrame(main_container, text="Progress", padding="5")
            progress_frame.pack(fill=tk.X, pady=5)
            
            self.progress_counter = ttk.Label(progress_frame, text="Progress: 0/0 companies")
            self.progress_counter.pack(pady=2)
            
            self.progress_bar = ttk.Progressbar(
                progress_frame,
                orient='horizontal',
                length=300,
                mode='determinate'
            )
            self.progress_bar.pack(fill=tk.X, pady=2)
            
            self.current_company_label = ttk.Label(progress_frame, text="Current Company: None")
            self.current_company_label.pack(pady=2)
            
            # Time Estimation Label
            self.time_label = ttk.Label(progress_frame, text="Estimated time remaining: --:--")
            self.time_label.pack(pady=2)
            
            # Control Buttons
            control_frame = ttk.Frame(main_container)
            control_frame.pack(fill=tk.X, pady=5)
            
            self.start_button = ttk.Button(
                control_frame,
                text="Start Scraping",
                command=self.start_scraping_thread,
                state=tk.DISABLED
            )
            self.start_button.pack(side=tk.LEFT, padx=5)
            
            self.pause_button = ttk.Button(
                control_frame,
                text="Pause",
                command=self.toggle_pause,
                state=tk.DISABLED
            )
            self.pause_button.pack(side=tk.LEFT, padx=5)
            
            self.export_button = ttk.Button(
                control_frame,
                text="Export Results",
                command=self.export_results
            )
            self.export_button.pack(side=tk.LEFT, padx=5)
            
            # Stats Frame
            stats_frame = ttk.LabelFrame(main_container, text="Statistics", padding="5")
            stats_frame.pack(fill=tk.X, pady=5)
            
            self.stats_label = ttk.Label(
                stats_frame,
                text="Companies Processed: 0\nEmails Found: 0\nPhones Found: 0",
                justify=tk.LEFT
            )
            self.stats_label.pack(pady=2)
            
            # Log Frame
            log_frame = ttk.LabelFrame(main_container, text="Log", padding="5")
            log_frame.pack(fill=tk.BOTH, expand=True, pady=5)
            
            # Create scrolled text widget for logs
            self.log_text = tk.Text(log_frame, height=10, wrap=tk.WORD)
            scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
            self.log_text.configure(yscrollcommand=scrollbar.set)
            
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            
            # Initialize empty log
            self.log_text.tag_configure("error", foreground="red")
            self.log_text.tag_configure("warning", foreground="orange")
            self.log_text.tag_configure("success", foreground="green")
            
            logging.info("GUI setup completed")
            
        except Exception as e:
            logging.error(f"GUI setup error: {str(e)}")
            raise

    

    def load_progress(self):
        """Load previously saved progress"""
        try:
            if os.path.exists('cache/progress.pkl'):
                with open('cache/progress.pkl', 'rb') as f:
                    progress_data = pickle.load(f)
                    
                self.processed_companies = set(progress_data['processed_companies'])
                self.results = progress_data['results']
                self.current_company_index = progress_data['current_index']
                
                self.log_message("Previous progress loaded")
                self.update_stats()
            
        except Exception as e:
            self.log_message(f"Error loading progress: {str(e)}", "ERROR")

    def run(self):
        """Start the application"""
        try:
            self.root.protocol("WM_DELETE_WINDOW", self.cleanup)
            self.log_message("Application started")
            self.root.mainloop()
        except Exception as e:
            logging.error(f"Runtime error: {str(e)}")
            messagebox.showerror("Error", "Application encountered an error and needs to close.")
            self.cleanup()

if __name__ == "__main__":
    try:
        scraper = CompanyInfoScraper()
        scraper.run()
    except Exception as e:
        print(f"Failed to start application: {str(e)}")
        messagebox.showerror("Startup Error", str(e))