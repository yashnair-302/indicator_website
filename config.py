import os
import re
import logging
from dotenv import load_dotenv

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Load environment variables from .env file with override=True to prioritize .env values
load_dotenv(override=True)

# Print loaded DATABASE_URL for debugging
db_url = os.environ.get('DATABASE_URL')
if db_url:
    logger.info(f"Loaded DATABASE_URL from .env: {db_url[:20]}... (truncated)")
else:
    logger.warning("No DATABASE_URL found in environment variables")

class Config:
    """Configuration settings for the application."""
    # Load the DATABASE_URL from .env file via environment variables
    DATABASE_URL = os.environ.get('DATABASE_URL')
    
    # Add SSL parameters if not already in the URL
    if DATABASE_URL and not re.search(r'\?', DATABASE_URL):
        SQLALCHEMY_DATABASE_URI = f"{DATABASE_URL}?sslmode=require"
    else:
        SQLALCHEMY_DATABASE_URI = DATABASE_URL
        
    # Log the SQLALCHEMY_DATABASE_URI that will be used
    if DATABASE_URL:
        logger.info(f"Using DATABASE_URL from environment: {DATABASE_URL[:20]}... (truncated)")
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # SQLAlchemy engine options for better connection handling
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
        'connect_args': {
            'sslmode': 'prefer'
        },
    }

    # Email configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_USE_TLS = True
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER')
    
    # Secret key for sessions
    SECRET_KEY = os.environ.get('SESSION_SECRET', 'dev_key_only_for_development')
    
    # Razorpay configuration
    RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', 'placeholder_key_id')
    RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET', 'placeholder_key_secret')
    
    # Admin email for notifications
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'admin@example.com')

    # Application settings
    DEBUG = os.environ.get('FLASK_DEBUG', 'False').lower() in ['true', '1', 't']
    HOST = '0.0.0.0'
    PORT = 5000
