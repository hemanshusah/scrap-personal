import time
import pandas as pd
import matplotlib.pyplot as plt
from selenium import webdriver
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from tqdm import tqdm
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from threading import Thread
import logging
import openpyxl

# Set up logging
logging.basicConfig(filename="linkedin_automation.log", level=logging.INFO,
                    format="%(asctime)s:%(levelname)s:%(message)s")

# Initialize variables
is_paused = False
is_stopped = False
contact_list = []
sent_requests = set()
file_path = "LinkedIn_Contacts.xlsx"
update_interval = 10  # Only update after every 10 new entries

# Analytics
total_connections_sent_lifetime = 0
total_connections_sent_this_run = 0
duplicates_found = 0

# Function to log in to LinkedIn
def login(driver, username, password):
    try:
        driver.get("https://www.linkedin.com/login")
        WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "username"))).send_keys(username)
        driver.find_element(By.ID, "password").send_keys(password)
        driver.find_element(By.ID, "password").send_keys(Keys.RETURN)
        WebDriverWait(driver, 10).until(EC.url_contains("feed"))
        logging.info("Logged in successfully.")
    except Exception as e:
        logging.error(f"Login failed: {e}")

# Function to start scraping profiles and send connection requests
def connect_with_message(driver, niches, country, custom_message):
    global is_paused, is_stopped, contact_list, sent_requests
    global total_connections_sent_this_run, duplicates_found

    niche_list = niches.split(",")  # Split niches by comma

    for niche in niche_list:
        search_query = f"{niche.strip()} {country}"
        driver.get(f"https://www.linkedin.com/search/results/people/?keywords={search_query}")
        WebDriverWait(driver, 10).until(EC.presence_of_all_elements_located((By.CLASS_NAME, 'entity-result__actions entity-result__divider')))
        logging.info(f"Searching for profiles in niche: {niche.strip()} for country: {country}")

        profiles = driver.find_elements(By.CLASS_NAME, 'entity-result__actions entity-result__divider')
        for profile in tqdm(profiles, desc=f"Sending Connection Requests for {niche.strip()}"):
            if is_stopped:
                save_to_excel()
                logging.info("Scraping stopped gracefully after completing current search.")
                return
            while is_paused:
                time.sleep(1)
                logging.info("Scraping paused. Waiting to resume...")

            try:
                profile_url = profile.find_element(By.TAG_NAME, 'a').get_attribute('href')
                
                if profile_url in sent_requests:
                    duplicates_found += 1
                    continue

                driver.get(profile_url)
                WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CLASS_NAME, 'text-heading-xlarge')))
                
                # Extracting profile details
                name = driver.find_element(By.CLASS_NAME, 'text-heading-xlarge').text
                location = driver.find_element(By.CLASS_NAME, 'text-body-small').text
                email, phone = "N/A", "N/A"

                if not any(contact['Name'] == name and contact['Country'] == location for contact in contact_list):
                    contact_list.append({
                        'Name': name,
                        'Country': location,
                        'Niche': niche.strip(),
                        'Email': email,
                        'Phone': phone
                    })
                    logging.info(f"Added new contact: {name}, {location}")
                    if len(contact_list) % update_interval == 0:
                        update_graphs()

                connect_button = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, "//button/span[contains(text(),'Connect')]/.."))
                )
                connect_button.click()
                time.sleep(1)

                # Add a note with the custom message
                add_note_button = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, "//button/span[contains(text(),'Add a note')]/.."))
                )
                add_note_button.click()
                time.sleep(1)

                message_box = WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CLASS_NAME, 'custom-message-input'))
                )
                message_box.send_keys(custom_message)
                time.sleep(1)

                send_button = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, "//button/span[contains(text(),'Send')]/.."))
                )
                send_button.click()
                time.sleep(3)

                sent_requests.add(profile_url)
                total_connections_sent_this_run += 1
                logging.info(f"Connection request sent to: {name}")

            except Exception as e:
                logging.error(f"Error during connection request: {e}")
                continue

    save_to_excel()

# Save contact list to Excel file, avoiding duplicate entries
def save_to_excel():
    global total_connections_sent_lifetime
    df = pd.DataFrame(contact_list)
    df.drop_duplicates(subset=['Name', 'Country', 'Niche'], inplace=True)
    df.to_excel(file_path, index=False)
    total_connections_sent_lifetime += total_connections_sent_this_run
    logging.info(f"Data saved to {file_path}")

