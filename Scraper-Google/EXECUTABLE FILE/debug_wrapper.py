# debug_wrapper.py
import sys
import os
import traceback
import tkinter as tk
from tkinter import messagebox

def show_error_and_exit(error_msg):
    """Show error in a GUI window before exiting"""
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Startup Error", f"Error starting application:\n\n{error_msg}")
    root.destroy()
    sys.exit(1)

def main():
    try:
        # Set up error logging to a file
        if getattr(sys, 'frozen', False):
            base_path = os.path.dirname(sys._MEIPASS)
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))
            
        log_dir = os.path.join(base_path, "scraper_logs")
        os.makedirs(log_dir, exist_ok=True)
        
        error_log = os.path.join(log_dir, "startup_error.log")
        stdout_log = os.path.join(log_dir, "stdout.log")
        stderr_log = os.path.join(log_dir, "stderr.log")
        
        # Redirect stdout and stderr
        sys.stdout = open(stdout_log, "w")
        sys.stderr = open(stderr_log, "w")
        
        print("Starting application...")
        
        # Import the actual application
        from company_scraper import CompanyInfoScraper
        print("Successfully imported CompanyInfoScraper")
        
        # Initialize and run
        app = CompanyInfoScraper()
        print("CompanyInfoScraper initialized")
        app.run()
        
    except Exception as e:
        error_msg = f"Error: {str(e)}\n\nTraceback:\n{traceback.format_exc()}"
        with open(error_log, "w") as f:
            f.write(error_msg)
        show_error_and_exit(error_msg)

if __name__ == "__main__":
    main()