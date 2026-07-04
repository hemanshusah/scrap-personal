# main.py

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
from urllib.parse import urlparse, urljoin
from fake_useragent import UserAgent
import json
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
import hashlib
from typing import Set, Dict, List, Optional, Tuple
import tldextract
from dataclasses import dataclass
import signal
from aiohttp_retry import RetryClient, ExponentialRetry
import threading
try:
    import psutil
except ImportError:
    psutil = None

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
        self.emails.update(other.emails)
        self.phones.update(other.phones)
        self.website = other.website if other.website else self.website
        self.social_links.update(other.social_links)

class DataProcessor:
    @staticmethod
    def clean_company_data(data: List[Dict]) -> List[Dict]:
        seen = set()
        cleaned_data = []
        
        for item in data:
            company_id = hashlib.md5(
                f"{item['company_name'].lower()}_{item.get('email', '')}_{item.get('phone', '')}".encode()
            ).hexdigest()
            
            if company_id not in seen:
                seen.add(company_id)
                cleaned_data.append(item)
        
        return cleaned_data

    @staticmethod
    def validate_phone(phone: str) -> Optional[str]:
        digits = re.sub(r'\D', '', phone)
        if 8 <= len(digits) <= 15:
            if len(digits) == 10:
                return f"+1-{digits[:3]}-{digits[3:6]}-{digits[6:]}"
            elif len(digits) == 11 and digits[0] == '1':
                return f"+{digits[0]}-{digits[1:4]}-{digits[4:7]}-{digits[7:]}"
            else:
                return f"+{digits}"
        return None

    @staticmethod
    def validate_email(email: str) -> Optional[str]:
        email = email.lower().strip()
        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            return None
            
        try:
            local_part, domain = email.split('@')
            if (len(email) > 254 or len(local_part) > 64 or
                not re.match(r'^[a-zA-Z0-9][a-zA-Z0-9-]*[a-zA-Z0-9](?:\.[a-zA-Z]{2,})+$', domain) or
                any(pattern in email for pattern in ['..', '@.', '.@', '--', '__'])):
                return None
            return email
        except Exception:
            return None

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

