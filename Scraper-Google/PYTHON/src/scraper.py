from .base import ContactInfo, DataProcessor, RateLimiter, EnhancedDatabase
import aiohttp
import asyncio
from bs4 import BeautifulSoup
import logging
import os
from fake_useragent import UserAgent
import tldextract
import re
from typing import List, Optional, Dict
from urllib.parse import urljoin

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
            'max_threads': 5,
            'batch_size': 10,
            'retry_attempts': 3,
            'timeout': 30
        }

    def setup_logging(self):
        log_dir = "scraper_logs"
        os.makedirs(log_dir, exist_ok=True)
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(os.path.join(log_dir, "scraper.log")),
                logging.StreamHandler()
            ]
        )

    async def get_company_info(self, company_name: str) -> Optional[ContactInfo]:
        try:
            cached_info = self.db.get_cached_company(company_name)
            if cached_info:
                return ContactInfo(**cached_info)
            
            contact_info = ContactInfo(company_name=company_name)
            
            async with self.create_session() as session:
                await self.scrape_company_data(session, company_name, contact_info)
                
            self.db.cache_company({
                'company_name': company_name,
                'emails': contact_info.emails,
                'phones': contact_info.phones,
                'website': contact_info.website,
                'social_links': contact_info.social_links
            })
            
            return contact_info
            
        except Exception as e:
            logging.error(f"Error processing {company_name}: {str(e)}")
            return None

    async def create_session(self):
        return aiohttp.ClientSession(
            headers={'User-Agent': self.user_agent.random},
            timeout=aiohttp.ClientTimeout(total=self.config['timeout'])
        )

    async def scrape_company_data(self, session, company_name: str, contact_info: ContactInfo):
        search_url = f"https://www.google.com/search?q={company_name} contact information"
        
        try:
            await self.rate_limiter.acquire('google.com')
            async with session.get(search_url) as response:
                if response.status == 200:
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    self.extract_contact_info(soup, contact_info)
        except Exception as e:
            logging.error(f"Error scraping {company_name}: {str(e)}")

    def extract_contact_info(self, soup: BeautifulSoup, contact_info: ContactInfo):
        text = soup.get_text()
        
        # Extract emails
        emails = re.findall(r'[\w\.-]+@[\w\.-]+\.\w+', text)
        contact_info.emails.update(
            email for email in emails 
            if DataProcessor.validate_email(email)
        )
        
        # Extract phones
        phones = re.findall(
            r'[\+\(]?[1-9][0-9 .\-\(\)]{8,}[0-9]', text
        )
        contact_info.phones.update(
            phone for phone in phones 
            if DataProcessor.validate_phone(phone)
        )

    async def process_companies(self, companies: List[str], progress_callback=None):
        for i, company in enumerate(companies):
            if self.is_paused:
                await asyncio.sleep(1)
                continue
                
            if not self.is_running:
                break
                
            result = await self.get_company_info(company)
            if result:
                self.results_cache[company] = result
                
            if progress_callback:
                progress = (i + 1) / len(companies) * 100
                progress_callback(progress)

    def start(self):
        self.is_running = True
        self.is_paused = False
        
    def pause(self):
        self.is_paused = True
        
    def resume(self):
        self.is_paused = False
        
    def stop(self):
        self.is_running = False