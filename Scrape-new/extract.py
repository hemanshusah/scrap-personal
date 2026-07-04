import pandas as pd
import requests
from tqdm import tqdm
from colorama import Fore, Style, init

# Initialize colorama
init(autoreset=True)

# API Key (you need to sign up and get your API key from Hunter.io or Clearbit)
HUNTER_API_KEY = '85f6b8d925fefb8034e6b1a44f9bf631a5a321c9'

def get_company_email(company_name):
    url = f"https://api.hunter.io/v2/domain-search?company={company_name}&api_key={HUNTER_API_KEY}"
    response = requests.get(url)
    data = response.json()

    emails = []
    phones = []

    if 'data' in data and 'emails' in data['data']:
        emails = [email['value'] for email in data['data']['emails']]
    if 'data' in data and 'phone_numbers' in data['data']:
        phones = [phone['number'] for phone in data['data']['phone_numbers']]

    return emails, phones

def get_contact_info_from_excel(file_path):
    df = pd.read_excel(file_path)
    results = []

    # Progress bar for processing each company name
    print("Retrieving contact info, please wait...")
    for company_name in tqdm(df['Company Name'], desc="Processing", colour="blue"):  # Assuming 'Company Name' column exists
        emails, phones = get_company_email(company_name)
        results.append({
            'Company Name': company_name,
            'Emails': ', '.join(emails) if emails else None,
            'Phone Numbers': ', '.join(phones) if phones else None
        })

    # Convert results to DataFrame and save to Excel
    result_df = pd.DataFrame(results)
    output_path = "company-automate_contact.xlsx"
    result_df.to_excel(output_path, index=False)

    # Display colorful completion message
    print(Fore.GREEN + Style.BRIGHT + f"\nContacts retrieval completed successfully! Results saved to {output_path}")

# Run the function with your Excel file
get_contact_info_from_excel("company.xlsx")
