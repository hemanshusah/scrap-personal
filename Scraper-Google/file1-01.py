import pandas as pd
import aiohttp
import asyncio
from bs4 import BeautifulSoup
import re
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import sqlite3
import logging
import os
from datetime import datetime
import sys
import subprocess
from urllib.parse import urlparse, urljoin
from fake_useragent import UserAgent
import json
from concurrent.futures import ThreadPoolExecutor
import aiofiles
from collections import defaultdict
import hashlib
from typing import Set, Dict, List, Optional, Tuple
import numpy as np
from dataclasses import dataclass, asdict
import xlsxwriter
from functools import lru_cache
import signal
from aiohttp_retry import RetryClient, ExponentialRetry
import tldextract

import pandas as pd
import aiohttp
import asyncio
from bs4 import BeautifulSoup
import re
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import sqlite3
import logging
import os
from datetime import datetime
import sys
from urllib.parse import urlparse
from fake_useragent import UserAgent
import json
from concurrent.futures import ThreadPoolExecutor
import hashlib
from typing import Set, Dict, List, Optional, Tuple
import tldextract
from dataclasses import dataclass
import signal

@dataclass
class ContactInfo:
    company_name: str
    emails: Set[str] = None
    phones: Set[str] = None
    website: Optional[str] = None
    social_links: Dict[str, str] = None
    
    def __post_init__(self):
        self.emails = set() if self.emails is None else self.emails
        self.phones = set() if self.phones is None else self.phones
        self.social_links = {} if self.social_links is None else self.social_links
        
    def merge(self, other: 'ContactInfo') -> None:
        """Merge another ContactInfo object into this one, removing duplicates"""
        self.emails.update(other.emails)
        self.phones.update(other.phones)
        self.website = other.website if other.website else self.website
        self.social_links.update(other.social_links)

import pandas as pd
import aiohttp
import asyncio
from bs4 import BeautifulSoup
import re
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import sqlite3
import logging
import os
from datetime import datetime
import sys
from urllib.parse import urlparse
from fake_useragent import UserAgent
import json
from concurrent.futures import ThreadPoolExecutor
import hashlib
from typing import Set, Dict, List, Optional, Tuple
import tldextract
from dataclasses import dataclass
import signal

