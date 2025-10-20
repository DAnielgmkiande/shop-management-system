# config.py

import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    # Secret key for session and security
    SECRET_KEY = os.environ.get('SECRET_KEY', 'super-secret-key')

    # SQLAlchemy database configuration - consistent with app.py
    INSTANCE_DIR = os.path.join(BASE_DIR, 'instance')
    DB_PATH = os.path.join(INSTANCE_DIR, 'store.db')
    SQLALCHEMY_DATABASE_URI = f'sqlite:///{DB_PATH}'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session lifetime (5 weeks)
    PERMANENT_SESSION_LIFETIME = timedelta(weeks=5)

    # Upload configuration
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB upload size limit
    ALLOWED_EXTENSIONS = {'xls', 'xlsx', 'csv'}

    # CORS configuration
    CORS_HEADERS = 'Content-Type'

    # Twilio configuration for OTP and SMS
    TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID', 'your_twilio_account_sid')
    TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN', 'your_twilio_auth_token')
    TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER', '+1234567890')  # Replace with your Twilio number
