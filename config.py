"""
Configuration for Untouchable Logistics DSS
Database connection settings
"""
import os
from urllib.parse import quote_plus
from datetime import datetime

class Config:
    """Main configuration class"""
    
    # Flask settings
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    
    # MySQL Database settings
    DB_HOST = os.environ.get('DB_HOST') or 'localhost'
    DB_PORT = int(os.environ.get('DB_PORT') or 3306)
    DB_USER = os.environ.get('DB_USER') or 'untouchable'
    DB_PASSWORD = os.environ.get('DB_PASSWORD') or 'huynhoanghuy150806@@'
    DB_NAME = os.environ.get('DB_NAME') or 'untouchable_db'
    
    @property
    def DATABASE_URI(self):
        """MySQL connection URI"""
        from urllib.parse import quote_plus
        encoded_password = quote_plus(self.DB_PASSWORD)
        return f"mysql+pymysql://{self.DB_USER}:{encoded_password}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"
    
    # Application settings
    DEBUG = os.environ.get('FLASK_DEBUG', 'True') == 'True'
    
    # File upload settings
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    
    # Pagination
    PER_PAGE = 20
    
    # Company info
    COMPANY_NAME = "Untouchable Logistics"
    
    @staticmethod
    def now():
        """Get current timestamp"""
        return datetime.now()