class EnhancedDatabase:
    """Database management class with enhanced features"""
    
    def __init__(self, db_path: str):
        """Initialize database with the given path"""
        self.db_path = db_path
        self.setup_database()
        
    def setup_database(self):
        """Initialize SQLite database with optimized schema and indexes"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            # Enable WAL mode for better concurrent access
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA synchronous=NORMAL')
            
            # Create tables with appropriate indexes
            conn.executescript('''
                CREATE TABLE IF NOT EXISTS company_cache (
                    company_id TEXT PRIMARY KEY,
                    company_name TEXT NOT NULL,
                    email_hash TEXT,
                    phone_hash TEXT,
                    website TEXT,
                    social_links TEXT,
                    last_updated TIMESTAMP,
                    source TEXT,
                    confidence_score REAL
                );
                
                CREATE INDEX IF NOT EXISTS idx_company_name 
                ON company_cache(company_name);
                
                CREATE INDEX IF NOT EXISTS idx_last_updated 
                ON company_cache(last_updated);
                
                CREATE TABLE IF NOT EXISTS domain_stats (
                    domain TEXT PRIMARY KEY,
                    success_count INTEGER DEFAULT 0,
                    failure_count INTEGER DEFAULT 0,
                    average_response_time REAL DEFAULT 0,
                    last_accessed TIMESTAMP,
                    blacklisted BOOLEAN DEFAULT 0,
                    blacklist_reason TEXT
                );
            ''')
    
    def get_cached_company(self, company_name: str) -> Optional[Dict]:
        """Retrieve cached company information"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT * FROM company_cache 
                WHERE company_name = ? 
                AND last_updated > datetime('now', '-30 day')
                """,
                (company_name,)
            )
            result = cursor.fetchone()
            
            if result:
                return {
                    'company_id': result[0],
                    'company_name': result[1],
                    'emails': set(result[2].split(';')) if result[2] else set(),
                    'phones': set(result[3].split(';')) if result[3] else set(),
                    'website': result[4],
                    'social_links': json.loads(result[5]) if result[5] else {},
                    'last_updated': result[6],
                    'source': result[7],
                    'confidence_score': result[8]
                }
        return None
    
    def cache_company(self, company_info: Dict) -> None:
        """Cache company information to database"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO company_cache (
                    company_id, company_name, email_hash, phone_hash,
                    website, social_links, last_updated, source, confidence_score
                ) VALUES (?, ?, ?, ?, ?, ?, datetime('now'), ?, ?)
                """,
                (
                    hashlib.md5(company_info['company_name'].encode()).hexdigest(),
                    company_info['company_name'],
                    ';'.join(company_info.get('emails', [])),
                    ';'.join(company_info.get('phones', [])),
                    company_info.get('website'),
                    json.dumps(company_info.get('social_links', {})),
                    company_info.get('source', 'web_scraping'),
                    company_info.get('confidence_score', 1.0)
                )
            )
    
    def update_domain_stats(self, domain: str, success: bool, response_time: float) -> None:
        """Update domain statistics"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO domain_stats (
                    domain, 
                    success_count, 
                    failure_count, 
                    average_response_time, 
                    last_accessed
                ) VALUES (?, ?, ?, ?, datetime('now'))
                ON CONFLICT(domain) DO UPDATE SET
                    success_count = success_count + CASE WHEN ? THEN 1 ELSE 0 END,
                    failure_count = failure_count + CASE WHEN ? THEN 1 ELSE 0 END,
                    average_response_time = (average_response_time + ?) / 2,
                    last_accessed = datetime('now')
                """,
                (domain, 
                 1 if success else 0, 
                 0 if success else 1, 
                 response_time,
                 success,
                 not success,
                 response_time)
            )
    
    def get_domain_stats(self, domain: str) -> Optional[Dict]:
        """Get domain statistics"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT * FROM domain_stats WHERE domain = ?",
                (domain,)
            )
            result = cursor.fetchone()
            
            if result:
                return {
                    'domain': result[0],
                    'success_count': result[1],
                    'failure_count': result[2],
                    'average_response_time': result[3],
                    'last_accessed': result[4],
                    'blacklisted': bool(result[5]),
                    'blacklist_reason': result[6]
                }
        return None

class EnhancedScraper:
    def __init__(self):
        # Initialize logging first
        self.setup_logging()
        # Initialize database
        self.db = EnhancedDatabase("scraper_data/cache.db")
        # Initialize rate limiter
        self.rate_limiter = RateLimiter({
            'google.com': 2.0,
            'linkedin.com': 3.0,
            'default': 1.0
        })
        # Initialize other attributes
        self.session_pool = {}
        self.results_cache = {}
        self.user_agent = UserAgent(fallback='random')
        
        # Configuration settings
        self.config = {
            'max_threads': 10,
            'batch_size': 20,
            'retry_attempts': 3,
            'timeout': 30,
            'cache_duration': 86400 * 30,  # 30 days
            'min_confidence_score': 0.7
        }

    def setup_logging(self):
        """Initialize logging configuration"""
        log_dir = "scraper_logs"
        os.makedirs(log_dir, exist_ok=True)

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(os.path.join(log_dir, "scraper.log")),
                logging.StreamHandler(sys.stdout)
            ]
        )

        error_handler = logging.FileHandler(os.path.join(log_dir, "error.log"))
        error_handler.setLevel(logging.ERROR)
        error_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        error_handler.setFormatter(error_formatter)
        logging.getLogger().addHandler(error_handler)

        logging.info("Logging system initialized")

    async def run(self):
        """Main application entry point"""
        try:
            # Initialize GUI
            self.gui = GUI(self)
            self.gui.root.mainloop()
        except Exception as e:
            logging.critical(f"Application error: {str(e)}")
            raise
        finally:
            await self.cleanup()

    async def cleanup(self):
        """Cleanup resources"""
        try:
            for session in self.session_pool.values():
                if not session.closed:
                    await session.close()
            
            if hasattr(self, 'db'):
                self.db = None
            
            logging.info("Cleanup completed successfully")
        except Exception as e:
            logging.error(f"Error during cleanup: {str(e)}")