# Function to start the scraping process in a new thread
def start_scraping():
    global is_paused, is_stopped, contact_list, sent_requests, total_connections_sent_this_run
    is_paused, is_stopped = False, False
    contact_list = []
    sent_requests = set()
    total_connections_sent_this_run = 0

    driver = webdriver.Chrome()
    login(driver, entry_username.get(), entry_password.get())
    connect_with_message(driver, entry_niche.get(), entry_country.get(), entry_message.get())
    driver.quit()

# Functions for GUI control buttons
def start():
    Thread(target=start_scraping).start()

def pause():
    global is_paused
    is_paused = not is_paused
    if is_paused:
        save_to_excel()
        logging.info("Scraping paused. Data saved.")

def stop():
    global is_stopped
    is_stopped = True
    save_to_excel()
    logging.info("Scraping stopped. Data saved.")

def download_data():
    save_to_excel()
    file_location = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
    if file_location:
        df = pd.read_excel(file_path)
        df.to_excel(file_location, index=False)
        messagebox.showinfo("Download Complete", f"Data has been downloaded to {file_location}")

# Update graphs with matplotlib
def update_graphs():
    df = pd.DataFrame(contact_list)
    country_counts = df['Country'].value_counts()
    niche_counts = df['Niche'].value_counts()

    country_ax.clear()
    niche_ax.clear()

    country_counts.plot(kind='bar', ax=country_ax, color="skyblue", title="Country-wise Connections")
    niche_counts.plot(kind='bar', ax=niche_ax, color="lightgreen", title="Niche-wise Connections")

    country_canvas.draw()
    niche_canvas.draw()

# GUI setup with tkinter
root = tk.Tk()
root.title("LinkedIn Connection Automation")

# Input fields
ttk.Label(root, text="LinkedIn Username/Email:").grid(row=0, column=0)
entry_username = ttk.Entry(root)
entry_username.grid(row=0, column=1)

ttk.Label(root, text="LinkedIn Password:").grid(row=1, column=0)
entry_password = ttk.Entry(root, show="*")
entry_password.grid(row=1, column=1)

ttk.Label(root, text="Niches (comma-separated):").grid(row=2, column=0)
entry_niche = ttk.Entry(root)
entry_niche.grid(row=2, column=1)

ttk.Label(root, text="Country:").grid(row=3, column=0)
entry_country = ttk.Entry(root)
entry_country.grid(row=3, column=1)

ttk.Label(root, text="Custom Message:").grid(row=4, column=0)
entry_message = ttk.Entry(root)
entry_message.grid(row=4, column=1)

# Display statistics
total_lifetime_label = ttk.Label(root, text=f"Total Connections Sent (Lifetime): {total_connections_sent_lifetime}")
total_lifetime_label.grid(row=5, column=0, columnspan=2)

total_run_label = ttk.Label(root, text=f"Total Connections Sent (This Run): {total_connections_sent_this_run}")
total_run_label.grid(row=6, column=0, columnspan=2)

duplicates_label = ttk.Label(root, text=f"Number of Duplicates Found: {duplicates_found}")
duplicates_label.grid(row=7, column=0, columnspan=2)

# Control buttons
start_button = ttk.Button(root, text="Start", command=start)
start_button.grid(row=8, column=0)

pause_button = ttk.Button(root, text="Pause/Resume", command=pause)
pause_button.grid(row=8, column=1)

stop_button = ttk.Button(root, text="Stop", command=stop)
stop_button.grid(row=8, column=2)

# Download button
download_button = ttk.Button(root, text="Download Data", command=download_data)
download_button.grid(row=9, column=1)

# Graph setup with matplotlib
fig, (country_ax, niche_ax) = plt.subplots(1, 2, figsize=(10, 4))
country_canvas = FigureCanvasTkAgg(fig, master=root)
country_canvas.get_tk_widget().grid(row=10, column=0, columnspan=3)
niche_canvas = FigureCanvasTkAgg(fig, master=root)
niche_canvas.get_tk_widget().grid(row=11, column=0, columnspan=3)

root.mainloop()
