from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

# Initialize the driver
driver = webdriver.Chrome()  # Make sure to specify the correct path if necessary
driver.get("https://www.linkedin.com")  # Log in to LinkedIn if not done automatically

# Log in process (fill in your own login details)
username = driver.find_element(By.ID, "session_key")
username.send_keys("your_username")
password = driver.find_element(By.ID, "session_password")
password.send_keys("your_password")
password.send_keys(Keys.RETURN)

# Wait for LinkedIn to load fully
time.sleep(3)

# Go to the profile page (replace 'profile_url' with the actual LinkedIn profile URL you want to connect with)
driver.get("profile_url")

# Wait for the "More" button to be visible and click it
wait = WebDriverWait(driver, 10)
more_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(@aria-label, 'More actions')]")))
more_button.click()

# Wait for the "Connect" option to appear within the dropdown and click it
connect_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//span[text()='Connect']")))
connect_button.click()

# Confirm the connection request
time.sleep(2)  # Brief wait in case of a confirmation dialog
try:
    send_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[@aria-label='Send now']")))
    send_button.click()
except:
    # Handle cases where no confirmation dialog appears
    print("No confirmation needed")

print("Connection request sent!")
driver.quit()
