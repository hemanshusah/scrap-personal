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