class EnhancedDatabase:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.setup_database()
        
    def setup_database(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA synchronous=NORMAL')
            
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
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO domain_stats (
                    domain, success_count, failure_count, 
                    average_response_time, last_accessed
                ) VALUES (?, ?, ?, ?, datetime('now'))
                ON CONFLICT(domain) DO UPDATE SET
                    success_count = success_count + CASE WHEN ? THEN 1 ELSE 0 END,
                    failure_count = failure_count + CASE WHEN ? THEN 1 ELSE 0 END,
                    average_response_time = (average_response_time + ?) / 2,
                    last_accessed = datetime('now')
                """,
                (domain, 1 if success else 0, 0 if success else 1, response_time,
                 success, not success, response_time)
            )

# scraper.py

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
        self.is_running = False
        self.is_paused = False
        
        self.config = {
            'max_threads': 10,
            'batch_size': 20,
            'retry_attempts': 3,
            'timeout': 30,
            'cache_duration': 86400 * 30,
            'min_confidence_score': 0.7
        }

    def setup_logging(self):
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

    async def create_session(self) -> aiohttp.ClientSession:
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
        normalized = re.sub(r'[^\w\s]', '', name.lower())
        normalized = re.sub(r'\s+', ' ', normalized).strip()
        return normalized

    async def get_company_info(self, company_name: str) -> Optional[ContactInfo]:
        try:
            normalized_name = self.normalize_company_name(company_name)
            cached_info = self.db.get_cached_company(normalized_name)
            
            if cached_info:
                return ContactInfo(
                    company_name=company_name,
                    emails=cached_info['emails'],
                    phones=cached_info['phones'],
                    website=cached_info['website'],
                    social_links=cached_info['social_links']
                )
            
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
            
            # Clean and validate data
            contact_info.emails = {
                email for email in contact_info.emails 
                if DataProcessor.validate_email(email)
            }
            contact_info.phones = {
                phone for phone in contact_info.phones 
                if DataProcessor.validate_phone(phone)
            }
            
            # Cache results
            self.db.cache_company({
                'company_name': normalized_name,
                'emails': contact_info.emails,
                'phones': contact_info.phones,
                'website': contact_info.website,
                'social_links': contact_info.social_links
            })
            
            return contact_info
            
        except Exception as e:
            logging.error(f"Error processing company {company_name}: {str(e)}")
            return None

    async def search_business_directories(self, session, company_name: str) -> ContactInfo:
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

    async def search_company_website(self, session, company_name: str) -> ContactInfo:
        try:
            contact_info = ContactInfo(company_name=company_name)
            search_url = f"https://www.google.com/search?q={company_name} official website"
            
            await self.rate_limiter.acquire('google.com')
            async with session.get(search_url) as response:
                if response.status == 200:
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    for result in soup.select('.g'):
                        try:
                            link = result.select_one('a')['href']
                            if self.is_company_website(link, company_name):
                                contact_info.website = link
                                await self.scrape_contact_pages(session, link, contact_info)
                                break
                        except Exception:
                            continue
            
            return contact_info
            
        except Exception as e:
            logging.error(f"Error searching company website: {str(e)}")
            return ContactInfo(company_name=company_name)

    def is_company_website(self, url: str, company_name: str) -> bool:
        try:
            parsed = tldextract.extract(url)
            domain = parsed.domain.lower()
            company_parts = self.normalize_company_name(company_name).split()
            return any(part in domain for part in company_parts if len(part) > 3)
        except Exception:
            return False

    async def scrape_contact_pages(self, session, base_url: str, contact_info: ContactInfo) -> None:
        contact_paths = ['contact', 'contact-us', 'about', 'about-us']
        domain = tldextract.extract(base_url).domain
        
        for path in contact_paths:
            try:
                url = urljoin(base_url, path)
                await self.rate_limiter.acquire(domain)
                
                async with session.get(url) as response:
                    if response.status == 200:
                        html = await response.text()
                        soup = BeautifulSoup(html, 'html.parser')
                        self.extract_contact_info(soup, contact_info)
                        
            except Exception as e:
                logging.error(f"Error scraping contact page {url}: {str(e)}")

    def extract_contact_info(self, soup: BeautifulSoup, contact_info: ContactInfo) -> None:
        text_content = soup.get_text()
        
        # Extract emails
        email_patterns = [
            r'[\w\.-]+@[\w\.-]+\.\w+',
            r'[\w\.-]+\s*(?:@|\[at\]|\(at\))\s*[\w\.-]+\.\w+',
            r'mailto:[\w\.-]+@[\w\.-]+\.\w+'
        ]
        
        for pattern in email_patterns:
            emails = re.findall(pattern, text_content, re.IGNORECASE)
            contact_info.emails.update(set(emails))
        
        # Extract phones
        phone_patterns = [
            r'\+?\d{1,4}[-.\s]?\(?\d{1,4}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}',
            r'\(\d{3}\)\s*\d{3}[-.\s]?\d{4}',
            r'\d{3}[-.\s]?\d{3}[-.\s]?\d{4}'
        ]
        
        for pattern in phone_patterns:
            phones = re.findall(pattern, text_content)
            contact_info.phones.update(set(phones))
        
        # Extract social links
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
        total_companies = len(companies)
        processed = 0
        
        async def process_batch(batch: List[str]):
            tasks = [self.get_company_info(company) for company in batch]
            return await asyncio.gather(*tasks)
        
        for i in range(0, total_companies, self.config['batch_size']):
            if self.is_paused:
                await asyncio.sleep(1)
                continue
                
            if not self.is_running:
                break
                
            batch = companies[i:i + self.config['batch_size']]
            results = await process_batch(batch)
            
            for result in results:
                if result:
                    self.results_cache[result.company_name] = result
            
            processed += len(batch)
            self.update_progress(processed / total_companies * 100)

    def start(self):
        self.is_running = True
        self.is_paused = False
        
    def pause(self):
        self.is_paused = True
        
    def resume(self):
        self.is_paused = False
        
    def stop(self):
        self.is_running = False
        self.is_paused = False

    async def cleanup(self):
        try:
            for session in self.session_pool.values():
                if not session.closed:
                    await session.close()
            
            if hasattr(self, 'db'):
                self.db = None
            
            logging.info("Cleanup completed successfully")
        except Exception as e:
            logging.error(f"Error during cleanup: {str(e)}")