class RateLimiter:
    def __init__(self, limits: Dict[str, float]):
        self.limits = limits
        self.last_request_time = defaultdict(float)
        
    async def acquire(self, domain: str):
        current_time = time.time()
        wait_time = self.limits.get(domain, self.limits['default'])
        time_passed = current_time - self.last_request_time[domain]
        
        if time_passed < wait_time:
            await asyncio.sleep(wait_time - time_passed)
        
        self.last_request_time[domain] = time.time()

if __name__ == "__main__":
    try:
        # Create new event loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Create and run scraper
        scraper = EnhancedScraper()
        loop.run_until_complete(scraper.run())
    except Exception as e:
        logging.critical(f"Fatal error: {str(e)}")
        sys.exit(1)
    finally:
        loop.close()

class RateLimiter:
    def __init__(self, limits: Dict[str, float]):
        self.limits = limits
        self.last_request_time: Dict[str, float] = defaultdict(float)
        self.domain_counters: Dict[str, int] = defaultdict(int)
        
    async def acquire(self, domain: str):
        """Implement token bucket algorithm for rate limiting"""
        current_time = time.time()
        time_passed = current_time - self.last_request_time.get(domain, 0)
        
        if domain in self.limits and time_passed < self.limits[domain]:
            await asyncio.sleep(self.limits[domain] - time_passed)
        
        self.last_request_time[domain] = time.time()
        self.domain_counters[domain] += 1

