
import os
import logging
import re
from datetime import datetime
from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from flask_login import LoginManager
from werkzeug.middleware.proxy_fix import ProxyFix
from flask_wtf.csrf import CSRFProtect
from markupsafe import Markup
from flask_compress import Compress
import htmlmin

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

import subprocess

# Define base class for SQLAlchemy models
class Base(DeclarativeBase):
    pass

# Initialize extensions
db = SQLAlchemy(model_class=Base)
login_manager = LoginManager()
csrf = CSRFProtect()

def obfuscate_js():
    """Obfuscate JavaScript files on startup"""
    try:
        from obfuscate_js import obfuscate_js_files
        if not obfuscate_js_files():
            logger.error("Failed to obfuscate JavaScript files - continuing without obfuscation")
    except Exception as e:
        logger.error(f"JavaScript obfuscation error: {str(e)} - continuing without obfuscation")

def create_app():
    # Create Flask app
    app = Flask(__name__)

    # Load configuration
    app.config.from_object('config.Config')
    
    # Configure error handling
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        logger.error(f"Internal server error: {str(error)}")
        return render_template('errors/500.html'), 500
        
    @app.errorhandler(Exception)
    def handle_exception(error):
        logger.error(f"Unhandled exception: {str(error)}")
        db.session.rollback()
        return render_template('errors/500.html'), 500

    app.secret_key = os.environ.get("SESSION_SECRET")

    # Configure proxy fix for correct URL generation
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

    # Initialize extensions with app
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Initialize Flask-Compress
    Compress(app)
    
    # Add security headers
    @app.after_request
    def add_security_headers(response):
        return response
    
    # Minify HTML responses
    @app.after_request
    def response_minify(response):
        if response.content_type == u'text/html; charset=utf-8':
            response.set_data(
                htmlmin.minify(response.get_data(as_text=True),
                              remove_comments=True,
                              remove_empty_space=True,
                              remove_all_empty_space=True)
            )
        return response

    # Configure CSRF protection to exempt GET, HEAD, OPTIONS, TRACE requests
    app.config['WTF_CSRF_CHECK_DEFAULT'] = False
    app.config['WTF_CSRF_METHODS'] = ['POST', 'PUT', 'PATCH', 'DELETE']

    # Log the database URL (hiding sensitive information)
    db_url = app.config.get('SQLALCHEMY_DATABASE_URI', '')
    if db_url:
        sanitized_url = re.sub(r'://[^:]+:[^@]+@', '://****:****@', db_url)
        logger.info(f"Database URL: {sanitized_url}")

    # Log Razorpay API keys (masking for security)
    razorpay_key_id = app.config.get('RAZORPAY_KEY_ID', '')
    razorpay_key_secret = app.config.get('RAZORPAY_KEY_SECRET', '')
    if razorpay_key_id:
        logger.info(f"Razorpay Key ID: {razorpay_key_id[:4]}{'*' * (len(razorpay_key_id) - 8)}{razorpay_key_id[-4:]}")
    if razorpay_key_secret:
        logger.info(f"Razorpay Key Secret: {'*' * (len(razorpay_key_secret) - 4)}{razorpay_key_secret[-4:]}")

    # Configure login settings
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'

    # Add context processor to inject variables into all templates
    @app.context_processor
    def inject_now():
        return {'now': datetime.utcnow()}

    # Add helper function for cart items count to all templates
    @app.context_processor
    def inject_helpers():
        from helpers import get_cart_items_count
        return {'get_cart_items_count': get_cart_items_count}

    # Add CSRF token to all templates
    @app.context_processor
    def inject_csrf_token():
        from flask_wtf.csrf import generate_csrf
        return dict(csrf_token=generate_csrf)

    with app.app_context():
        # Obfuscate JavaScript files
        obfuscate_js()
        
        # Import models to ensure they're registered with SQLAlchemy
        from models import User, Admin, Script, Order, OrderItem, Cart, CartItem

        # Create database tables
        db.create_all()

        # Create default admin user
        Admin.create_default_admin()

        # Import and register blueprints
        from routes import auth_bp, general_bp
        from user_routes import user_bp
        from admin_routes import admin_bp

        app.register_blueprint(general_bp)
        app.register_blueprint(auth_bp, url_prefix='/auth')
        app.register_blueprint(user_bp, url_prefix='/user')
        app.register_blueprint(admin_bp, url_prefix='/admin')

        # User loader for Flask-Login
        @login_manager.user_loader
        def load_user(user_id):
            from models import User
            return User.query.get(int(user_id))

        return app

# Create app instance
app = create_app()
