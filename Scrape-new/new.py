import time
import re
import pandas as pd
import random
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from bs4 import BeautifulSoup
from tqdm import tqdm

# Initialize WebDriver (ensure you have the right path to ChromeDriver)
driver_path = '/opt/homebrew/bin/chromedriver'  # Update with your ChromeDriver path
service = Service(driver_path)
driver = webdriver.Chrome(service=service)

def get_emails_from_google(company_name):
    search_url = f"https://www.google.com/search?q={company_name} email contact"
    driver.get(search_url)
    time.sleep(2)

    # Parse Google search results
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    links = [a['href'] for a in soup.select('a[href]') if 'url?q=' in a['href']]
    
    emails = set()
    for link in links[:10]:  # Limit to the top 10 links for efficiency
        try:
            driver.get(link.split('&')[0].replace('/url?q=', ''))
            time.sleep(2)
            page_soup = BeautifulSoup(driver.page_source, 'html.parser')
            
            # Find all email-like patterns
            found_emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', page_soup.get_text())
            emails.update(found_emails)
            
            # Stop if we already have 10 emails
            if len(emails) >= 10:
                break
        except Exception as e:
            print(f"Error processing {link}: {e}")
    
    return list(emails)[:10]  # Return a maximum of 10 emails

# Function to process a list of companies and save results to Excel
def get_emails_for_companies(file_path):
    # Load the list of companies from an Excel file
    df = pd.read_excel(file_path)
    results = []

    print("Scraping emails, please wait...")
    # Using tqdm to create a progress bar
    for company_name in tqdm(df['Company Name'], desc="Processing Companies", colour="blue"):
        emails = get_emails_from_google(company_name)
        results.append({
            'Company Name': company_name,
            'Emails': ', '.join(emails) if emails else None
        })
        
        # Sleep for a random duration between 2 to 5 seconds
        time.sleep(random.uniform(2, 5))

    # Save results to a new Excel file
    result_df = pd.DataFrame(results)
    result_df.to_excel("scraped_emails.xlsx", index=False)
    print("Scraping completed. Results saved to scraped_emails.xlsx")

# Run the function on your file
get_emails_for_companies("company-1.xlsx")

# Close the WebDriver
driver.quit()
