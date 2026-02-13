import logging
from flask import Blueprint, render_template, request, flash, redirect, url_for, session
from flask_login import login_user, logout_user, login_required, current_user
from urllib.parse import urlparse
from app import db
from models import User, Admin, Script, Contact
from forms import LoginForm, RegisterForm, VerificationForm, ContactForm
from helpers import generate_verification_code, send_verification_email
from google.oauth2 import id_token
from google.auth.transport import requests
import json
import os

# Google OAuth configuration
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID')

# Set up logging
logger = logging.getLogger(__name__)

# Create blueprints
general_bp = Blueprint('general', __name__)
auth_bp = Blueprint('auth', __name__)

# General routes
@general_bp.route('/terms')
def terms():
    """Terms & Conditions page"""
    return render_template('terms.html')

@general_bp.route('/privacy')
def privacy():
    """Privacy Policy page"""
    return render_template('privacy.html')

@general_bp.route('/ContactUs', methods=['GET', 'POST'])
def contact():
    """Contact us page"""
    form = ContactForm()
    if form.validate_on_submit():
        contact = Contact(
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            email=form.email.data,
            message=form.message.data
        )
        db.session.add(contact)
        db.session.commit()
        flash('Thank you for your message. We will get back to you soon!', 'success')
        return redirect(url_for('general.contact'))
    return render_template('contact us.html', form=form)

@general_bp.route('/')
def index():
    """Home page route"""
    # Redirect admin users to admin dashboard
    if session.get('is_admin'):
        return redirect(url_for('admin.dashboard'))

    # Show regular home page for other users
    featured_scripts = Script.query.filter_by(is_active=True).all()
    logger.info(f"Found {len(featured_scripts)} featured scripts for home page")
    for script in featured_scripts:
        logger.info(f"Featured script: {script.id} - {script.name} - {script.price_monthly}")
    return render_template('index.html', scripts=featured_scripts)

@general_bp.route('/scripts')
def scripts():
    """List all active scripts"""
    if not current_user.is_authenticated:
        flash('Please login to view available scripts', 'warning')
        return redirect(url_for('auth.login', next=request.url))
    scripts = Script.query.filter_by(is_active=True).all()
    logger.info(f"Found {len(scripts)} active scripts")
    for script in scripts:
        logger.info(f"Script: {script.id} - {script.name} - Monthly: {script.price_monthly}, Yearly: {script.price_yearly}")
    return render_template('user/scripts.html', scripts=scripts)

@general_bp.route('/scripts/<int:script_id>')
def script_detail(script_id):
    """Display details for a specific script"""
    if not current_user.is_authenticated:
        flash('Please login to view script details', 'warning')
        return redirect(url_for('auth.login', next=request.url))
    script = Script.query.get_or_404(script_id)
    return render_template('user/script_detail.html', script=script)

