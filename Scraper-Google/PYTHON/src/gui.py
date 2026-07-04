import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import asyncio
import logging
import os
import sys
import pandas as pd
from datetime import datetime
from typing import List, Optional, Dict
from .scraper import EnhancedScraper

class GUI:
    def __init__(self, scraper: EnhancedScraper):
        self.scraper = scraper
        self.setup_gui()
        
    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("Company Information Scraper")
        self.root.geometry("800x600")
        
        # Apply styling
        style = ttk.Style()
        style.theme_use('clam')
        
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.setup_input_section(main_frame)
        self.setup_progress_section(main_frame)
        self.setup_control_section(main_frame)
        self.setup_results_section(main_frame)
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
    
    def setup_input_section(self, parent):
        input_frame = ttk.LabelFrame(parent, text="Input", padding="5")
        input_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        # File input
        ttk.Label(input_frame, text="Input File:").grid(row=0, column=0, padx=5, pady=5)
        self.file_path = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.file_path, width=50).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(
            input_frame,
            text="Browse",
            command=self.browse_file
        ).grid(row=0, column=2, padx=5, pady=5)
        
        # File format selection
        ttk.Label(input_frame, text="File Format:").grid(row=1, column=0, padx=5, pady=5)
        self.file_format = tk.StringVar(value="xlsx")
        formats = ttk.Frame(input_frame)
        formats.grid(row=1, column=1, columnspan=2, sticky=tk.W)
        
        for i, fmt in enumerate(['xlsx', 'csv', 'txt']):
            ttk.Radiobutton(
                formats,
                text=fmt.upper(),
                variable=self.file_format,
                value=fmt
            ).grid(row=0, column=i, padx=10)
    
    def setup_progress_section(self, parent):
        progress_frame = ttk.LabelFrame(parent, text="Progress", padding="5")
        progress_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(progress_frame, text="Overall Progress:").grid(row=0, column=0, padx=5, pady=5)
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            length=300,
            mode='determinate'
        )
        self.progress_bar.grid(row=0, column=1, padx=5, pady=5)
    
    def setup_control_section(self, parent):
        control_frame = ttk.LabelFrame(parent, text="Controls", padding="5")
        control_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        self.start_button = ttk.Button(
            control_frame,
            text="Start",
            command=self.start_scraping
        )
        self.start_button.grid(row=0, column=0, padx=5, pady=5)
        
        self.pause_button = ttk.Button(
            control_frame,
            text="Pause",
            command=self.toggle_pause,
            state=tk.DISABLED
        )
        self.pause_button.grid(row=0, column=1, padx=5, pady=5)
        
        self.stop_button = ttk.Button(
            control_frame,
            text="Stop",
            command=self.stop_scraping,
            state=tk.DISABLED
        )
        self.stop_button.grid(row=0, column=2, padx=5, pady=5)
        
        self.export_button = ttk.Button(
            control_frame,
            text="Export Results",
            command=self.export_results,
            state=tk.DISABLED
        )
        self.export_button.grid(row=0, column=3, padx=5, pady=5)
    
    def setup_results_section(self, parent):
        results_frame = ttk.LabelFrame(parent, text="Results", padding="5")
        results_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        # Create treeview
        columns = ('Company', 'Email', 'Phone', 'Website')
        self.results_tree = ttk.Treeview(
            results_frame,
            columns=columns,
            show='headings',
            height=10
        )
        
        # Configure columns
        for col in columns:
            self.results_tree.heading(col, text=col)
            self.results_tree.column(col, width=150)
        
        # Add scrollbars
        y_scroll = ttk.Scrollbar(results_frame, orient=tk.VERTICAL, command=self.results_tree.yview)
        x_scroll = ttk.Scrollbar(results_frame, orient=tk.HORIZONTAL, command=self.results_tree.xview)
        self.results_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        
        self.results_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        y_scroll.grid(row=0, column=1, sticky=(tk.N, tk.S))
        x_scroll.grid(row=1, column=0, sticky=(tk.W, tk.E))

    def browse_file(self):
        filetypes = [
            ('Excel files', '*.xlsx'),
            ('CSV files', '*.csv'),
            ('Text files', '*.txt'),
            ('All files', '*.*')
        ]
        
        filename = filedialog.askopenfilename(
            title="Select Input File",
            filetypes=filetypes
        )
        
        if filename:
            self.file_path.set(filename)

    def update_progress(self, value):
        self.progress_var.set(value)
        self.root.update_idletasks()

    def start_scraping(self):
        if not self.validate_input():
            return
            
        self.scraper.start()
        self.update_button_states(running=True)
        
        # Start scraping in a separate thread
        threading.Thread(target=self.run_scraping, daemon=True).start()

    def run_scraping(self):
        try:
            companies = self.load_companies()
            asyncio.run(self.scraper.process_companies(
                companies, 
                progress_callback=lambda p: self.root.after(0, self.update_progress, p)
            ))
            
            if self.scraper.is_running:
                self.root.after(0, self.on_scraping_complete)
                
        except Exception as e:
            self.root.after(0, lambda: self.handle_error(f"Scraping error: {str(e)}"))

    def load_companies(self) -> List[str]:
        file_path = self.file_path.get()
        file_format = self.file_format.get()
        
        try:
            if file_format == 'xlsx':
                df = pd.read_excel(file_path)
            elif file_format == 'csv':
                df = pd.read_csv(file_path)
            else:  # txt
                with open(file_path, 'r') as f:
                    return [line.strip() for line in f if line.strip()]
            
            return df.iloc[:, 0].tolist()
            
        except Exception as e:
            raise Exception(f"Error loading companies: {str(e)}")

    def toggle_pause(self):
        if self.scraper.is_paused:
            self.scraper.resume()
            self.pause_button.configure(text="Pause")
        else:
            self.scraper.pause()
            self.pause_button.configure(text="Resume")

    def stop_scraping(self):
        self.scraper.stop()
        self.update_button_states(running=False)

    def export_results(self):
        if not self.scraper.results_cache:
            messagebox.showwarning("Warning", "No results to export!")
            return
        
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx")]
            )
            
            if filename:
                self.export_to_excel(filename)
                messagebox.showinfo("Success", f"Results exported to {filename}")
        except Exception as e:
            self.handle_error(f"Export error: {str(e)}")

    def export_to_excel(self, filename: str):
        data = []
        for info in self.scraper.results_cache.values():
            data.append({
                'Company': info.company_name,
                'Email': '; '.join(info.emails),
                'Phone': '; '.join(info.phones),
                'Website': info.website or ''
            })
        
        pd.DataFrame(data).to_excel(filename, index=False)

    def update_button_states(self, running: bool):
        self.start_button.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.pause_button.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.stop_button.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.export_button.configure(
            state=tk.NORMAL if self.scraper.results_cache else tk.DISABLED
        )

    def handle_error(self, error_message: str):
        logging.error(error_message)
        messagebox.showerror("Error", error_message)

    def on_scraping_complete(self):
        self.update_button_states(running=False)
        messagebox.showinfo("Success", "Scraping completed successfully!")

    def validate_input(self) -> bool:
        if not self.file_path.get():
            messagebox.showerror("Error", "Please select an input file!")
            return False
            
        if not os.path.exists(self.file_path.get()):
            messagebox.showerror("Error", "Input file does not exist!")
            return False
            
        return True

    def update_results_tree(self):
        self.results_tree.delete(*self.results_tree.get_children())
        
        for info in self.scraper.results_cache.values():
            self.results_tree.insert('', 'end', values=(
                info.company_name,
                '; '.join(info.emails),
                '; '.join(info.phones),
                info.website or ''
            ))