class EnhancedScraper:
    def __init__(self):
        self.setup_logging()
        self.db = EnhancedDatabase("scraper_data/cache.db")
        self.rate_limiter = RateLimiter({
            'google.com': 2.0,
            'linkedin.com': 3.0,
            'default': 1.0
        })
        self.session_pool = {}
        self.results_cache = {}
        self.user_agent = UserAgent(fallback='random')
        self.setup_gui()
        
        # Enhanced configuration
        self.config = {
            'max_threads': 10,
            'batch_size': 20,
            'retry_attempts': 3,
            'timeout': 30,
            'cache_duration': 86400 * 30,  # 30 days
            'min_confidence_score': 0.7
        }
    
    async def create_session(self) -> aiohttp.ClientSession:
        """Create an aiohttp session with retry capability"""
        retry_options = ExponentialRetry(attempts=self.config['retry_attempts'])
        timeout = aiohttp.ClientTimeout(total=self.config['timeout'])
        
        return RetryClient(
            client_session=aiohttp.ClientSession(
                timeout=timeout,
                headers={'User-Agent': self.user_agent.random}
            ),
            retry_options=retry_options
        )
    
    @lru_cache(maxsize=1000)
    def normalize_company_name(self, name: str) -> str:
        """Normalize company name for better matching"""
        normalized = re.sub(r'[^\w\s]', '', name.lower())
        normalized = re.sub(r'\s+', ' ', normalized).strip()
        return normalized
    
    async def get_company_info(self, company_name: str) -> Optional[ContactInfo]:
        """Enhanced company information retrieval with parallel processing"""
        normalized_name = self.normalize_company_name(company_name)
        cached_info = await self.get_cached_info(normalized_name)
        
        if cached_info:
            return cached_info
        
        contact_info = ContactInfo(company_name=company_name)
        
        async with await self.create_session() as session:
            tasks = [
                self.search_business_directories(session, normalized_name),
                self.search_company_website(session, normalized_name),
                self.search_social_media(session, normalized_name),
                self.search_google(session, normalized_name)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, ContactInfo):
                    contact_info.merge(result)
        
        # Validate and clean data
        contact_info.emails = self.clean_emails(contact_info.emails)
        contact_info.phones = self.clean_phones(contact_info.phones)
        
        # Cache results
        await self.cache_results(normalized_name, contact_info)
        
        return contact_info
    
    async def search_business_directories(self, session, company_name: str) -> ContactInfo:
        """Enhanced business directory search with parallel processing"""
        directories = [
            f"https://www.zaubacorp.com/company/{company_name}",
            f"https://www.companieshouse.gov.uk/search?q={company_name}",
            f"https://opencorporates.com/companies?q={company_name}",
            f"https://www.dnb.com/business-directory/company-search.html?term={company_name}"
        ]
        
        contact_info = ContactInfo(company_name=company_name)
        
        async def fetch_directory(url: str) -> Optional[str]:
            try:
                domain = tldextract.extract(url).domain
                await self.rate_limiter.acquire(domain)
                
                async with session.get(url) as response:
                    if response.status == 200:
                        return await response.text()
            except Exception as e:
                logging.error(f"Error fetching directory {url}: {str(e)}")
                return None
        
        tasks = [fetch_directory(url) for url in directories]
        responses = await asyncio.gather(*tasks)
        
        for html_content in responses:
            if html_content:
                soup = BeautifulSoup(html_content, 'html.parser')
                self.extract_contact_info(soup, contact_info)
        
        return contact_info
    
    def clean_emails(self, emails: Set[str]) -> Set[str]:
        """Enhanced email cleaning and validation"""
        cleaned = set()
        for email in emails:
            email = email.lower().strip()
            if re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
                # Additional validation checks
                domain = email.split('@')[1]
                if (
                    len(email) <= 254 and
                    all(len(part) <= 64 for part in email.split('@')) and
                    '.' in domain and
                    not any(c in domain for c in ['..', '--'])
                ):
                    cleaned.add(email)
        return cleaned
    
    def clean_phones(self, phones: Set[str]) -> Set[str]:
        """Enhanced phone number cleaning and validation"""
        cleaned = set()
        for phone in phones:
            # Remove all non-digit characters
            digits = re.sub(r'\D', '', phone)
            
            # Check for valid length and pattern
            if 8 <= len(digits) <= 15:
                # Format number consistently
                if len(digits) == 10:
                    formatted = f"+1-{digits[:3]}-{digits[3:6]}-{digits[6:]}"
                else:
                    formatted = f"+{digits}"
                cleaned.add(formatted)
        return cleaned
    
    def extract_contact_info(self, soup: BeautifulSoup, contact_info: ContactInfo) -> None:
        """Enhanced contact information extraction"""
        # Extract emails with advanced patterns
        email_patterns = [
            r'[\w\.-]+@[\w\.-]+\.\w+',
            r'[\w\.-]+\s*(?:@|\[at\]|\(at\))\s*[\w\.-]+\.\w+',
            r'mailto:[\w\.-]+@[\w\.-]+\.\w+'
        ]
        
        text_content = soup.get_text()
        
        # Extract emails
        for pattern in email_patterns:
            emails = re.findall(pattern, text_content, re.IGNORECASE)
            contact_info.emails.update(self.clean_emails(set(emails)))
        
        # Extract phone numbers
        phone_patterns = [
            r'\+?\d{1,4}[-.\s]?\(?\d{1,4}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}',
            r'\(\d{3}\)\s*\d{3}[-.\s]?\d{4}',
            r'\d{3}[-.\s]?\d{3}[-.\s]?\d{4}'
        ]
        
        for pattern in phone_patterns:
            phones = re.findall(pattern, text_content)
            contact_info.phones.update(self.clean_phones(set(phones)))
        
        # Extract social media links
        social_patterns = {
            'linkedin': r'linkedin\.com/(?:company|in)/[\w-]+',
            'twitter': r'twitter\.com/[\w-]+',
            'facebook': r'facebook\.com/[\w-.]+'
        }
        
        for platform, pattern in social_patterns.items():
            links = re.findall(pattern, str(soup))
            if links:
                contact_info.social_links[platform] = f"https://{links[0]}"
    
    async def process_companies(self, companies: List[str]) -> None:
        """Process companies in optimized batches"""
        total_companies = len(companies)
        processed = 0
        
        async def process_batch(batch: List[str]):
            tasks = [self.get_company_info(company) for company in batch]
            return await asyncio.gather(*tasks)
        
        for i in range(0, total_companies, self.config['batch_size']):
            batch = companies[i:i + self.config['batch_size']]
            results = await process_batch(batch)
            
            for result in results:
                if result:
                    self.results_cache[result.company_name] = result
            
            processed += len(batch)
            self.update_progress(processed / total_companies * 100)
    
    def export_results(self, format_type: str = 'all') -> None:
        """Enhanced export functionality with multiple formats"""
        if not self.results_cache:
            messagebox.showwarning("Warning", "No results to export!")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        export_dir = f"exports/export_{timestamp}"
        os.makedirs(export_dir, exist_ok=True)
        
        # Convert results to DataFrame
        rows = []
        for info in self.results_cache.values():
            base_row = {
                'Company Name': info.company_name,
                'Website': info.website or '',
                'Social Links': json.dumps(info.social_links) if info.social_links else ''
            }
            
            # Create separate rows for each email/phone combination
            emails = info.emails if info.emails else ['']
            phones = info.phones if info.phones else ['']
            
            for email in emails:
                for phone in phones:
                    row = base_row.copy()
                    row['Email'] = email
                    row['Phone'] = phone
                    rows.append(row)
        
        df = pd.DataFrame(rows)
        
        # Export in requested format(s)
        if format_type in ['all', 'excel']:
            self.export_excel(df, f"{export_dir}/results_{timestamp}.xlsx")
        if format_type in ['all', 'csv']:
            self.export_csv(df, f"{export_dir}/results_{timestamp}.csv")
        if format_type in ['all', 'json']:
            self.export_json(df, f"{export_dir}/results_{timestamp}.json")
        
        messagebox.showinfo("Success", f"Results exported to {export_dir}")
    
    def run(self):
        """Start the application with enhanced error handling"""
        try:
            signal.signal(signal.SIGINT, self.cleanup)
            self.root.protocol("WM_DELETE_WINDOW", self.cleanup)
            self.root.mainloop()
        except Exception as e:
            logging.error(f"Application error: {str(e)}")
            self.cleanup()
        finally:
            self.cleanup()
    
    def cleanup(self, *args):
        """Clean up resources"""
        try:
            # Close database connections
            self.db = None
            
            # Close any remaining sessions
            for session in self.session_pool.values():
                if not session.closed:
                    asyncio.run(session.close())
            
            # Save any unsaved results
            if self.results_cache:
                self.export_results()
            
            # Close GUI
            if hasattr(self, 'root'):
                self.root.destroy()
            
        except Exception as e:
            logging.error(f"Error during cleanup: {str(e)}")
        finally:
            sys.exit(0)