# Authentication routes
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Combined user and admin login route"""
    if current_user.is_authenticated:
        return redirect(url_for('user.dashboard'))

    form = LoginForm()

    if form.validate_on_submit():
        # First check if it's an admin
        admin = Admin.query.filter_by(username=form.username.data).first()
        if admin and admin.check_password(form.password.data):
            if not admin.is_active:
                flash('This admin account has been deactivated.', 'danger')
                return redirect(url_for('auth.login'))

            session['admin_id'] = admin.id
            session['is_admin'] = True
            return redirect(url_for('admin.dashboard'))

        # If not admin, try regular user login
        user = User.query.filter_by(username=form.username.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('Invalid username or password', 'danger')
            return redirect(url_for('auth.login'))

        if not user.is_active:
            flash('Your account has been deactivated. Please contact admin.', 'danger')
            return redirect(url_for('auth.login'))

        login_user(user, remember=form.remember_me.data)

        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            next_page = url_for('user.dashboard')

        return redirect(next_page)

    return render_template('auth/login.html', form=form, title='Log In')

@auth_bp.route('/google-login', methods=['POST'])
def google_login():
    """Handle Google Sign-in"""
    try:
        token = request.json.get('credential')
        idinfo = id_token.verify_oauth2_token(token, requests.Request(), GOOGLE_CLIENT_ID)

        # Get user info from Google response
        email = idinfo['email']
        first_name = idinfo.get('given_name', '')
        last_name = idinfo.get('family_name', '')
        
        # Check if user exists
        user = User.query.filter_by(email=email).first()
        
        if not user:
            # Create new user
            username = email.split('@')[0]
            base_username = username
            counter = 1
            while User.query.filter_by(username=username).first():
                username = f"{base_username}{counter}"
                counter += 1
                
            user = User(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name
            )
            user.set_password(os.urandom(24).hex())
            db.session.add(user)
            db.session.commit()
            
        login_user(user)
        return jsonify({'success': True, 'redirect': url_for('user.dashboard')})
        
    except ValueError:
        return jsonify({'success': False, 'error': 'Invalid token'}), 400

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """User registration route"""
    if current_user.is_authenticated:
        return redirect(url_for('user.dashboard'))

    form = RegisterForm()
    if form.validate_on_submit():
        # Store registration data in session
        session['registration_data'] = {
            'username': form.username.data,
            'email': form.email.data,
            'password': form.password.data,
            'first_name': form.first_name.data,
            'last_name': form.last_name.data
        }

        # Generate and send OTP
        verification_code = generate_verification_code()
        session['verification_code'] = verification_code

        if send_verification_email(form.email.data, verification_code):
            flash('Please check your email for verification code.', 'info')
            return redirect(url_for('auth.verify_email'))
        else:
            flash('Failed to send verification email. Please try again.', 'danger')
            return redirect(url_for('auth.register'))

    return render_template('auth/register.html', form=form, title='Register')

@auth_bp.route('/verify-email', methods=['GET', 'POST'])
def verify_email():
    """Email verification route"""
    if current_user.is_authenticated or 'registration_data' not in session:
        return redirect(url_for('general.index'))

    form = VerificationForm()
    if form.validate_on_submit():
        if form.code.data == session.get('verification_code'):
            reg_data = session['registration_data']
            user = User(
                username=reg_data['username'],
                email=reg_data['email'],
                first_name=reg_data['first_name'],
                last_name=reg_data['last_name']
            )
            user.set_password(reg_data['password'])

            # Create a cart for the user
            from models import Cart
            cart = Cart(user=user)

            db.session.add(user)
            db.session.add(cart)
            db.session.commit()

            # Clear session data
            session.pop('registration_data', None)
            session.pop('verification_code', None)

            flash('Registration successful! You can now log in.', 'success')
            return redirect(url_for('auth.login'))
        else:
            flash('Invalid verification code. Please try again.', 'danger')

    return render_template('auth/verify.html', form=form, title='Verify Email')

@auth_bp.route('/logout')
@login_required
def logout():
    """User logout route"""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('general.index'))

@auth_bp.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """Admin login route"""
    form = AdminLoginForm()

    if form.validate_on_submit():
        admin = Admin.query.filter_by(username=form.username.data).first()

        if admin is None or not admin.check_password(form.password.data):
            flash('Invalid admin credentials', 'danger')
            return redirect(url_for('auth.admin_login'))

        if not admin.is_active:
            flash('This admin account has been deactivated.', 'danger')
            return redirect(url_for('auth.admin_login'))

        # Create a special session to indicate this is an admin login
        session['admin_id'] = admin.id
        session['is_admin'] = True

        flash('Admin login successful!', 'success')
        return redirect(url_for('admin.dashboard'))

    return render_template('admin/login.html', form=form, title='Admin Login')

@auth_bp.route('/admin/logout')
def admin_logout():
    """Admin logout route"""
    session.pop('admin_id', None)
    session.pop('is_admin', None)
    return redirect(url_for('auth.login'))

@general_bp.route('/refund')
def refund():
    return render_template('refund.html')

@general_bp.route('/ShippingPolicy')
def shipping():
    return render_template('shipping.html')