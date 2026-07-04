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