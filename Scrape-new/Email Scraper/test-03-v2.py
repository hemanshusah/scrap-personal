import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time
import threading
import queue
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import tkinter as tk
from tkinter import ttk
import os

class WebResearchTool:
    def __init__(self, input_file, max_workers=10):
        """
        Initialize the research tool with advanced features
        
        :param input_file: Path to Excel file with company names
        :param max_workers: Number of concurrent threads
        """
        self.companies = pd.read_excel(input_file)
        self.results = []
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept-Language': 'en-US,en;q=0.9'
        }
        self.max_workers = max_workers
        self.is_paused = False
        self.pause_event = threading.Event()
        self.stop_event = threading.Event()
    
    def custom_google_search(self, query, num_results=3):
        """
        Perform a custom Google search using requests
        
        :param query: Search query
        :param num_results: Number of search results to return
        :return: List of search result URLs
        """
        base_url = "https://www.google.com/search"
        query_params = {
            'q': query,
            'num': num_results
        }
        
        try:
            response = requests.get(base_url, params=query_params, headers=self.headers, timeout=10)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find search result links
            search_results = []
            for link in soup.find_all('div', class_='yuRUbf'):
                url = link.find('a')['href']
                search_results.append(url)
                
                if len(search_results) == num_results:
                    break
            
            return search_results
        
        except Exception as e:
            print(f"Search error: {e}")
            return []
    
    def extract_contact_info(self, text):
        """
        Extract contact information from text
        
        :param text: Text to search for contact information
        :return: Dictionary with found emails and phone numbers
        """
        # Optimized regex patterns
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        phone_patterns = [
            r'(\+\d{1,2}\s?)?(\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}',  # US/International
            r'\b\d{10}\b',  # 10-digit
            r'\+?91[-\s]?\d{10}',  # Indian
        ]
        
        # Use set comprehension for efficiency
        emails = {email.lower() for email in re.findall(email_pattern, text)}
        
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
    
    def search_company(self, company_name):
        """
        Search for company information with enhanced error handling
        
        :param company_name: Name of the company to search
        :return: Dictionary with search results and contact info
        """
        # Check for pause or stop
        if self.stop_event.is_set():
            return None
        
        if self.is_paused:
            self.pause_event.wait()
        
        company_info = {'name': company_name, 'results': []}
        
        try:
            # Optimized search query
            search_query = f"{company_name} contact information official website"
            search_results = self.custom_google_search(search_query)
            
            # Parallel processing of search results
            for url in search_results:
                # Skip if stopped
                if self.stop_event.is_set():
                    return None
                
                try:
                    # Reduced delay
                    time.sleep(0.5)
                    
                    response = requests.get(url, timeout=5, headers=self.headers)
                    
                    if response.status_code != 200:
                        continue
                    
                    # Memory-efficient text extraction
                    soup = BeautifulSoup(response.text, 'html.parser')
                    page_text = soup.get_text(separator=' ', strip=True)
                    
                    # Extract contact info
                    contact_info = self.extract_contact_info(page_text)
                    
                    # Only add if contact info found
                    if contact_info['emails'] or contact_info['phones']:
                        company_info['results'].append({
                            'url': url,
                            'emails': contact_info['emails'],
                            'phones': contact_info['phones']
                        })
                
                except Exception as e:
                    # Silently handle individual URL errors
                    continue
            
            return company_info
        
        except Exception:
            # Minimal error logging
            return company_info
    
    def research_companies(self):
        """
        Research companies using thread pool for parallel processing
        """
        # Reset events
        self.stop_event.clear()
        self.pause_event.clear()
        self.is_paused = False
        
        # Create progress tracking
        results_queue = queue.Queue()
        
        def worker(companies):
            """Internal worker for parallel processing"""
            for company in companies:
                # Check for stop
                if self.stop_event.is_set():
                    break
                
                # Wait if paused
                if self.is_paused:
                    self.pause_event.wait()
                
                result = self.search_company(company)
                if result:
                    results_queue.put(result)
        
        # Split companies for parallel processing
        chunk_size = len(self.companies) // self.max_workers + 1
        company_chunks = [
            self.companies['Company Name'][i:i+chunk_size].tolist() 
            for i in range(0, len(self.companies), chunk_size)
        ]
        
        # Parallel execution
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = [
                executor.submit(worker, chunk) 
                for chunk in company_chunks
            ]
            
            # Collect results
            while not self.stop_event.is_set():
                try:
                    result = results_queue.get(timeout=2)
                    if result:
                        self.results.append(result)
                except queue.Empty:
                    # Check if all futures are done
                    if all(future.done() for future in futures):
                        break
        
        return self.results
    
    def save_results(self, output_file='research_results.xlsx'):
        """
        Save results with enhanced formatting
        """
        # Flatten results
        flat_results = []
        for company in self.results:
            if not company['results']:
                flat_results.append({
                    'Company Name': company['name'],
                    'URL': None,
                    'Emails': None,
                    'Phones': None
                })
            else:
                for result in company['results']:
                    flat_results.append({
                        'Company Name': company['name'],
                        'URL': result['url'],
                        'Emails': ', '.join(result['emails']) if result['emails'] else None,
                        'Phones': ', '.join(result['phones']) if result['phones'] else None
                    })
        
        results_df = pd.DataFrame(flat_results)
        results_df.to_excel(output_file, index=False)
        print(f"Results saved to {output_file}")
        return results_df
    
    def create_gui(self):
        """
        Create a GUI for controlling the research process
        """
        def start_research():
            # Disable start button, enable pause/stop
            start_btn.config(state=tk.DISABLED)
            pause_btn.config(state=tk.NORMAL)
            stop_btn.config(state=tk.NORMAL)
            
            # Start research in a separate thread
            def run_research():
                try:
                    self.research_companies()
                    df = self.save_results()
                    
                    # Update GUI after research
                    status_label.config(text="Research Completed!", foreground="green")
                    start_btn.config(state=tk.NORMAL)
                    pause_btn.config(state=tk.DISABLED)
                    stop_btn.config(state=tk.DISABLED)
                except Exception as e:
                    status_label.config(text=f"Error: {str(e)}", foreground="red")
            
            threading.Thread(target=run_research, daemon=True).start()
        
        def pause_research():
            self.is_paused = not self.is_paused
            if self.is_paused:
                pause_btn.config(text="Resume")
                status_label.config(text="Research Paused", foreground="orange")
                self.pause_event.clear()
            else:
                pause_btn.config(text="Pause")
                status_label.config(text="Research Resumed", foreground="green")
                self.pause_event.set()
        
        def stop_research():
            self.stop_event.set()
            status_label.config(text="Research Stopped", foreground="red")
            start_btn.config(state=tk.NORMAL)
            pause_btn.config(state=tk.DISABLED)
            stop_btn.config(state=tk.DISABLED)
        
        # Create main window
        root = tk.Tk()
        root.title("Web Research Tool")
        root.geometry("400x300")
        
        # Input file selection
        input_frame = ttk.Frame(root)
        input_frame.pack(pady=10)
        
        ttk.Label(input_frame, text="Input Excel File:").pack(side=tk.LEFT)
        file_path = tk.StringVar(value='companies.xlsx')
        ttk.Entry(input_frame, textvariable=file_path, width=30).pack(side=tk.LEFT, padx=5)
        
        # Control buttons
        btn_frame = ttk.Frame(root)
        btn_frame.pack(pady=10)
        
        start_btn = ttk.Button(btn_frame, text="Start Research", command=start_research)
        start_btn.pack(side=tk.LEFT, padx=5)
        
        pause_btn = ttk.Button(btn_frame, text="Pause", command=pause_research, state=tk.DISABLED)
        pause_btn.pack(side=tk.LEFT, padx=5)
        
        stop_btn = ttk.Button(btn_frame, text="Stop", command=stop_research, state=tk.DISABLED)
        stop_btn.pack(side=tk.LEFT, padx=5)
        
        # Status label
        status_label = ttk.Label(root, text="Ready to start research", foreground="blue")
        status_label.pack(pady=10)
        
        root.mainloop()

# Main execution
def main():
    tool = WebResearchTool('companies.xlsx', max_workers=10)
    tool.create_gui()

if __name__ == "__main__":
    main()