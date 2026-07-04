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

class IndianCompanyScraper:
    def __init__(self):
        self.setup_gui()
        self.results = []
        self.is_running = False
        self.is_paused = False
        self.user_agent = UserAgent()
        self.session = requests.Session()
    
    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("Indian Company Contact Scraper")
        self.root.geometry("1000x700")
        
        # Main frame
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.grid(row=0, column=0, sticky="nsew")
        
        # File selection
        ttk.Label(main_frame, text="Input File (Excel/CSV):").grid(row=0, column=0, sticky="w")
        self.file_path = tk.StringVar()
        ttk.Entry(main_frame, textvariable=self.file_path, width=60).grid(row=0, column=1, padx=5)
        ttk.Button(main_frame, text="Browse", command=self.browse_file).grid(row=0, column=2)
        
        # Progress bar and status
        self.progress_var = tk.DoubleVar()
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(main_frame, text="Progress:").grid(row=1, column=0, sticky="w", pady=10)
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, length=400)
        self.progress_bar.grid(row=1, column=1, columnspan=2, sticky="ew", pady=10)
        ttk.Label(main_frame, textvariable=self.status_var).grid(row=2, column=1, sticky="w")
        
        # Control buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, columnspan=3, pady=10)
        
        self.start_button = ttk.Button(button_frame, text="Start", command=self.start_scraping)
        self.start_button.pack(side=tk.LEFT, padx=5)
        
        self.pause_button = ttk.Button(button_frame, text="Pause", command=self.toggle_pause, state=tk.DISABLED)
        self.pause_button.pack(side=tk.LEFT, padx=5)
        
        self.export_button = ttk.Button(button_frame, text="Export Results", command=self.export_results, state=tk.DISABLED)
        self.export_button.pack(side=tk.LEFT, padx=5)
        
        # Results treeview
        self.setup_results_tree(main_frame)
        
        # Configure grid
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
    
    def setup_results_tree(self, parent):
        columns = ('Company', 'Emails', 'Phones', 'Website', 'Source')
        self.tree = ttk.Treeview(parent, columns=columns, show='headings')
        
        # Set column headings and widths
        widths = {'Company': 200, 'Emails': 250, 'Phones': 200, 'Website': 200, 'Source': 100}
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=widths[col])
        
        # Add scrollbars
        yscroll = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=self.tree.yview)
        xscroll = ttk.Scrollbar(parent, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        
        # Grid layout
        self.tree.grid(row=4, column=0, columnspan=3, sticky="nsew", pady=10)
        yscroll.grid(row=4, column=3, sticky="ns", pady=10)
        xscroll.grid(row=5, column=0, columnspan=3, sticky="ew")
        
        parent.rowconfigure(4, weight=1)

    def extract_emails(self, text):
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        emails = set(re.findall(email_pattern, text.lower()))
        return {email for email in emails if not any(
            domain in email for domain in ['@example', '@test', '@sample']
        )}

    def extract_phones(self, text):
        # Patterns for Indian phone numbers
        patterns = [
            r'\+91[\s-]?\d{10}',  # +91 format
            r'0?\d{10}',  # 10 digits with optional 0
            r'\(\d{3,4}\)[\s-]?\d{6,7}',  # (area code) number format
            r'\d{3}[\s-]?\d{3}[\s-]?\d{4}'  # XXX-XXX-XXXX format
        ]
        
        phones = set()
        for pattern in patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                # Clean and standardize phone numbers
                cleaned = re.sub(r'[\s()-]', '', match)
                if len(cleaned) >= 10:
                    if not cleaned.startswith('+91'):
                        if cleaned.startswith('0'):
                            cleaned = '+91' + cleaned[1:]
                        else:
                            cleaned = '+91' + cleaned[-10:]
                    phones.add(cleaned)
        return phones

    def search_indian_directories(self, company_name):
        headers = {'User-Agent': self.user_agent.random}
        emails = set()
        phones = set()
        sources = set()
        website = None
        
        # List of Indian business directories to search
        directories = [
            {
                'name': 'IndiaMart',
                'url': f'https://dir.indiamart.com/search.mp?ss={urllib.parse.quote(company_name)}',
                'selector': '.company-info'
            },
            {
                'name': 'Justdial',
                'url': f'https://www.justdial.com/Search?q={urllib.parse.quote(company_name)}',
                'selector': '.store-details'
            },
            {
                'name': 'TradeIndia',
                'url': f'https://www.tradeindia.com/search.html?keyword={urllib.parse.quote(company_name)}',
                'selector': '.buyer-detail'
            }
        ]
        
        for directory in directories:
            try:
                time.sleep(2)  # Respect rate limits
                response = self.session.get(
                    directory['url'],
                    headers=headers,
                    timeout=15
                )
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # Extract all text content
                    text_content = soup.get_text()
                    
                    # Find emails and phones
                    new_emails = self.extract_emails(text_content)
                    new_phones = self.extract_phones(text_content)
                    
                    if new_emails or new_phones:
                        emails.update(new_emails)
                        phones.update(new_phones)
                        sources.add(directory['name'])
                        
                        # Try to find website
                        if not website:
                            for link in soup.find_all('a'):
                                href = link.get('href', '')
                                if company_name.lower() in href.lower() and '.com' in href:
                                    website = href
                                    break
                    
            except Exception as e:
                print(f"Error with {directory['name']}: {str(e)}")
                continue
        
        # Try Google search as well
        try:
            search_url = f"https://www.google.com/search?q={company_name} contact india email phone"
            response = self.session.get(search_url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                text_content = soup.get_text()
                
                emails.update(self.extract_emails(text_content))
                phones.update(self.extract_phones(text_content))
                sources.add('Google')
                
                # Try to find company website from Google results
                if not website:
                    for link in soup.find_all('a'):
                        href = link.get('href', '')
                        if 'google' not in href.lower() and company_name.lower() in href.lower():
                            website = href
                            break
        
        except Exception as e:
            print(f"Error with Google search: {str(e)}")
        
        return {
            'company': company_name,
            'emails': list(emails),
            'phones': list(phones),
            'website': website,
            'sources': ', '.join(sources)
        }

    def start_scraping(self):
        if not self.file_path.get():
            messagebox.showerror("Error", "Please select an input file")
            return
        
        try:
            # Read company names from file
            if self.file_path.get().endswith('.xlsx'):
                df = pd.read_excel(self.file_path.get())
            else:
                df = pd.read_csv(self.file_path.get())
            
            self.companies = df.iloc[:, 0].tolist()  # First column contains company names
            
            # Clear previous results
            self.results = []
            for item in self.tree.get_children():
                self.tree.delete(item)
            
            # Update button states
            self.start_button.configure(state=tk.DISABLED)
            self.pause_button.configure(state=tk.NORMAL)
            self.export_button.configure(state=tk.DISABLED)
            
            # Start scraping thread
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
            result = self.search_indian_directories(company)
            self.results.append(result)
            
            # Update GUI
            self.root.after(0, self.update_progress, i + 1, total)
            self.root.after(0, self.add_result_to_tree, result)
            
            # Delay to avoid getting blocked
            time.sleep(3)
        
        self.root.after(0, self.scraping_completed)

    def update_progress(self, current, total):
        progress = (current / total) * 100
        self.progress_var.set(progress)

    def add_result_to_tree(self, result):
        self.tree.insert('', 'end', values=(
            result['company'],
            ', '.join(result['emails']) if result['emails'] else 'Not found',
            ', '.join(result['phones']) if result['phones'] else 'Not found',
            result['website'] or 'Not found',
            result['sources']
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

    def browse_file(self):
        file_types = (
            ('Excel files', '*.xlsx'),
            ('CSV files', '*.csv'),
            ('All files', '*.*')
        )
        filename = filedialog.askopenfilename(filetypes=file_types)
        if filename:
            self.file_path.set(filename)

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
                df['emails'] = df['emails'].apply(lambda x: ', '.join(x) if x else '')
                df['phones'] = df['phones'].apply(lambda x: ', '.join(x) if x else '')
                df.to_excel(filename, index=False)
                messagebox.showinfo("Success", f"Results exported to {filename}")
                
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting results: {str(e)}")

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    scraper = IndianCompanyScraper()
    scraper.run()