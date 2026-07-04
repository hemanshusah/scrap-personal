import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time
import threading
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import logging
import os
import random

class WebResearchTool:
    def __init__(self, input_file, max_workers=5):
        """
        Initialize the research tool with advanced features
        
        :param input_file: Path to Excel file with company names
        :param max_workers: Number of concurrent threads
        """
        # Configure logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s: %(message)s',
            filename='web_research.log',
            filemode='w'
        )
        self.logger = logging.getLogger(__name__)

        # Load companies
        try:
            self.companies = pd.read_excel(input_file)
            if 'Company Name' not in self.companies.columns:
                raise ValueError("Excel file must have a 'Company Name' column")
        except Exception as e:
            self.logger.error(f"Error loading input file: {e}")
            raise

        self.results = []
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept-Language': 'en-US,en;q=0.9'
        }
        self.max_workers = max_workers
        self.is_paused = False
        self.pause_event = threading.Event()
        self.stop_event = threading.Event()
        self.progress = 0  # Initialize progress

    def search_company(self, company_name):
        """
        Enhanced search method with multiple search strategies
        
        :param company_name: Name of the company to search
        :return: Dictionary with contact information
        """
        # Expanded search strategies
        search_queries = [
            f"{company_name} contact information site:linkedin.com",
            f"{company_name} contact page",
            f"{company_name} contact details official website"
        ]
        
        company_info = {
            'name': company_name,
            'contacts': []
        }
        
        for query in search_queries:
            try:
                url = f"https://www.bing.com/search?q={query}"
                
                # Send request
                response = requests.get(url, headers=self.headers, timeout=15)
                soup = BeautifulSoup(response.text, 'html.parser')
                
                search_results = soup.find_all('h2')
                
                for result in search_results[:3]:  # Limit to top 3 results
                    try:
                        link = result.find('a')
                        if not link or not link.get('href'):
                            continue
                        
                        url = link['href']
                        if not url.startswith(('http://', 'https://')):
                            continue
                        
                        page_response = requests.get(url, headers=self.headers, timeout=15)
                        page_soup = BeautifulSoup(page_response.text, 'html.parser')
                        
                        page_text = page_soup.get_text(separator=' ', strip=True)
                        
                        contacts = self.extract_contact_info(page_text)
                        
                        if contacts['emails'] or contacts['phones']:
                            company_info['contacts'].append({
                                'url': url,
                                'emails': contacts['emails'],
                                'phones': contacts['phones']
                            })
                        
                        time.sleep(random.randint(2, 5))  # Randomized sleep time
                    
                    except Exception as page_error:
                        self.logger.warning(f"Error processing page for {company_name}: {page_error}")
                
                if company_info['contacts']:
                    break
            
            except Exception as search_error:
                self.logger.warning(f"Search error for {company_name}: {search_error}")
        
        return company_info
    
    def extract_contact_info(self, text):
        """
        Enhanced contact information extraction
        """
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        phone_patterns = [
            r'(\+\d{1,2}\s?)?(\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}',  # US/International
            r'\b\d{10}\b',  # 10-digit
            r'\+?91[-\s]?\d{10}',  # Indian
            r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'  # Alternative US format
        ]
        
        emails = set(re.findall(email_pattern, text, re.IGNORECASE))
        phones = set()
        for pattern in phone_patterns:
            phones.update(re.findall(pattern, text))
        
        cleaned_phones = set()
        for phone in phones:
            if isinstance(phone, tuple):
                phone = ''.join(filter(None, phone))
            
            cleaned_phone = re.sub(r'\D', '', str(phone))
            if 10 <= len(cleaned_phone) <= 15:
                cleaned_phones.add(cleaned_phone)
        
        return {
            'emails': list(emails),
            'phones': list(cleaned_phones)
        }

    def create_gui(self):
        """
        Creates a simple GUI for running the tool.
        """
        root = tk.Tk()
        root.title("Web Research Tool")
        root.geometry("500x300")
        
        label = ttk.Label(root, text="Click 'Start' to run the web research tool")
        label.pack(pady=10)
        
        start_button = ttk.Button(root, text="Start", command=self.run_research)
        start_button.pack(pady=5)
        
        stop_button = ttk.Button(root, text="Stop", command=self.stop_research)
        stop_button.pack(pady=5)
        
        self.status_label = ttk.Label(root, text="Status: Idle")
        self.status_label.pack(pady=10)
        
        # Progress bar
        self.progress_bar = ttk.Progressbar(root, orient="horizontal", length=400, mode="determinate")
        self.progress_bar.pack(pady=10)
        
        self.current_company_label = ttk.Label(root, text="")
        self.current_company_label.pack(pady=10)

        root.mainloop()

    def run_research(self):
        """
        Run the research process.
        """
        self.status_label.config(text="Status: Running...")
        
        # Use threading to avoid freezing the GUI
        threading.Thread(target=self.execute_research).start()

    def stop_research(self):
        """
        Stop the research process.
        """
        self.stop_event.set()
        self.status_label.config(text="Status: Stopped")

    def execute_research(self):
        """
        Perform the research logic for each company in the Excel file.
        """
        num_companies = len(self.companies)
        self.progress_bar["maximum"] = num_companies
        
        for index, row in self.companies.iterrows():
            if self.stop_event.is_set():
                break
            
            company_name = row['Company Name']
            self.current_company_label.config(text=f"Searching: {company_name}")
            
            company_info = self.search_company(company_name)
            self.results.append(company_info)
            
            # Update progress
            self.progress += 1
            self.progress_bar["value"] = self.progress
            self.status_label.config(text=f"Progress: {self.progress}/{num_companies} ({int(self.progress/num_companies*100)}%)")
            
            time.sleep(random.randint(2, 5))
        
        self.status_label.config(text="Status: Completed")

def main():
    def launch_research_tool():
        WebResearchTool('companies.xlsx').create_gui()

    if not os.path.exists('companies.xlsx'):
        root = tk.Tk()
        root.withdraw()
        file_path = filedialog.askopenfilename(
            title="Select Companies Excel File",
            filetypes=[("Excel Files", "*.xlsx *.xls")]
        )
        
        if file_path:
            launch_research_tool()
        else:
            messagebox.showerror("Error", "No input file selected. Please provide an Excel file with company names.")
    else:
        launch_research_tool()

if __name__ == "__main__":
    main()
