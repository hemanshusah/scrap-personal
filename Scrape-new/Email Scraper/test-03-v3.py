import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time
import threading
import queue
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import logging
import os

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
    
    def search_company(self, company_name):
        """
        Enhanced search method with multiple search strategies
        
        :param company_name: Name of the company to search
        :return: Dictionary with contact information
        """
        # Search strategies
        search_queries = [
            f"{company_name} contact information",
            f"{company_name} official website contact",
            f"{company_name} email and phone number"
        ]
        
        company_info = {
            'name': company_name,
            'contacts': []
        }
        
        for query in search_queries:
            try:
                # Perform search
                search_url = f"https://www.google.com/search?q={query}"
                
                # Send request
                response = requests.get(search_url, headers=self.headers, timeout=10)
                
                # Parse search results
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Extract potential contact pages
                search_results = soup.find_all('div', class_='yuRUbf')
                
                # Visit each search result
                for result in search_results[:3]:  # Limit to top 3 results
                    try:
                        link = result.find('a')
                        if not link:
                            continue
                        
                        url = link['href']
                        
                        # Fetch webpage content
                        page_response = requests.get(url, headers=self.headers, timeout=10)
                        page_soup = BeautifulSoup(page_response.text, 'html.parser')
                        
                        # Extract text
                        page_text = page_soup.get_text(separator=' ', strip=True)
                        
                        # Extract contact information
                        contacts = self.extract_contact_info(page_text)
                        
                        # Add non-empty contacts
                        if contacts['emails'] or contacts['phones']:
                            company_info['contacts'].append({
                                'url': url,
                                'emails': contacts['emails'],
                                'phones': contacts['phones']
                            })
                        
                        # Prevent overwhelming requests
                        time.sleep(1)
                    
                    except Exception as page_error:
                        self.logger.warning(f"Error processing page for {company_name}: {page_error}")
                
                # Stop if contacts found
                if company_info['contacts']:
                    break
            
            except Exception as search_error:
                self.logger.warning(f"Search error for {company_name}: {search_error}")
        
        return company_info
    
    def extract_contact_info(self, text):
        """
        Extract contact information from text
        
        :param text: Text to search for contact information
        :return: Dictionary with found emails and phone numbers
        """
        # Comprehensive regex patterns
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        phone_patterns = [
            r'(\+\d{1,2}\s?)?(\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}',  # US/International
            r'\b\d{10}\b',  # 10-digit
            r'\+?91[-\s]?\d{10}',  # Indian
        ]
        
        # Extract emails
        emails = set(re.findall(email_pattern, text, re.IGNORECASE))
        
        # Extract phone numbers
        phones = set()
        for pattern in phone_patterns:
            phones.update(re.findall(pattern, text))
        
        # Clean phone numbers
        cleaned_phones = set()
        for phone in phones:
            # Handle tuple results from regex
            if isinstance(phone, tuple):
                phone = ''.join(phone)
            
            # Remove non-digit characters and keep last 10 digits
            cleaned_phone = re.sub(r'\D', '', phone)
            if len(cleaned_phone) >= 10:
                cleaned_phones.add(cleaned_phone[-10:])
        
        return {
            'emails': list(emails),
            'phones': list(cleaned_phones)
        }
    
    def research_companies(self):
        """
        Research companies with comprehensive logging and error handling
        """
        # Reset results and events
        self.results = []
        self.stop_event.clear()
        
        # Parallel processing
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit search tasks
            future_to_company = {
                executor.submit(self.search_company, company): company 
                for company in self.companies['Company Name']
            }
            
            # Collect results
            for future in future_to_company:
                # Check for stop event
                if self.stop_event.is_set():
                    break
                
                try:
                    # Get result
                    result = future.result()
                    
                    # Log and store results
                    if result['contacts']:
                        self.results.append(result)
                        self.logger.info(f"Found contacts for {result['name']}")
                    else:
                        self.logger.warning(f"No contacts found for {result['name']}")
                
                except Exception as e:
                    self.logger.error(f"Error processing company: {e}")
        
        return self.results
    
    def save_results(self, output_file='research_results.xlsx'):
        """
        Save results with comprehensive formatting
        """
        # Flatten results
        flat_results = []
        for company in self.results:
            if not company['contacts']:
                flat_results.append({
                    'Company Name': company['name'],
                    'URL': None,
                    'Emails': None,
                    'Phones': None
                })
            else:
                for contact in company['contacts']:
                    flat_results.append({
                        'Company Name': company['name'],
                        'URL': contact['url'],
                        'Emails': ', '.join(contact['emails']) if contact['emails'] else None,
                        'Phones': ', '.join(contact['phones']) if contact['phones'] else None
                    })
        
        # Save to Excel
        results_df = pd.DataFrame(flat_results)
        results_df.to_excel(output_file, index=False)
        
        # Log results
        self.logger.info(f"Saved {len(results_df)} contact entries to {output_file}")
        
        return results_df
    
    def create_gui(self):
        """
        Create a comprehensive GUI for research tool
        """
        def select_input_file():
            filename = filedialog.askopenfilename(
                filetypes=[("Excel Files", "*.xlsx *.xls")]
            )
            if filename:
                file_path.set(filename)
        
        def start_research():
            # Validate input file
            input_file = file_path.get()
            if not input_file or not os.path.exists(input_file):
                messagebox.showerror("Error", "Please select a valid input file.")
                return
            
            # Disable buttons during research
            start_btn.config(state=tk.DISABLED)
            file_select_btn.config(state=tk.DISABLED)
            
            def run_research():
                try:
                    # Reinitialize tool with selected file
                    tool = WebResearchTool(input_file, max_workers=5)
                    
                    # Perform research
                    results = tool.research_companies()
                    
                    # Save results
                    output_file = 'research_results.xlsx'
                    tool.save_results(output_file)
                    
                    # Update GUI
                    status_label.config(
                        text=f"Research Completed! Found {len(results)} company contacts.",
                        foreground="green"
                    )
                    
                    # Show results in messagebox
                    messagebox.showinfo(
                        "Research Complete", 
                        f"Found contacts for {len(results)} companies.\nCheck {output_file} for details."
                    )
                
                except Exception as e:
                    # Handle and display errors
                    error_msg = str(e)
                    status_label.config(text=f"Error: {error_msg}", foreground="red")
                    messagebox.showerror("Research Error", error_msg)
                
                finally:
                    # Re-enable buttons
                    start_btn.config(state=tk.NORMAL)
                    file_select_btn.config(state=tk.NORMAL)
            
            # Start research in a separate thread
            threading.Thread(target=run_research, daemon=True).start()
        
        # Create main window
        root = tk.Tk()
        root.title("Web Contact Research Tool")
        root.geometry("500x300")
        
        # Input file selection
        input_frame = ttk.Frame(root)
        input_frame.pack(pady=20)
        
        ttk.Label(input_frame, text="Select Companies Excel File:").pack(side=tk.LEFT)
        
        file_path = tk.StringVar(value='')
        file_entry = ttk.Entry(input_frame, textvariable=file_path, width=40)
        file_entry.pack(side=tk.LEFT, padx=5)
        
        file_select_btn = ttk.Button(input_frame, text="Browse", command=select_input_file)
        file_select_btn.pack(side=tk.LEFT)
        
        # Research button
        btn_frame = ttk.Frame(root)
        btn_frame.pack(pady=20)
        
        start_btn = ttk.Button(btn_frame, text="Start Research", command=start_research)
        start_btn.pack()
        
        # Status label
        status_label = ttk.Label(root, text="Ready to start research", foreground="blue")
        status_label.pack(pady=10)
        
        root.mainloop()

# Main execution
def main():
    tool = WebResearchTool('companies.xlsx')
    tool.create_gui()

if __name__ == "__main__":
    main()