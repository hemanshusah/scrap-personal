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

class CompanyInfoScraper:
    def __init__(self):
        self.processed_companies = set()
        self.results = []
        self.is_paused = False
        self.driver = None
        self.current_company_index = 0
        self.total_companies = 0
        self.setup_gui()
        
    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("Company Information Scraper")
        self.root.geometry("600x500")
        
        # Create frames for organization
        top_frame = tk.Frame(self.root)
        top_frame.pack(pady=10)
        
        middle_frame = tk.Frame(self.root)
        middle_frame.pack(pady=10)
        
        # File selection and status
        self.file_label = tk.Label(top_frame, text="No file selected", wraplength=500)
        self.file_label.pack()
        
        tk.Button(top_frame, text="Select PDF", command=self.select_pdf).pack(pady=5)
        
        # Progress Bar Frame
        progress_frame = tk.Frame(self.root)
        progress_frame.pack(pady=10, padx=20, fill=tk.X)
        
        # Progress Counter
        self.progress_counter = tk.Label(progress_frame, text="Progress: 0/0 companies")
        self.progress_counter.pack()
        
        # Progress Bar
        self.progress_bar = ttk.Progressbar(
            progress_frame, 
            orient='horizontal', 
            length=300, 
            mode='determinate'
        )
        self.progress_bar.pack(fill=tk.X, pady=5)
        
        # Control buttons
        self.start_button = tk.Button(middle_frame, text="Start Scraping", command=self.start_scraping_thread)
        self.start_button.pack(side=tk.LEFT, padx=5)
        
        self.pause_button = tk.Button(middle_frame, text="Pause", command=self.toggle_pause, state=tk.DISABLED)
        self.pause_button.pack(side=tk.LEFT, padx=5)
        
        self.export_button = tk.Button(middle_frame, text="Export Results", command=self.export_results)
        self.export_button.pack(side=tk.LEFT, padx=5)
        
        # Current Company Frame
        current_company_frame = tk.Frame(self.root)
        current_company_frame.pack(pady=5, fill=tk.X, padx=20)
        
        self.current_company_label = tk.Label(current_company_frame, text="Current Company: None", wraplength=500)
        self.current_company_label.pack()
        
        # Progress information
        self.progress_frame = tk.Frame(self.root)
        self.progress_frame.pack(pady=5, fill=tk.X, padx=20)
        
        self.progress_label = tk.Label(self.progress_frame, text="Ready to start...", wraplength=500)
        self.progress_label.pack()
        
        # Statistics
        self.stats_frame = tk.Frame(self.root)
        self.stats_frame.pack(pady=10, fill=tk.X, padx=20)
        
        self.stats_label = tk.Label(self.stats_frame, 
                                  text="Companies Processed: 0\nCompanies Remaining: 0\nEmails Found: 0\nPhone Numbers Found: 0",
                                  justify=tk.LEFT)
        self.stats_label.pack()

        # Rate Information
        self.rate_frame = tk.Frame(self.root)
        self.rate_frame.pack(pady=5, fill=tk.X, padx=20)
        
        self.rate_label = tk.Label(self.rate_frame, text="Processing Rate: 0 companies/minute")
        self.rate_label.pack()

        # Time Estimates
        self.time_frame = tk.Frame(self.root)
        self.time_frame.pack(pady=5, fill=tk.X, padx=20)
        
        self.time_label = tk.Label(self.time_frame, text="Estimated Time Remaining: --:--")
        self.time_label.pack()

    def update_progress(self, company_name):
        self.current_company_index += 1
        progress_percentage = (self.current_company_index / self.total_companies) * 100
        
        # Update progress bar
        self.progress_bar['value'] = progress_percentage
        
        # Update progress counter
        self.progress_counter.config(
            text=f"Progress: {self.current_company_index}/{self.total_companies} companies"
        )
        
        # Update current company
        self.current_company_label.config(
            text=f"Current Company: {company_name}"
        )
        
        # Calculate and update processing rate
        elapsed_time = time.time() - self.start_time
        if elapsed_time > 0:
            rate = self.current_company_index / (elapsed_time / 60)  # companies per minute
            self.rate_label.config(text=f"Processing Rate: {rate:.1f} companies/minute")
            
            # Calculate estimated time remaining
            remaining_companies = self.total_companies - self.current_company_index
            if rate > 0:
                time_remaining = remaining_companies / rate  # in minutes
                hours = int(time_remaining // 60)
                minutes = int(time_remaining % 60)
                self.time_label.config(text=f"Estimated Time Remaining: {hours:02d}:{minutes:02d}")
        
        # Force GUI update
        self.root.update()

    def extract_companies_from_pdf(self):
        companies = set()
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                for page in pdf.pages:
                    # Try to extract tables first
                    tables = page.extract_tables()
                    for table in tables:
                        for row in table:
                            # Look for the column that contains the company name
                            # Typically it's the third column based on your image
                            if row and len(row) >= 3:
                                company_name = row[2]  # Entity Name column
                                if company_name and isinstance(company_name, str):
                                    if company_name.upper() != "ENTITY NAME":  # Skip header
                                        companies.add(company_name.strip())
                    
                    # Fallback to text extraction if no tables found
                    if not tables:
                        text = page.extract_text()
                        lines = text.split('\n')
                        for i, line in enumerate(lines):
                            # Look for lines containing identifiers like "DIPP" or numbered entries
                            if ("DIPP" in line or re.match(r'^\d+\s+DIPP\d+', line)) and "ENTITY NAME" not in line.upper():
                                # Try to extract company name using various patterns
                                patterns = [
                                    r'DIPP\d+\s+(.+?)\s*$',  # Matches after DIPP number
                                    r'^\d+\s+DIPP\d+\s+(.+?)\s*$'  # Matches full line format
                                ]
                                
                                for pattern in patterns:
                                    match = re.search(pattern, line)
                                    if match:
                                        company_name = match.group(1).strip()
                                        if company_name:
                                            companies.add(company_name)
                                        break
            
            # Sort companies alphabetically for consistent processing
            companies_list = sorted(list(companies))
            
            # Update GUI with found companies
            self.total_companies = len(companies_list)
            self.progress_counter.config(text=f"Found {self.total_companies} companies in PDF")
            
            # Log extracted companies
            with open("extracted_companies.log", "w") as f:
                f.write("Extracted Companies:\n")
                for i, company in enumerate(companies_list, 1):
                    f.write(f"{i}. {company}\n")
            
            return companies_list
            
        except Exception as e:
            error_msg = f"Error extracting companies from PDF: {str(e)}"
            self.log_error(error_msg)
            messagebox.showerror("Error", error_msg)
            return []

def validate_company_name(self, name):
    """Validate and clean company name"""
    if not name:
        return None
        
    # Remove common unwanted patterns
    name = re.sub(r'^\d+\.\s*', '', name)  # Remove leading numbers
    name = re.sub(r'\s+', ' ', name)  # Normalize whitespace
    name = name.strip()
    
    # Skip if it's a header or empty
    if name.upper() in ["ENTITY NAME", "S.NO.", "DIPP NO.", ""]:
        return None
        
    return name

def preview_extracted_companies(self):
    """Show preview of extracted companies in a new window"""
    preview_window = tk.Toplevel(self.root)
    preview_window.title("Extracted Companies Preview")
    preview_window.geometry("600x400")
    
    # Create scrolled text widget
    text_widget = tk.Text(preview_window, wrap=tk.WORD, width=70, height=20)
    scrollbar = tk.Scrollbar(preview_window, command=text_widget.yview)
    text_widget.configure(yscrollcommand=scrollbar.set)
    
    # Pack widgets
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    
    # Insert companies
    companies = self.extract_companies_from_pdf()
    text_widget.insert(tk.END, f"Found {len(companies)} companies:\n\n")
    for i, company in enumerate(companies, 1):
        text_widget.insert(tk.END, f"{i}. {company}\n")
    
    text_widget.configure(state='disabled')  # Make read-only

def select_pdf(self):
    self.pdf_path = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
    if self.pdf_path:
        self.file_label.config(text=f"Selected: {self.pdf_path}")
        
        # Add preview button
        preview_button = tk.Button(self.root, text="Preview Extracted Companies", 
                                 command=self.preview_extracted_companies)
        preview_button.pack(pady=5)
        
        # Extract and show company count
        companies = self.extract_companies_from_pdf()
        if companies:
            self.total_companies = len(companies)
            self.progress_counter.config(
                text=f"Found {self.total_companies} companies in PDF"
            )
            
            # Show sample of found companies
            sample_size = min(5, len(companies))
            sample_text = "\n".join([
                f"- {companies[i]}" for i in range(sample_size)
            ])
            self.progress_label.config(
                text=f"Sample of found companies:\n{sample_text}\n..."
            )
        else:
            self.progress_counter.config(text="No companies found in PDF")

    def get_company_info(self, company_name):
        if company_name in self.processed_companies:
            return None
            
        try:
            # Update progress before processing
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

            self.driver.get(search_url)
            
            # Add explicit wait
            wait = WebDriverWait(self.driver, 10)
            
            contact_info = {
                'company_name': company_name,
                'email': set(),
                'phone': set()
            }
            
            # Find all search results with explicit wait and retry mechanism
            max_retries = 3
            for retry in range(max_retries):
                try:
                    # Wait for search results to load
                    results = wait.until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.g"))
                    )
                    
                    # Store all URLs first to avoid stale element issues
                    urls = []
                    for result in results[:5]:
                        try:
                            link = wait.until(
                                EC.presence_of_element_located((By.CSS_SELECTOR, "a"))
                            ).get_attribute("href")
                            if link:
                                urls.append(link)
                        except Exception as e:
                            self.log_error(f"Error getting URL from result: {str(e)}")
                            continue
                    
                    # Now process each URL separately
                    for url in urls:
                        if self.is_paused:
                            return None
                            
                        try:
                            self.driver.get(url)
                            time.sleep(2)  # Respect rate limits
                            
                            # Wait for page content to load
                            wait.until(
                                EC.presence_of_element_located((By.TAG_NAME, "body"))
                            )
                            
                            # Extract page content
                            page_content = self.driver.page_source
                            
                            # Find emails with improved pattern
                            emails = re.findall(
                                r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
                                page_content
                            )
                            # Filter out common false positives
                            emails = [e for e in emails if not any(
                                fp in e.lower() for fp in ['example.com', 'domain.com']
                            )]
                            contact_info['email'].update(emails)
                            
                            # Find phone numbers with improved pattern
                            phone_patterns = [
                                r'(?:\+?1[-.]?)?\(?([0-9]{3})\)?[-.]?([0-9]{3})[-.]?([0-9]{4})',
                                r'(?:\+?1[-.]?)?\(?([0-9]{3})\)?[-.]?([0-9]{3})[-.]?([0-9]{4})',
                                r'([0-9]{3})[-.]([0-9]{3})[-.]([0-9]{4})'
                            ]
                            
                            for pattern in phone_patterns:
                                phones = re.findall(pattern, page_content)
                                formatted_phones = [f"({p[0]}) {p[1]}-{p[2]}" for p in phones]
                                contact_info['phone'].update(formatted_phones)
                            
                        except Exception as e:
                            self.log_error(f"Error processing URL {url}: {str(e)}")
                            continue
                    
                    break  # If successful, break the retry loop
                    
                except Exception as e:
                    self.log_error(f"Attempt {retry + 1} failed: {str(e)}")
                    if retry == max_retries - 1:
                        raise  # Re-raise the exception if all retries failed
                    time.sleep(2)  # Wait before retrying
            
            # Convert sets to lists for JSON serialization
            contact_info['email'] = list(contact_info['email'])
            contact_info['phone'] = list(contact_info['phone'])
            
            self.processed_companies.add(company_name)
            return contact_info
            
        except Exception as e:
            self.log_error(f"Error processing company {company_name}: {str(e)}")
            return None

    def log_error(self, error_message):
        """Log errors to both file and GUI"""
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        error_log = f"[{timestamp}] {error_message}\n"
        
        # Log to file
        with open("scraper_error.log", "a") as f:
            f.write(error_log)
            
        # Update GUI with error (but keep only last 3 errors)
        current_text = self.progress_label.cget("text")
        errors = current_text.split("\n")
        errors = [e for e in errors if e.strip()]  # Remove empty lines
        errors = errors[:2] + [error_message]  # Keep last 3 errors
        self.progress_label.config(text="\n".join(errors))
        
        # Force GUI update
        self.root.update()

    def update_stats(self):
        total_emails = sum(len(result['email']) for result in self.results)
        total_phones = sum(len(result['phone']) for result in self.results)
        
        stats_text = f"Companies Processed: {len(self.processed_companies)}\n"
        stats_text += f"Companies Remaining: {self.total_companies - len(self.processed_companies)}\n"
        stats_text += f"Emails Found: {total_emails}\n"
        stats_text += f"Phone Numbers Found: {total_phones}"
        
        self.stats_label.config(text=stats_text)
        
    def toggle_pause(self):
        self.is_paused = not self.is_paused
        button_text = "Resume" if self.is_paused else "Pause"
        self.pause_button.config(text=button_text)
        
        if self.is_paused:
            self.save_progress()
            self.progress_label.config(text="Scraping paused. You can export current results.")
        else:
            self.progress_label.config(text="Resuming scraping...")
            
    def save_progress(self):
        # Save progress to file
        progress_data = {
            'processed_companies': self.processed_companies,
            'results': self.results,
            'current_company_index': self.current_company_index
        }
        with open('scraper_progress.pkl', 'wb') as f:
            pickle.dump(progress_data, f)
            
    def load_progress(self):
        try:
            with open('scraper_progress.pkl', 'rb') as f:
                progress_data = pickle.load(f)
                self.processed_companies = progress_data['processed_companies']
                self.results = progress_data['results']
                self.current_company_index = progress_data.get('current_company_index', 0)
            self.update_stats()
        except FileNotFoundError:
            pass
            
    def export_results(self):
        if not self.results:
            messagebox.showwarning("Warning", "No results to export!")
            return
            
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
                    'Phone': ''
                })
            else:
                for email in (emails if emails else ['']):
                    for phone in (phones if phones else ['']):
                        rows.append({
                            'Company Name': company_name,
                            'Email': email,
                            'Phone': phone
                        })
        
        df = pd.DataFrame(rows)
        
        export_path = filedialog.asksaveasfilename(
            defaultextension='.xlsx',
            filetypes=[("Excel files", "*.xlsx")]
        )
        
        if export_path:
            df.to_excel(export_path, index=False)
            messagebox.showinfo("Success", "Results exported successfully!")
            
    def start_scraping_thread(self):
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
        self.load_progress()
        self.companies = self.extract_companies_from_pdf()
        self.total_companies = len(self.companies)
        
        if not self.companies:
            messagebox.showerror("Error", "No company names found in the PDF!")
            self.start_button.config(state=tk.NORMAL)
            self.pause_button.config(state=tk.DISABLED)
            return
            
        # Initialize progress bar
        self.progress_bar['value'] = 0
        
        for company in self.companies:
            if self.is_paused:
                return
                
            if company not in self.processed_companies:
                self.progress_label.config(text=f"Processing: {company}")
                info = self.get_company_info(company)
                
                if info:
                    self.results.append(info)
                    self.update_stats()
                    self.root.update()
        
        if self.driver:
            self.driver.quit()
            
        self.progress_label.config(text="Scraping completed!")
        self.pause_button.config(state=tk.DISABLED)
        self.start_button.config(state=tk.NORMAL)
        
    def select_pdf(self):
        self.pdf_path = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if self.pdf_path:
            self.file_label.config(text=f"Selected: {self.pdf_path}")
            # Preview company count
            preview_companies = self.extract_companies_from_pdf()
            if preview_companies:
                self.total_companies = len(preview_companies)
                self.progress_counter.config(text=f"Found {self.total_companies} companies in PDF")
            else:
                self.progress_counter.config(text="No companies found in PDF")

    def reset_progress(self):
        """Reset all progress tracking variables"""
        self.current_company_index = 0
        self.progress_bar['value'] = 0
        self.progress_counter.config(text=f"Progress: 0/{self.total_companies} companies")
        self.current_company_label.config(text="Current Company: None")
        self.rate_label.config(text="Processing Rate: 0 companies/minute")
        self.time_label.config(text="Estimated Time Remaining: --:--")
        self.stats_label.config(text="Companies Processed: 0\nCompanies Remaining: 0\nEmails Found: 0\nPhone Numbers Found: 0")
        self.progress_label.config(text="Ready to start...")

    def cleanup(self):
        """Cleanup resources before closing"""
        if self.driver:
            self.driver.quit()
        self.root.destroy()

    def run(self):
        """Start the application"""
        # Set up cleanup on window close
        self.root.protocol("WM_DELETE_WINDOW", self.cleanup)
        # Start the main loop
        self.root.mainloop()

if __name__ == "__main__":
    scraper = CompanyInfoScraper()
    scraper.run()