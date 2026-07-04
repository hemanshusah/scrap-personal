import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from tqdm import tqdm
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from threading import Thread
import logging
from selenium.webdriver.chrome.options import Options

# Set up logging
logging.basicConfig(filename="linkedin_automation.log", level=logging.INFO,
                    format="%(asctime)s:%(levelname)s:%(message)s")

# Initialize variables
is_paused = False
is_stopped = False
contact_list = []
sent_requests = set()
file_path = "LinkedIn_Contacts.xlsx"
driver = None  # Global driver variable

# Analytics
total_connections_sent_lifetime = 0
total_connections_sent_this_run = 0
duplicates_found = 0

def setup_driver():
    chrome_options = Options()
    chrome_options.add_argument("--disable-notifications")
    chrome_options.add_argument("--start-maximized")
    return webdriver.Chrome(options=chrome_options)

def login(driver, username, password):
    try:
        driver.get("https://www.linkedin.com/login")
        username_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "username"))
        )
        username_field.send_keys(username)
        
        password_field = driver.find_element(By.ID, "password")
        password_field.send_keys(password)
        password_field.send_keys(Keys.RETURN)
        
        # Wait for login to complete and feed to load
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.CLASS_NAME, "feed-shared-update-v2"))
        )
        logging.info("Logged in successfully.")
        return True
    except Exception as e:
        logging.error(f"Login failed: {str(e)}")
        return False

def connect_with_message(driver, niches, country, custom_message):
    global is_paused, is_stopped, contact_list, sent_requests
    global total_connections_sent_this_run, duplicates_found

    try:
        niche_list = [niche.strip() for niche in niches.split(",")]

        for niche in niche_list:
            if is_stopped:
                break

            search_query = f"{niche} {country}"
            encoded_query = search_query.replace(" ", "%20")
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={encoded_query}&origin=GLOBAL_SEARCH_HEADER"
            
            driver.get(search_url)
            time.sleep(3)  # Allow page to load completely

            # Wait for search results to load
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CLASS_NAME, "reusable-search__result-container"))
            )

            # Get all profile cards
            profile_cards = driver.find_elements(By.CLASS_NAME, "reusable-search__result-container")
            logging.info(f"Found {len(profile_cards)} profiles for {niche} in {country}")

            for profile in tqdm(profile_cards, desc=f"Processing {niche}"):
                if is_stopped:
                    break
                    
                while is_paused:
                    time.sleep(1)

                try:
                    # Find the connect button within the profile card
                    connect_btn = profile.find_element(By.XPATH, ".//button[contains(@aria-label, 'Connect')]")
                    
                    # Extract profile information before clicking connect
                    name = profile.find_element(By.CSS_SELECTOR, "span.entity-result__title-text").text.strip()
                    try:
                        location = profile.find_element(By.CSS_SELECTOR, ".entity-result__secondary-subtitle").text.strip()
                    except:
                        location = "N/A"

                    # Check for duplicate
                    if name in [contact['Name'] for contact in contact_list]:
                        duplicates_found += 1
                        continue

                    # Click connect button
                    driver.execute_script("arguments[0].click();", connect_btn)
                    time.sleep(1)

                    # Look for "Add a note" button
                    try:
                        add_note_btn = WebDriverWait(driver, 5).until(
                            EC.element_to_be_clickable((By.XPATH, "//button[contains(@aria-label, 'Add a note')]"))
                        )
                        add_note_btn.click()
                        time.sleep(1)

                        # Find and fill in the custom message
                        message_field = WebDriverWait(driver, 5).until(
                            EC.presence_of_element_located((By.ID, "custom-message"))
                        )
                        message_field.send_keys(custom_message)

                        # Click Send
                        send_btn = WebDriverWait(driver, 5).until(
                            EC.element_to_be_clickable((By.XPATH, "//button[contains(@aria-label, 'Send now')]"))
                        )
                        send_btn.click()

                        # Add to contact list
                        contact_list.append({
                            'Name': name,
                            'Country': location,
                            'Niche': niche,
                            'Email': 'N/A',
                            'Phone': 'N/A'
                        })

                        total_connections_sent_this_run += 1
                        update_statistics_labels()
                        logging.info(f"Connection request sent to: {name}")

                        time.sleep(3)  # Delay between requests to avoid automation detection

                    except Exception as e:
                        logging.error(f"Error sending connection request: {str(e)}")
                        continue

                except Exception as e:
                    logging.error(f"Error processing profile: {str(e)}")
                    continue

            save_to_excel()

    except Exception as e:
        logging.error(f"Major error in connect_with_message: {str(e)}")
        messagebox.showerror("Error", f"An error occurred: {str(e)}")

def save_to_excel():
    global total_connections_sent_lifetime
    try:
        df = pd.DataFrame(contact_list)
        df.drop_duplicates(subset=['Name', 'Country', 'Niche'], inplace=True)
        df.to_excel(file_path, index=False)
        total_connections_sent_lifetime += total_connections_sent_this_run
        logging.info(f"Data saved to {file_path}")
    except Exception as e:
        logging.error(f"Error saving to Excel: {str(e)}")
        messagebox.showerror("Error", f"Failed to save data: {str(e)}")

