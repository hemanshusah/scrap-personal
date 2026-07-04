import pandas as pd
import requests
from googlesearch import search as google_search
from bs4 import BeautifulSoup
import re
import time

class WebResearchTool:
    def __init__(self, input_file):
        """
        Initialize the research tool with an Excel input file
        
        :param input_file: Path to Excel file with company names
        """
        self.companies = pd.read_excel(input_file)
        self.results = []
    
    def extract_contact_info(self, text):
        """
        Extract email and phone numbers from text
        
        :param text: Text to search for contact information
        :return: Dictionary with found emails and phone numbers
        """
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        phone_pattern = r'(\+\d{1,2}\s?)?(\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}'
        
        emails = re.findall(email_pattern, text)
        phones = re.findall(phone_pattern, text)
        
        return {
            'emails': list(set(emails)),
            'phones': [phone[0] + phone[1] + phone[2] for phone in phones]
        }
    
    def search_company(self, company_name, max_results=3):
        """
        Search for company information
        
        :param company_name: Name of the company to search
        :param max_results: Maximum number of search results to check
        :return: Dictionary with search results and contact info
        """
        company_info = {'name': company_name, 'results': []}
        
        try:
            # Perform Google search
            search_results = list(google_search(company_name + " contact information", num=max_results))
            
            # Check each search result
            for url in search_results:
                try:
                    # Add a small delay to avoid potential rate limiting
                    time.sleep(1)
                    
                    response = requests.get(url, timeout=10, 
                                            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'})
                    
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # Extract text from webpage
                    page_text = soup.get_text()
                    
                    # Find contact information
                    contact_info = self.extract_contact_info(page_text)
                    
                    company_info['results'].append({
                        'url': url,
                        'emails': contact_info['emails'],
                        'phones': contact_info['phones']
                    })
                    
                except Exception as e:
                    print(f"Error searching {url}: {e}")
            
            return company_info
        
        except Exception as e:
            print(f"Error searching for {company_name}: {e}")
            return company_info
    
    def research_companies(self):
        """
        Research all companies in the input file
        """
        for index, row in self.companies.iterrows():
            company_name = row['Company Name']
            result = self.search_company(company_name)
            self.results.append(result)
        
        return self.results
    
    def save_results(self, output_file='research_results.xlsx'):
        """
        Save research results to Excel
        
        :param output_file: Path to save output Excel file
        """
        results_df = pd.DataFrame(self.results)
        results_df.to_excel(output_file, index=False)
        print(f"Results saved to {output_file}")

# Example usage
def main():
    tool = WebResearchTool('companies.xlsx')
    results = tool.research_companies()
    tool.save_results()

if __name__ == "__main__":
    main()