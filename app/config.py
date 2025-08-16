import os
from datetime import timedelta
import urllib.parse

# Zakoduj hasło, aby obsłużyć znaki specjalne
username = "postgres"
password = "P@$$w0rd100%"
encoded_password = urllib.parse.quote_plus(password)
host = "localhost"
port = "5432"
dbname = "chair_production"

# Pełny URI z zakodowanym hasłem
DB_URI = f"postgresql://{username}:{encoded_password}@{host}:{port}/{dbname}?client_encoding=WIN1250"

class Config:
    # Application configuration
    SECRET_KEY = 'bezpieczny-klucz-do-zmiany'
    
    # Wyłącz CSRF do debugowania
    WTF_CSRF_ENABLED = False
    
    # Użyj zakodowanego URI dla bazy danych
    SQLALCHEMY_DATABASE_URI = DB_URI
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Ścieżki bezwzględne do folderów
    UPLOAD_FOLDER = 'C:/chair_production_system/app/static/uploads'
    MODEL_IMAGES_FOLDER = 'C:/chair_production_system/app/static/uploads/models'
    HALL_PLANS_FOLDER = 'C:/chair_production_system/app/static/uploads/hall_plans'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload size
    
    # Session configuration
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    
    # Email configuration
    MAIL_SERVER = 'smtp.gmail.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = 'mlukasiuk44@gmail.com'
    MAIL_PASSWORD = 'your-app-password'#SKONFIGURUJ
    MAIL_DEFAULT_SENDER = 'mlukasiuk44@gmail.com'
    
    # Ensure necessary directories exist
    @staticmethod
    def init_app(app):
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(Config.MODEL_IMAGES_FOLDER, exist_ok=True)
        os.makedirs(Config.HALL_PLANS_FOLDER, exist_ok=True)


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    # In production, use stronger security settings
    SECRET_KEY = os.environ.get('SECRET_KEY', Config.SECRET_KEY)
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', Config.SQLALCHEMY_DATABASE_URI)


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}