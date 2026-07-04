import pandas as pd
from dataclasses import dataclass
from typing import Set, Dict, List, Optional, Tuple
import hashlib
import re
import sqlite3
import os
import json
import logging
from datetime import datetime
from collections import defaultdict
import asyncio
import time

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

class DataProcessor:
    @staticmethod
    def validate_email(email: str) -> Optional[str]:
        email = email.lower().strip()
        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            return None
            
        try:
            local_part, domain = email.split('@')
            if (len(email) > 254 or len(local_part) > 64):
                return None
            return email
        except Exception:
            return None

    @staticmethod
    def validate_phone(phone: str) -> Optional[str]:
        digits = re.sub(r'\D', '', phone)
        if 8 <= len(digits) <= 15:
            if len(digits) == 10:
                return f"+1-{digits[:3]}-{digits[3:6]}-{digits[6:]}"
            return f"+{digits}"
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
                    last_updated TIMESTAMP
                );
                
                CREATE INDEX IF NOT EXISTS idx_company_name 
                ON company_cache(company_name);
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
                    'company_name': result[1],
                    'emails': set(result[2].split(';')) if result[2] else set(),
                    'phones': set(result[3].split(';')) if result[3] else set(),
                    'website': result[4],
                    'social_links': json.loads(result[5]) if result[5] else {}
                }
        return None

    def cache_company(self, company_info: Dict) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO company_cache (
                    company_id, company_name, email_hash, phone_hash,
                    website, social_links, last_updated
                ) VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    hashlib.md5(company_info['company_name'].encode()).hexdigest(),
                    company_info['company_name'],
                    ';'.join(company_info.get('emails', [])),
                    ';'.join(company_info.get('phones', [])),
                    company_info.get('website'),
                    json.dumps(company_info.get('social_links', {}))
                )
            )