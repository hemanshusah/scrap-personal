# gui.py

class GUI:
    def __init__(self, scraper: 'EnhancedScraper'):
        self.scraper = scraper
        self.setup_gui()
        
    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("Enhanced Company Information Scraper")
        self.root.geometry("800x600")
        
        # Apply modern styling
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("Custom.TButton", padding=10, font=('Helvetica', 10))
        
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.setup_input_section(main_frame)
        self.setup_progress_section(main_frame)
        self.setup_control_section(main_frame)
        self.setup_results_section(main_frame)
        self.setup_status_bar(main_frame)
        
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
            command=self.browse_file,
            style="Custom.TButton"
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
        
        # Stats frame
        stats_frame = ttk.Frame(progress_frame)
        stats_frame.grid(row=1, column=0, columnspan=2, pady=5)
        
        self.stats_vars = {
            'Processed': tk.StringVar(value="0/0"),
            'Success Rate': tk.StringVar(value="0%"),
            'Time Remaining': tk.StringVar(value="--:--"),
            'Speed': tk.StringVar(value="0/min")
        }
        
        for i, (label, var) in enumerate(self.stats_vars.items()):
            ttk.Label(stats_frame, text=f"{label}:").grid(row=0, column=i*2, padx=5)
            ttk.Label(stats_frame, textvariable=var).grid(row=0, column=i*2+1, padx=5)
    
    def setup_control_section(self, parent):
        control_frame = ttk.LabelFrame(parent, text="Controls", padding="5")
        control_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        self.start_button = ttk.Button(
            control_frame,
            text="Start",
            command=self.start_scraping,
            style="Custom.TButton"
        )
        self.start_button.grid(row=0, column=0, padx=5, pady=5)
        
        self.pause_button = ttk.Button(
            control_frame,
            text="Pause",
            command=self.toggle_pause,
            state=tk.DISABLED,
            style="Custom.TButton"
        )
        self.pause_button.grid(row=0, column=1, padx=5, pady=5)
        
        self.stop_button = ttk.Button(
            control_frame,
            text="Stop",
            command=self.stop_scraping,
            state=tk.DISABLED,
            style="Custom.TButton"
        )
        self.stop_button.grid(row=0, column=2, padx=5, pady=5)
        
        self.export_button = ttk.Button(
            control_frame,
            text="Export Results",
            command=self.export_results,
            state=tk.DISABLED,
            style="Custom.TButton"
        )
        self.export_button.grid(row=0, column=3, padx=5, pady=5)
        
        self.settings_button = ttk.Button(
            control_frame,
            text="Settings",
            command=self.show_settings,
            style="Custom.TButton"
        )
        self.settings_button.grid(row=0, column=4, padx=5, pady=5)

    def setup_results_section(self, parent):
        results_frame = ttk.LabelFrame(parent, text="Results", padding="5")
        results_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        # Create treeview
        columns = ('Company', 'Email', 'Phone', 'Website', 'Status')
        self.results_tree = ttk.Treeview(
            results_frame,
            columns=columns,
            show='headings',
            height=10
        )
        
        # Configure columns
        for col in columns:
            self.results_tree.heading(col, text=col, command=lambda c=col: self.sort_results(c))
            self.results_tree.column(col, width=100)
        
        # Add scrollbars
        y_scroll = ttk.Scrollbar(results_frame, orient=tk.VERTICAL, command=self.results_tree.yview)
        x_scroll = ttk.Scrollbar(results_frame, orient=tk.HORIZONTAL, command=self.results_tree.xview)
        self.results_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        
        self.results_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        y_scroll.grid(row=0, column=1, sticky=(tk.N, tk.S))
        x_scroll.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        # Filter
        filter_frame = ttk.Frame(results_frame)
        filter_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(filter_frame, text="Filter:").grid(row=0, column=0, padx=5)
        self.filter_var = tk.StringVar()
        self.filter_var.trace('w', self.apply_filter)
        ttk.Entry(filter_frame, textvariable=self.filter_var).grid(row=0, column=1, sticky=tk.W)

    def setup_status_bar(self, parent):
        status_frame = ttk.Frame(parent, relief=tk.SUNKEN, padding="2")
        status_frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E))
        
        self.status_vars = {
            'status': tk.StringVar(value="Ready"),
            'memory': tk.StringVar(value="Memory: 0 MB"),
            'threads': tk.StringVar(value="Threads: 0")
        }
        
        for i, var in enumerate(self.status_vars.values()):
            ttk.Label(
                status_frame,
                textvariable=var,
                relief=tk.SUNKEN,
                padding="2"
            ).grid(row=0, column=i, sticky=(tk.W, tk.E))
            status_frame.columnconfigure(i, weight=1)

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

    def start_scraping(self):
        if not self.validate_input():
            return
            
        self.scraper.start()
        self.update_button_states(running=True)
        self.status_vars['status'].set("Running...")
        
        # Start scraping in a separate thread
        threading.Thread(target=self.run_scraping, daemon=True).start()

    def run_scraping(self):
        try:
            companies = self.load_companies()
            asyncio.run(self.scraper.process_companies(companies))
            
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
            
            # Assume first column contains company names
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
        self.status_vars['status'].set("Stopped")

    def export_results(self):
        if not self.scraper.results_cache:
            messagebox.showwarning("Warning", "No results to export!")
            return
        
        export_manager = ExportManager(self.scraper.results_cache)
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            export_dir = export_manager.export_all_formats(timestamp)
            messagebox.showinfo("Success", f"Results exported to {export_dir}")
        except Exception as e:
            self.handle_error(f"Export error: {str(e)}")

    def update_button_states(self, running: bool):
        self.start_button.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.pause_button.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.stop_button.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.export_button.configure(
            state=tk.NORMAL if self.scraper.results_cache else tk.DISABLED
        )
        self.settings_button.configure(state=tk.DISABLED if running else tk.NORMAL)

    def handle_error(self, error_message: str):
        logging.error(error_message)
        self.status_vars['status'].set("Error")
        messagebox.showerror("Error", error_message)

    def on_scraping_complete(self):
        self.update_button_states(running=False)
        self.status_vars['status'].set("Completed")
        messagebox.showinfo("Success", "Scraping completed successfully!")

    def validate_input(self) -> bool:
        if not self.file_path.get():
            messagebox.showerror("Error", "Please select an input file!")
            return False
            
        if not os.path.exists(self.file_path.get()):
            messagebox.showerror("Error", "Input file does not exist!")
            return False
            
        return True

# Main execution
if __name__ == "__main__":
    try:
        # Set up logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler("scraper.log"),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        # Set up asyncio loop with exception handler
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Create and run scraper
        scraper = EnhancedScraper()
        gui = GUI(scraper)
        gui.root.mainloop()
        
    except Exception as e:
        logging.critical(f"Fatal error: {str(e)}")
        sys.exit(1)
    finally:
        loop.close()