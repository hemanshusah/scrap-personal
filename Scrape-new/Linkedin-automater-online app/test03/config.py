class Config:
    SECRET_KEY = 'your-secret-key'  # Change in production
    SQLALCHEMY_DATABASE_URI = 'sqlite:///linkedin_automator.db'  # Change to PostgreSQL in production
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = 'jwt-secret-key'  # Change in production
    JWT_ACCESS_TOKEN_EXPIRES = 3600  # 1 hour
    SECURITY_PASSWORD_SALT = 'security-password-salt'  # Change in production