if __name__ == "__main__":
    try:
        scraper = EnhancedScraper()
        asyncio.run(scraper.run())
    except Exception as e:
        logging.critical(f"Fatal error: {str(e)}")
        sys.exit(1)

class GUI:
    def __init__(self, scraper: EnhancedScraper):
        self.scraper = scraper
        self.setup_gui()
        
    def setup_gui(self):
        """Enhanced GUI setup with modern styling and additional features"""
        self.root = tk.Tk()
        self.root.title("Enhanced Company Information Scraper")
        self.root.geometry("800x600")
        
        # Apply modern styling
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure custom styles
        style.configure(
            "Custom.TButton",
            padding=10,
            font=('Helvetica', 10)
        )
        
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Input section
        self.setup_input_section(main_frame)
        
        # Progress section
        self.setup_progress_section(main_frame)
        
        # Control section
        self.setup_control_section(main_frame)
        
        # Results section
        self.setup_results_section(main_frame)
        
        # Status bar
        self.setup_status_bar(main_frame)
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
    def setup_input_section(self, parent):
        """Setup enhanced input section with file handling"""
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
        """Setup enhanced progress tracking"""
        progress_frame = ttk.LabelFrame(parent, text="Progress", padding="5")
        progress_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        # Overall progress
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
        """Setup enhanced control section with additional features"""
        control_frame = ttk.LabelFrame(parent, text="Controls", padding="5")
        control_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        # Control buttons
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
        
        # Settings button
        self.settings_button = ttk.Button(
            control_frame,
            text="Settings",
            command=self.show_settings,
            style="Custom.TButton"
        )
        self.settings_button.grid(row=0, column=4, padx=5, pady=5)
    
    def setup_results_section(self, parent):
        """Setup enhanced results display with filtering and sorting"""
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
        
        # Grid layout
        self.results_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        y_scroll.grid(row=0, column=1, sticky=(tk.N, tk.S))
        x_scroll.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        # Search/filter frame
        filter_frame = ttk.Frame(results_frame)
        filter_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(filter_frame, text="Filter:").grid(row=0, column=0, padx=5)
        self.filter_var = tk.StringVar()
        self.filter_var.trace('w', self.apply_filter)
        ttk.Entry(filter_frame, textvariable=self.filter_var).grid(row=0, column=1, sticky=tk.W)
        
    def setup_status_bar(self, parent):
        """Setup enhanced status bar with multiple information panels"""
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
    
    async def start_scraping(self):
        """Start scraping with enhanced error handling and progress tracking"""
        if not self.validate_input():
            return
        
        self.update_button_states(running=True)
        self.status_vars['status'].set("Running...")
        
        try:
            companies = await self.load_companies()
            self.scraper.total_companies = len(companies)
            
            # Start monitoring threads
            self.monitor_task = asyncio.create_task(self.monitor_resources())
            
            # Start scraping
            await self.scraper.process_companies(companies)
            
            self.status_vars['status'].set("Completed")
            messagebox.showinfo("Success", "Scraping completed successfully!")
            
        except Exception as e:
            self.handle_error(f"Scraping error: {str(e)}")
            
        finally:
            self.update_button_states(running=False)
            if hasattr(self, 'monitor_task'):
                self.monitor_task.cancel()
    
    def update_button_states(self, running: bool):
        """Update button states based on scraper status"""
        self.start_button.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.pause_button.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.stop_button.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.export_button.configure(state=tk.NORMAL if self.scraper.results_cache else tk.DISABLED)
        self.settings_button.configure(state=tk.DISABLED if running else tk.NORMAL)
    
    def show_settings(self):
        """Show settings dialog with advanced configuration options"""
        settings_window = tk.Toplevel(self.root)
        settings_window.title("Scraper Settings")
        settings_window.geometry("400x300")
        
        # Create settings widgets
        settings_frame = ttk.Frame(settings_window, padding="10")
        settings_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Thread settings
        ttk.Label(settings_frame, text="Max Threads:").grid(row=0, column=0, padx=5, pady=5)
        thread_var = tk.StringVar(value=str(self.scraper.config['max_threads']))
        thread_spin = ttk.Spinbox(settings_frame, from_=1, to=20, textvariable=thread_var)
        thread_spin.grid(row=0, column=1, padx=5, pady=5)
        
        # Batch size settings
        ttk.Label(settings_frame, text="Batch Size:").grid(row=1, column=0, padx=5, pady=5)
        batch_var = tk.StringVar(value=str(self.scraper.config['batch_size']))
        batch_spin = ttk.Spinbox(settings_frame, from_=1, to=50, textvariable=batch_var)
        batch_spin.grid(row=1, column=1, padx=5, pady=5)
        
        # Save button
        def save_settings():
            try:
                self.scraper.config['max_threads'] = int(thread_var.get())
                self.scraper.config['batch_size'] = int(batch_var.get())
                settings_window.destroy()
                messagebox.showinfo("Success", "Settings saved successfully!")
            except ValueError:
                messagebox.showerror("Error", "Invalid input values!")
        
        ttk.Button(
            settings_frame,
            text="Save",
            command=save_settings,
            style="Custom.TButton"
        ).grid(row=2, column=0, columnspan=2, pady=20)
    
    def handle_error(self, error_message: str):
        """Enhanced error handling with logging and user notification"""
        logging.error(error_message)
        self.status_vars['status'].set("Error")
        messagebox.showerror("Error", error_message)
    
    async def monitor_resources(self):
        """Monitor system resources and update status"""
        while True:
            try:
                # Update memory usage
                memory_usage = psutil.Process().memory_info().rss / 1024 / 1024
                self.status_vars['memory'].set(f"Memory: {memory_usage:.1f} MB")
                
                # Update thread count
                thread_count = len(threading.enumerate())
                self.status_vars['threads'].set(f"Threads: {thread_count}")
                
                await asyncio.sleep(1)
                
            except Exception as e:
                logging.error(f"Resource monitoring error: {str(e)}")
                await asyncio.sleep(5)
    
    def validate_input(self) -> bool:
        """Validate input file and settings"""
        if not self.file_path.get():
            messagebox.showerror("Error", "Please select an input file!")
            return False
            
        if not os.path.exists(self.file_path.get()):
            messagebox.showerror("Error", "Input file does not exist!")
            return False
            
        return True

