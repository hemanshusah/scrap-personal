from pydantic import BaseModel
from pydantic_settings import BaseSettings
from typing import List
from functools import lru_cache

class Settings(BaseSettings):
    # Base Settings
    PROJECT_NAME: str = "LinkedIn Automater"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Database
    DATABASE_URL: str = "postgresql:///linkedin_automater"
    
    # Security
    SECRET_KEY: str = "your-super-secret-key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]
    
    # Payment
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    
    # Business Logic
    SUBSCRIPTION_AMOUNT: float = 500.0
    REQUEST_LIMIT: int = 1000
    RUN_LIMIT: int = 35
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True
    }

@lru_cache()
def get_settings():
    return Settings()

settings = get_settings()