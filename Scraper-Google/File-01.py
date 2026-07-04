import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time
import tkinter as tk
from tkinter import filedialog, messagebox
import pickle
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

class CompanyInfoScraper:
    def __init__(self):
        self.processed_companies = set()
        self.results = []
        self.is_paused = False
        self.driver = None
        self.setup_gui()
        
    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("Company Information Scraper")
        self.root.geometry("400x300")
        
        # Buttons
        tk.Button(self.root, text="Select PDF", command=self.select_pdf).pack(pady=10)
        tk.Button(self.root, text="Start Scraping", command=self.start_scraping).pack(pady=10)
        self.pause_button = tk.Button(self.root, text="Pause", command=self.toggle_pause)
        self.pause_button.pack(pady=10)
        tk.Button(self.root, text="Export Results", command=self.export_results).pack(pady=10)
        
        # Progress information
        self.progress_label = tk.Label(self.root, text="Ready to start...")
        self.progress_label.pack(pady=10)
        
    def select_pdf(self):
        self.pdf_path = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if self.pdf_path:
            self.progress_label.config(text=f"Selected: {self.pdf_path}")
            
    def extract_companies_from_pdf(self):
        # Note: You'll need to implement PDF extraction using a library like PyPDF2 or pdfplumber
        # This is a placeholder that returns dummy data
        return ["Company A", "Company B", "Company C"]
    
    def get_company_info(self, company_name):
        if company_name in self.processed_companies:
            return None
            
        try:
            # Google search URL
            search_url = f"https://www.google.com/search?q={company_name}+contact+information"
            
            # Configure Selenium WebDriver
            if not self.driver:
                options = webdriver.ChromeOptions()
                options.add_argument('--headless')
                self.driver = webdriver.Chrome(options=options)
            
            self.driver.get(search_url)
            time.sleep(2)  # Respect rate limits
            
            # Get first 4-5 results
            results = self.driver.find_elements(By.CSS_SELECTOR, "div.g")
            
            contact_info = {
                'company_name': company_name,
                'email': set(),
                'phone': set()
            }
            
            # Process first 4-5 results
            for result in results[:5]:
                try:
                    link = result.find_element(By.CSS_SELECTOR, "a").get_attribute("href")
                    self.driver.get(link)
                    time.sleep(2)
                    
                    # Extract page content
                    page_content = self.driver.page_source
                    
                    # Find emails
                    emails = re.findall(r'[\w\.-]+@[\w\.-]+\.\w+', page_content)
                    contact_info['email'].update(emails)
                    
                    # Find phone numbers
                    phones = re.findall(r'[\+\(]?[1-9][0-9 .\-\(\)]{8,}[0-9]', page_content)
                    contact_info['phone'].update(phones)
                    
                except Exception as e:
                    print(f"Error processing result: {str(e)}")
                    continue
            
            # Convert sets to lists for JSON serialization
            contact_info['email'] = list(contact_info['email'])
            contact_info['phone'] = list(contact_info['phone'])
            
            self.processed_companies.add(company_name)
            return contact_info
            
        except Exception as e:
            print(f"Error processing company {company_name}: {str(e)}")
            return None
    
    def toggle_pause(self):
        self.is_paused = not self.is_paused
        button_text = "Resume" if self.is_paused else "Pause"
        self.pause_button.config(text=button_text)
        
        if self.is_paused:
            self.save_progress()
    
    def save_progress(self):
        # Save progress to file
        progress_data = {
            'processed_companies': self.processed_companies,
            'results': self.results
        }
        with open('scraper_progress.pkl', 'wb') as f:
            pickle.dump(progress_data, f)
    
    def load_progress(self):
        try:
            with open('scraper_progress.pkl', 'rb') as f:
                progress_data = pickle.load(f)
                self.processed_companies = progress_data['processed_companies']
                self.results = progress_data['results']
        except FileNotFoundError:
            pass
    
    def export_results(self):
        if not self.results:
            messagebox.showwarning("Warning", "No results to export!")
            return
            
        df = pd.DataFrame(self.results)
        export_path = filedialog.asksaveasfilename(
            defaultextension='.xlsx',
            filetypes=[("Excel files", "*.xlsx")]
        )
        
        if export_path:
            df.to_excel(export_path, index=False)
            messagebox.showinfo("Success", "Results exported successfully!")
    
    def start_scraping(self):
        if not hasattr(self, 'pdf_path'):
            messagebox.showerror("Error", "Please select a PDF file first!")
            return
            
        self.load_progress()
        companies = self.extract_companies_from_pdf()
        
        for company in companies:
            if self.is_paused:
                self.progress_label.config(text="Scraping paused...")
                return
                
            self.progress_label.config(text=f"Processing: {company}")
            info = self.get_company_info(company)
            
            if info:
                self.results.append(info)
                self.root.update()
        
        if self.driver:
            self.driver.quit()
            
        self.progress_label.config(text="Scraping completed!")
        
    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    scraper = CompanyInfoScraper()
    scraper.run()