if __name__ == "__main__":
    try:
        scraper = EnhancedScraper()
        asyncio.run(scraper.run())
    except Exception as e:
        logging.critical(f"Fatal error starting application: {str(e)}")
        sys.exit(1)

class DataProcessor:
    """Handle data processing and cleaning operations"""
    
    @staticmethod
    def clean_company_data(data: List[Dict]) -> List[Dict]:
        """Clean and deduplicate company data"""
        seen = set()
        cleaned_data = []
        
        for item in data:
            # Create a unique identifier for the company
            company_id = hashlib.md5(
                f"{item['company_name'].lower()}_{item.get('email', '')}_{item.get('phone', '')}".encode()
            ).hexdigest()
            
            if company_id not in seen:
                seen.add(company_id)
                cleaned_data.append(item)
        
        return cleaned_data
    
    @staticmethod
    def validate_phone(phone: str) -> Optional[str]:
        """Validate and format phone numbers"""
        # Remove all non-digit characters
        digits = re.sub(r'\D', '', phone)
        
        # Check for valid length (between 8 and 15 digits)
        if 8 <= len(digits) <= 15:
            # Format based on length
            if len(digits) == 10:  # US/Canada number
                return f"+1-{digits[:3]}-{digits[3:6]}-{digits[6:]}"
            elif len(digits) == 11 and digits[0] == '1':  # US/Canada with country code
                return f"+{digits[0]}-{digits[1:4]}-{digits[4:7]}-{digits[7:]}"
            else:
                return f"+{digits}"
        return None
    
    @staticmethod
    def validate_email(email: str) -> Optional[str]:
        """Validate email addresses with enhanced checks"""
        email = email.lower().strip()
        
        # Basic pattern check
        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            return None
            
        # Additional validation checks
        try:
            local_part, domain = email.split('@')
            
            # Check lengths
            if len(email) > 254 or len(local_part) > 64:
                return None
                
            # Check domain
            if not re.match(r'^[a-zA-Z0-9][a-zA-Z0-9-]*[a-zA-Z0-9](?:\.[a-zA-Z]{2,})+$', domain):
                return None
                
            # Check for common invalid patterns
            invalid_patterns = ['..',  # consecutive dots
                              '@.',   # dot after @
                              '.@',   # dot before @
                              '--',   # consecutive hyphens
                              '__']   # consecutive underscores
                              
            if any(pattern in email for pattern in invalid_patterns):
                return None
                
            return email
            
        except Exception:
            return None