def update_statistics_labels():
    total_lifetime_label.config(text=f"Total Connections Sent (Lifetime): {total_connections_sent_lifetime}")
    total_run_label.config(text=f"Total Connections Sent (This Run): {total_connections_sent_this_run}")
    duplicates_label.config(text=f"Number of Duplicates Found: {duplicates_found}")

def start_automation():
    global is_stopped, is_paused, driver
    
    # Validate inputs
    if not entry_username.get() or not entry_password.get() or not entry_niche.get() or not entry_country.get():
        messagebox.showerror("Error", "Please fill in all required fields")
        return

    try:
        driver = setup_driver()
        if login(driver, entry_username.get(), entry_password.get()):
            is_stopped = False
            is_paused = False
            connect_with_message(driver, entry_niche.get(), entry_country.get(), entry_message.get())
    except Exception as e:
        logging.error(f"Error in automation: {str(e)}")
        messagebox.showerror("Error", f"Automation failed: {str(e)}")

def start():
    Thread(target=start_automation).start()

def pause():
    global is_paused
    is_paused = not is_paused
    if is_paused:
        pause_button.config(text="Resume")
        save_to_excel()
        logging.info("Automation paused")
    else:
        pause_button.config(text="Pause")
        logging.info("Automation resumed")

def stop():
    global is_stopped, driver
    is_stopped = True
    save_to_excel()
    logging.info("Automation stopped")
    if driver:
        try:
            driver.quit()
        except:
            pass
    messagebox.showinfo("Status", "Automation stopped successfully")

def download_data():
    try:
        file_location = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel files", "*.xlsx")],
            initialfile="LinkedIn_Contacts_Export.xlsx"
        )
        if file_location:
            df = pd.DataFrame(contact_list)
            df.to_excel(file_location, index=False)
            messagebox.showinfo("Success", f"Data exported to {file_location}")
    except Exception as e:
        logging.error(f"Error downloading data: {str(e)}")
        messagebox.showerror("Error", f"Failed to download data: {str(e)}")

# GUI Setup
root = tk.Tk()
root.title("LinkedIn Connection Automation")
root.geometry("600x400")

# Create main frame with padding
main_frame = ttk.Frame(root, padding="10")
main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

# Input fields
ttk.Label(main_frame, text="LinkedIn Username/Email:").grid(row=0, column=0, sticky=tk.W, pady=5)
entry_username = ttk.Entry(main_frame, width=40)
entry_username.grid(row=0, column=1, columnspan=2, pady=5)

ttk.Label(main_frame, text="LinkedIn Password:").grid(row=1, column=0, sticky=tk.W, pady=5)
entry_password = ttk.Entry(main_frame, show="*", width=40)
entry_password.grid(row=1, column=1, columnspan=2, pady=5)

ttk.Label(main_frame, text="Niches (comma-separated):").grid(row=2, column=0, sticky=tk.W, pady=5)
entry_niche = ttk.Entry(main_frame, width=40)
entry_niche.grid(row=2, column=1, columnspan=2, pady=5)

ttk.Label(main_frame, text="Country:").grid(row=3, column=0, sticky=tk.W, pady=5)
entry_country = ttk.Entry(main_frame, width=40)
entry_country.grid(row=3, column=1, columnspan=2, pady=5)

ttk.Label(main_frame, text="Custom Message:").grid(row=4, column=0, sticky=tk.W, pady=5)
entry_message = ttk.Entry(main_frame, width=40)
entry_message.grid(row=4, column=1, columnspan=2, pady=5)

# Statistics labels
total_lifetime_label = ttk.Label(main_frame, text=f"Total Connections Sent (Lifetime): {total_connections_sent_lifetime}")
total_lifetime_label.grid(row=5, column=0, columnspan=3, pady=5)

total_run_label = ttk.Label(main_frame, text=f"Total Connections Sent (This Run): {total_connections_sent_this_run}")
total_run_label.grid(row=6, column=0, columnspan=3, pady=5)

duplicates_label = ttk.Label(main_frame, text=f"Number of Duplicates Found: {duplicates_found}")
duplicates_label.grid(row=7, column=0, columnspan=3, pady=5)

# Control buttons
button_frame = ttk.Frame(main_frame)
button_frame.grid(row=8, column=0, columnspan=3, pady=10)

start_button = ttk.Button(button_frame, text="Start", command=start)
start_button.grid(row=0, column=0, padx=5)

pause_button = ttk.Button(button_frame, text="Pause", command=pause)
pause_button.grid(row=0, column=1, padx=5)

stop_button = ttk.Button(button_frame, text="Stop", command=stop)
stop_button.grid(row=0, column=2, padx=5)

download_button = ttk.Button(button_frame, text="Download Data", command=download_data)
download_button.grid(row=0, column=3, padx=5)

# Configure grid weights for resizing
main_frame.columnconfigure(1, weight=1)
for i in range(9):
    main_frame.rowconfigure(i, weight=1)

if __name__ == "__main__":
    root.mainloop()