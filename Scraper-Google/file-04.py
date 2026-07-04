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
import os
import sys
import subprocess

class CompanyInfoScraper:
    def __init__(self):
        self.processed_companies = set()
        self.results = []
        self.is_paused = False
        self.driver = None
        self.current_company_index = 0
        self.total_companies = 0
        self.start_time = None
        self.setup_gui()
        self.setup_logging()
        
    def setup_logging(self):
        """Setup logging directory and files"""
        self.log_dir = "scraper_logs"
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir)
        
        self.error_log_path = os.path.join(self.log_dir, "error.log")
        self.extraction_log_path = os.path.join(self.log_dir, "extracted_companies.log")
        
    def setup_gui(self):
        """Initialize the GUI"""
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
        
        # Progress Counter
        self.progress_counter = ttk.Label(progress_frame, text="Progress: 0/0 companies")
        self.progress_counter.pack(pady=2)
        
        # Progress Bar
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            orient='horizontal',
            length=300,
            mode='determinate'
        )
        self.progress_bar.pack(fill=tk.X, pady=2)
        
        # Current Company
        self.current_company_label = ttk.Label(progress_frame, text="Current Company: None")
        self.current_company_label.pack(pady=2)
        
        # Control Frame
        control_frame = ttk.Frame(main_container)
        control_frame.pack(fill=tk.X, pady=5)
        
        self.start_button = ttk.Button(control_frame, text="Start Scraping", command=self.start_scraping_thread)
        self.start_button.pack(side=tk.LEFT, padx=5)
        
        self.pause_button = ttk.Button(control_frame, text="Pause", command=self.toggle_pause, state=tk.DISABLED)
        self.pause_button.pack(side=tk.LEFT, padx=5)
        
        self.export_button = ttk.Button(control_frame, text="Export Results", command=self.export_results)
        self.export_button.pack(side=tk.LEFT, padx=5)
        
        # Preview button will be added when PDF is selected
        self.preview_button = None
        
        # Statistics Frame
        stats_frame = ttk.LabelFrame(main_container, text="Statistics", padding="5")
        stats_frame.pack(fill=tk.X, pady=5)
        
        self.stats_label = ttk.Label(
            stats_frame,
            text="Companies Processed: 0\nCompanies Remaining: 0\nEmails Found: 0\nPhone Numbers Found: 0",
            justify=tk.LEFT
        )
        self.stats_label.pack(pady=2)
        
        # Rate Frame
        rate_frame = ttk.Frame(main_container)
        rate_frame.pack(fill=tk.X, pady=5)
        
        self.rate_label = ttk.Label(rate_frame, text="Processing Rate: 0 companies/minute")
        self.rate_label.pack(side=tk.LEFT, padx=5)
        
        self.time_label = ttk.Label(rate_frame, text="Estimated Time Remaining: --:--")
        self.time_label.pack(side=tk.RIGHT, padx=5)
        
        # Log Frame
        log_frame = ttk.LabelFrame(main_container, text="Log", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Create scrolled text widget for logs
        self.log_text = tk.Text(log_frame, height=8, wrap=tk.WORD)
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
    def log_message(self, message, level="INFO"):
        """Log a message to both GUI and file"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_message = f"[{timestamp}] [{level}] {message}\n"
        
        # Log to GUI
        self.log_text.insert(tk.END, log_message)
        self.log_text.see(tk.END)
        
        # Log to file
        log_file = os.path.join(self.log_dir, f"{level.lower()}.log")
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(log_message)
    
    def extract_companies_from_pdf(self):
        """Extract company names from PDF"""
        companies = set()
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    self.log_message(f"Processing page {page_num}")
                    
                    # Try to extract tables first
                    tables = page.extract_tables()
                    if tables:
                        for table in tables:
                            for row in table:
                                if row and len(row) >= 3:
                                    company_name = row[2]  # Entity Name column
                                    if company_name and isinstance(company_name, str):
                                        if company_name.upper() != "ENTITY NAME":
                                            companies.add(company_name.strip())
                    else:
                        # Fallback to text extraction
                        text = page.extract_text()
                        lines = text.split('\n')
                        for line in lines:
                            if ("DIPP" in line or re.match(r'^\d+\s+DIPP\d+', line)) and "ENTITY NAME" not in line.upper():
                                patterns = [
                                    r'DIPP\d+\s+(.+?)\s*$',
                                    r'^\d+\s+DIPP\d+\s+(.+?)\s*$'
                                ]
                                
                                for pattern in patterns:
                                    match = re.search(pattern, line)
                                    if match:
                                        company_name = match.group(1).strip()
                                        if company_name:
                                            companies.add(company_name)
                                        break
        
            companies_list = sorted(list(companies))
            self.log_message(f"Found {len(companies_list)} companies")
            
            # Log extracted companies
            with open(self.extraction_log_path, "w", encoding="utf-8") as f:
                f.write("Extracted Companies:\n")
                for i, company in enumerate(companies_list, 1):
                    f.write(f"{i}. {company}\n")
            
            return companies_list
            
        except Exception as e:
            error_msg = f"Error extracting companies from PDF: {str(e)}"
            self.log_message(error_msg, "ERROR")
            messagebox.showerror("Error", error_msg)
            return []
    
    def get_company_info(self, company_name):
        """Extract contact information for a company"""
        if company_name in self.processed_companies:
            return None
            
        try:
            self.update_progress(company_name)
            
            # Google search URL
            search_url = f"https://www.google.com/search?q={company_name}+contact+information+email+phone"
            
            # Configure Selenium WebDriver
            if not self.driver:
                options = webdriver.ChromeOptions()
                options.add_argument('--headless')
                options.add_argument('--disable-gpu')
                options.add_argument('--no-sandbox')
                options.add_argument('--disable-dev-shm-usage')
                self.driver = webdriver.Chrome(options=options)
            
            wait = WebDriverWait(self.driver, 10)
            self.driver.get(search_url)
            
            contact_info = {
                'company_name': company_name,
                'email': set(),
                'phone': set()
            }
            
            # Find all search results with retry mechanism
            max_retries = 3
            for retry in range(max_retries):
                try:
                    results = wait.until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.g"))
                    )
                    
                    # Store URLs first
                    urls = []
                    for result in results[:5]:
                        try:
                            link = wait.until(
                                EC.presence_of_element_located((By.CSS_SELECTOR, "a"))
                            ).get_attribute("href")
                            if link:
                                urls.append(link)
                        except Exception as e:
                            self.log_message(f"Error getting URL: {str(e)}", "ERROR")
                            continue
                    
                    # Process URLs
                    for url in urls:
                        if self.is_paused:
                            return None
                            
                        try:
                            self.driver.get(url)
                            time.sleep(2)
                            
                            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
                            page_content = self.driver.page_source
                            
                            # Extract emails
                            emails = re.findall(
                                r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
                                page_content
                            )
                            emails = [e for e in emails if not any(
                                fp in e.lower() for fp in ['example.com', 'domain.com']
                            )]
                            contact_info['email'].update(emails)
                            
                            # Extract phone numbers
                            phone_patterns = [
                                r'(?:\+?1[-.]?)?\(?([0-9]{3})\)?[-.]?([0-9]{3})[-.]?([0-9]{4})',
                                r'([0-9]{3})[-.]([0-9]{3})[-.]([0-9]{4})'
                            ]
                            
                            for pattern in phone_patterns:
                                phones = re.findall(pattern, page_content)
                                formatted_phones = [f"({p[0]}) {p[1]}-{p[2]}" for p in phones]
                                contact_info['phone'].update(formatted_phones)
                            
                        except Exception as e:
                            self.log_message(f"Error processing URL {url}: {str(e)}", "ERROR")
                            continue
                    
                    break  # Success
                    
                except Exception as e:
                    self.log_message(f"Attempt {retry + 1} failed: {str(e)}", "ERROR")
                    if retry == max_retries - 1:
                        raise
                    time.sleep(2)
            
            contact_info['email'] = list(contact_info['email'])
            contact_info['phone'] = list(contact_info['phone'])
            
            self.processed_companies.add(company_name)
            return contact_info
            
        except Exception as e:
            self.log_message(f"Error processing company {company_name}: {str(e)}", "ERROR")
            return None
    
    def update_progress(self, company_name):
        """Update progress indicators"""
        self.current_company_index += 1
        progress = (self.current_company_index / self.total_companies) * 100
        
        self.progress_bar['value'] = progress
        self.progress_counter.config(
            text=f"Progress: {self.current_company_index}/{self.total_companies} companies"
        )
        self.current_company_label.config(text=f"Current Company: {company_name}")
        
        if self.start_time:
            elapsed_time = time.time() - self.start_time
            if elapsed_time > 0:
                rate = self.current_company_index / (elapsed_time / 60)
                self.rate_label.config(text=f"Processing Rate: {rate:.1f} companies/minute")
                
                remaining = self.total_companies - self.current_company_index
                if rate > 0:
                    time_remaining = remaining / rate
                    hours = int(time_remaining // 60)
                    minutes = int(time_remaining % 60)
                    self.time_label.config(text=f"Estimated Time Remaining: {hours:02d}:{minutes:02d}")
        
        self.root.update()
    
    def update_stats(self):
        """Update statistics display"""
        total_emails = sum(len(result['email']) for result in self.results)
        total_phones = sum(len(result['phone']) for result in self.results)
        
        stats_text = f"Companies Processed: {len(self.processed_companies)}\n"
        stats_text += f"Companies Remaining: {self.total_companies - len(self.processed_companies)}\n"
        stats_text += f"Emails Found: {total_emails}\n"
        stats_text += f"Phone Numbers Found: {total_phones}"
        
        self.stats_label.config(text=stats_text)
    
    def toggle_pause(self):
        """Handle pause/resume functionality"""
        self.is_paused = not self.is_paused
        button_text = "Resume" if self.is_paused else "Pause"
        self.pause_button.config(text=button_text)
        
        if self.is_paused:
            self.save_progress()
            self.log_message("Scraping paused")
        else:
            self.log_message("Resuming scraping")
    
    def save_progress(self):
        """Save current progress to file"""
        progress_data = {
            'processed_companies': self.processed_companies,
            'results': self.results,
            'current_company_index': self.current_company_index
        }
        
        progress_file = os.path.join(self.log_dir, "scraper_progress.pkl")
        with open(progress_file, "wb") as f:
            pickle.dump(progress_data, f)
        
        self.log_message("Progress saved")
    
    def load_progress(self):
        """Load previous progress"""
        progress_file = os.path.join(self.log_dir, "scraper_progress.pkl")
        try:
            with open(progress_file, "rb") as f:
                progress_data = pickle.load(f)
                self.processed_companies = progress_data['processed_companies']
                self.results = progress_data['results']
                self.current_company_index = progress_data.get('current_company_index', 0)
            self.update_stats()
            self.log_message("Previous progress loaded")
        except FileNotFoundError:
            self.log_message("No previous progress found")
    
    def export_results(self):
        """Export results to Excel file"""
        if not self.results:
            messagebox.showwarning("Warning", "No results to export!")
            return
        
        try:
            # Create a DataFrame with exploded email and phone columns
            rows = []
            for result in self.results:
                company_name = result['company_name']
                emails = result['email']
                phones = result['phone']
                
                # Create a row for each email and phone combination
                if not emails and not phones:
                    rows.append({
                        'Company Name': company_name,
                        'Email': '',
                        'Phone': '',
                        'DIPP Number': self.get_dipp_number(company_name)
                    })
                else:
                    for email in (emails if emails else ['']):
                        for phone in (phones if phones else ['']):
                            rows.append({
                                'Company Name': company_name,
                                'Email': email,
                                'Phone': phone,
                                'DIPP Number': self.get_dipp_number(company_name)
                            })
            
            df = pd.DataFrame(rows)
            
            # Get export path
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_filename = f"company_info_{timestamp}.xlsx"
            export_path = filedialog.asksaveasfilename(
                defaultextension='.xlsx',
                filetypes=[("Excel files", "*.xlsx")],
                initialfile=default_filename
            )
            
            if export_path:
                try:
                    # Try using xlsxwriter if available
                    import xlsxwriter
                    
                    # Export to Excel with formatting
                    writer = pd.ExcelWriter(export_path, engine='xlsxwriter')
                    df.to_excel(writer, index=False, sheet_name='Company Information')
                    
                    # Get workbook and worksheet objects
                    workbook = writer.book
                    worksheet = writer.sheets['Company Information']
                    
                    # Add formats
                    header_format = workbook.add_format({
                        'bold': True,
                        'bg_color': '#4F81BD',
                        'font_color': 'white'
                    })
                    
                    # Format the header
                    for col_num, value in enumerate(df.columns.values):
                        worksheet.write(0, col_num, value, header_format)
                    
                    # Adjust column widths
                    for idx, col in enumerate(df.columns):
                        series = df[col]
                        max_len = max(
                            series.astype(str).apply(len).max(),
                            len(str(series.name))
                        ) + 2
                        worksheet.set_column(idx, idx, max_len)
                    
                    writer.close()
                    
                except ImportError:
                    # Fallback to basic Excel export if xlsxwriter is not available
                    df.to_excel(export_path, index=False, sheet_name='Company Information')
                
                messagebox.showinfo("Success", "Results exported successfully!")
                self.log_message(f"Results exported to {export_path}")
                
                # Open the directory containing the exported file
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
        """Extract DIPP number from company name if available"""
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    lines = text.split('\n')
                    for line in lines:
                        if company_name in line:
                            dipp_match = re.search(r'DIPP\d+', line)
                            if dipp_match:
                                return dipp_match.group()
        except:
            pass
        return ''
    
    def preview_extracted_companies(self):
        """Show preview of extracted companies"""
        preview_window = tk.Toplevel(self.root)
        preview_window.title("Extracted Companies Preview")
        preview_window.geometry("600x400")
        
        # Create scrolled text widget
        preview_frame = ttk.Frame(preview_window, padding="10")
        preview_frame.pack(fill=tk.BOTH, expand=True)
        
        text_widget = tk.Text(preview_frame, wrap=tk.WORD)
        scrollbar = ttk.Scrollbar(preview_frame, command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Insert companies
        companies = self.companies if hasattr(self, 'companies') else self.extract_companies_from_pdf()
        text_widget.insert(tk.END, f"Found {len(companies)} companies:\n\n")
        for i, company in enumerate(companies, 1):
            text_widget.insert(tk.END, f"{i}. {company}\n")
        
        text_widget.configure(state='disabled')
    
    def start_scraping_thread(self):
        """Start scraping in a separate thread"""
        if not hasattr(self, 'pdf_path'):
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
    
    def start_scraping(self):
        """Main scraping function"""
        self.load_progress()
        self.companies = self.extract_companies_from_pdf()
        self.total_companies = len(self.companies)
        
        if not self.companies:
            messagebox.showerror("Error", "No company names found in the PDF!")
            self.start_button.config(state=tk.NORMAL)
            self.pause_button.config(state=tk.DISABLED)
            return
        
        self.progress_bar['value'] = 0
        
        for company in self.companies:
            if self.is_paused:
                return
            
            if company not in self.processed_companies:
                self.log_message(f"Processing: {company}")
                info = self.get_company_info(company)
                
                if info:
                    self.results.append(info)
                    self.update_stats()
                    self.root.update()
        
        if self.driver:
            self.driver.quit()
        
        self.log_message("Scraping completed!")
        self.pause_button.config(state=tk.DISABLED)
        self.start_button.config(state=tk.NORMAL)
    
    def select_pdf(self):
        """Handle PDF file selection"""
        self.pdf_path = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if self.pdf_path:
            self.file_label.config(text=f"Selected: {self.pdf_path}")
            
            # Add preview button if not already added
            if not self.preview_button:
                self.preview_button = ttk.Button(
                    self.root,
                    text="Preview Extracted Companies",
                    command=self.preview_extracted_companies
                )
                self.preview_button.pack(pady=5)
            
            # Extract and show company count
            companies = self.extract_companies_from_pdf()
            if companies:
                self.total_companies = len(companies)
                self.progress_counter.config(
                    text=f"Found {self.total_companies} companies in PDF"
                )
                
                # Show sample of found companies
                sample_size = min(5, len(companies))
                sample_text = "\n".join([f"- {companies[i]}" for i in range(sample_size)])
                self.log_message(f"Sample of found companies:\n{sample_text}\n...")
            else:
                self.progress_counter.config(text="No companies found in PDF")
    
    def cleanup(self):
        """Cleanup resources before closing"""
        if self.driver:
            self.driver.quit()
        self.root.destroy()
    
    def run(self):
        """Start the application"""
        self.root.protocol("WM_DELETE_WINDOW", self.cleanup)
        self.root.mainloop()

if __name__ == "__main__":
    scraper = CompanyInfoScraper()
    scraper.run()