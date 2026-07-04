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

class CompanyScraper:
    def __init__(self):
        self.setup_gui()
        self.results = []
        self.is_running = False
        self.is_paused = False
        self.user_agent = UserAgent()
        
    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("Company Email Scraper")
        self.root.geometry("800x600")
        
        # Main frame
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.grid(row=0, column=0, sticky="nsew")
        
        # File selection
        ttk.Label(main_frame, text="Input File (Excel/CSV):").grid(row=0, column=0, sticky="w")
        self.file_path = tk.StringVar()
        ttk.Entry(main_frame, textvariable=self.file_path, width=50).grid(row=0, column=1, padx=5)
        ttk.Button(main_frame, text="Browse", command=self.browse_file).grid(row=0, column=2)
        
        # Progress bar
        self.progress_var = tk.DoubleVar()
        ttk.Label(main_frame, text="Progress:").grid(row=1, column=0, sticky="w", pady=10)
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, length=300)
        self.progress_bar.grid(row=1, column=1, columnspan=2, sticky="ew", pady=10)
        
        # Control buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=3, pady=10)
        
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
        columns = ('Company', 'Email', 'Website')
        self.tree = ttk.Treeview(parent, columns=columns, show='headings')
        
        # Set column headings
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=200)
        
        # Add scrollbars
        yscroll = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=self.tree.yview)
        xscroll = ttk.Scrollbar(parent, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        
        # Grid layout
        self.tree.grid(row=3, column=0, columnspan=3, sticky="nsew", pady=10)
        yscroll.grid(row=3, column=3, sticky="ns", pady=10)
        xscroll.grid(row=4, column=0, columnspan=3, sticky="ew")
        
        parent.rowconfigure(3, weight=1)

    def browse_file(self):
        file_types = (
            ('Excel files', '*.xlsx'),
            ('CSV files', '*.csv'),
            ('All files', '*.*')
        )
        filename = filedialog.askopenfilename(filetypes=file_types)
        if filename:
            self.file_path.set(filename)

    def extract_emails_from_text(self, text):
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        return set(re.findall(email_pattern, text))

    def search_company(self, company_name):
        try:
            # Search Google
            search_url = f"https://www.google.com/search?q={company_name} email contact"
            headers = {'User-Agent': self.user_agent.random}
            response = requests.get(search_url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Extract all text
                text = soup.get_text()
                emails = self.extract_emails_from_text(text)
                
                # Get possible website from search results
                website = None
                for link in soup.find_all('a'):
                    href = link.get('href', '')
                    if 'google' not in href and company_name.lower() in href.lower():
                        website = href
                        break
                
                # Try to scrape the website if found
                if website:
                    try:
                        website_response = requests.get(website, headers=headers, timeout=10)
                        if website_response.status_code == 200:
                            website_soup = BeautifulSoup(website_response.text, 'html.parser')
                            website_emails = self.extract_emails_from_text(website_soup.get_text())
                            emails.update(website_emails)
                    except:
                        pass
                
                return {
                    'company': company_name,
                    'emails': list(emails),
                    'website': website
                }
            
        except Exception as e:
            print(f"Error processing {company_name}: {str(e)}")
        
        return {
            'company': company_name,
            'emails': [],
            'website': None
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
            
            result = self.search_company(company)
            self.results.append(result)
            
            # Update GUI
            self.root.after(0, self.update_progress, i + 1, total)
            self.root.after(0, self.add_result_to_tree, result)
            
            # Delay to avoid getting blocked
            time.sleep(2)
        
        self.root.after(0, self.scraping_completed)

    def update_progress(self, current, total):
        progress = (current / total) * 100
        self.progress_var.set(progress)

    def add_result_to_tree(self, result):
        emails_str = ', '.join(result['emails']) if result['emails'] else 'Not found'
        self.tree.insert('', 'end', values=(
            result['company'],
            emails_str,
            result['website'] or 'Not found'
        ))

    def scraping_completed(self):
        self.is_running = False
        self.start_button.configure(state=tk.NORMAL)
        self.pause_button.configure(state=tk.DISABLED)
        self.export_button.configure(state=tk.NORMAL)
        messagebox.showinfo("Complete", "Scraping completed!")

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        self.pause_button.configure(text="Resume" if self.is_paused else "Pause")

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
                df.to_excel(filename, index=False)
                messagebox.showinfo("Success", f"Results exported to {filename}")
                
        except Exception as e:
            messagebox.showerror("Error", f"Error exporting results: {str(e)}")

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    scraper = CompanyScraper()
    scraper.run()