class ExportManager:
    """Handle export operations with various formats and options"""
    
    def __init__(self, results_cache: Dict):
        self.results_cache = results_cache
        self.export_dir = "exports"
        os.makedirs(self.export_dir, exist_ok=True)
    
    def export_all_formats(self, timestamp: str) -> None:
        """Export data in all supported formats"""
        export_dir = os.path.join(self.export_dir, f"export_{timestamp}")
        os.makedirs(export_dir, exist_ok=True)
        
        df = self.prepare_dataframe()
        
        # Export to all formats
        self.export_excel(df, os.path.join(export_dir, f"results_{timestamp}.xlsx"))
        self.export_csv(df, os.path.join(export_dir, f"results_{timestamp}.csv"))
        self.export_json(df, os.path.join(export_dir, f"results_{timestamp}.json"))
        
        return export_dir
    
    def prepare_dataframe(self) -> pd.DataFrame:
        """Prepare data for export"""
        rows = []
        for info in self.results_cache.values():
            base_row = {
                'Company Name': info.company_name,
                'Website': info.website or '',
                'Social Links': json.dumps(info.social_links) if info.social_links else ''
            }
            
            # Create rows for each email/phone combination
            emails = info.emails if info.emails else ['']
            phones = info.phones if info.phones else ['']
            
            for email in emails:
                for phone in phones:
                    row = base_row.copy()
                    row['Email'] = email
                    row['Phone'] = phone
                    rows.append(row)
        
        return pd.DataFrame(rows)
    
    def export_excel(self, df: pd.DataFrame, filepath: str) -> None:
        """Export to Excel with enhanced formatting"""
        writer = pd.ExcelWriter(filepath, engine='xlsxwriter')
        
        # Write main data
        df.to_excel(writer, sheet_name='Company Data', index=False)
        
        # Get workbook and worksheet objects
        workbook = writer.book
        worksheet = writer.sheets['Company Data']
        
        # Add formats
        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#4F81BD',
            'font_color': 'white',
            'border': 1,
            'text_wrap': True,
            'valign': 'vcenter',
            'align': 'center'
        })
        
        # Format headers
        for col_num, value in enumerate(df.columns.values):
            worksheet.write(0, col_num, value, header_format)
            worksheet.set_column(col_num, col_num, len(value) + 5)
        
        # Add summary sheet
        summary_sheet = workbook.add_worksheet('Summary')
        summary_data = self.generate_summary_data(df)
        
        for row, (key, value) in enumerate(summary_data.items()):
            summary_sheet.write(row, 0, key)
            summary_sheet.write(row, 1, value)
        
        writer.close()
    
    def export_csv(self, df: pd.DataFrame, filepath: str) -> None:
        """Export to CSV with proper encoding"""
        df.to_csv(filepath, index=False, encoding='utf-8-sig')
    
    def export_json(self, df: pd.DataFrame, filepath: str) -> None:
        """Export to JSON with metadata"""
        export_data = {
            'metadata': {
                'export_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'total_records': len(df),
                'unique_companies': len(df['Company Name'].unique())
            },
            'data': df.to_dict(orient='records')
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
    
    def generate_summary_data(self, df: pd.DataFrame) -> Dict:
        """Generate summary statistics"""
        return {
            'Total Companies': len(df['Company Name'].unique()),
            'Total Records': len(df),
            'Companies with Email': len(df[df['Email'] != '']['Company Name'].unique()),
            'Companies with Phone': len(df[df['Phone'] != '']['Company Name'].unique()),
            'Companies with Website': len(df[df['Website'] != '']['Company Name'].unique()),
            'Total Unique Emails': len(df['Email'].unique()) - (1 if '' in df['Email'].unique() else 0),
            'Total Unique Phones': len(df['Phone'].unique()) - (1 if '' in df['Phone'].unique() else 0),
            'Export Date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

# Register exception handlers
def handle_exception(exc_type, exc_value, exc_traceback):
    """Global exception handler"""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
        
    logging.error("Uncaught exception", exc_info=(exc_type, exc_value, exc_traceback))

sys.excepthook = handle_exception

# Set up asyncio exception handling
def handle_asyncio_exception(loop, context):
    """Handle asyncio exceptions"""
    msg = context.get("exception", context["message"])
    logging.error(f"Asyncio exception: {msg}")

if __name__ == "__main__":
    # Set up logging configuration
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler("scraper.log"),
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    try:
        # Set up asyncio loop with exception handler
        loop = asyncio.get_event_loop()
        loop.set_exception_handler(handle_asyncio_exception)
        
        # Start the application
        scraper = EnhancedScraper()
        loop.run_until_complete(scraper.run())
    except Exception as e:
        logging.critical(f"Fatal error: {str(e)}")
        sys.exit(1)
    finally:
        loop.close()