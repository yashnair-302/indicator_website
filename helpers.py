import os
import logging
import razorpay
from datetime import datetime
from functools import wraps
from flask import session, redirect, url_for, flash, current_app, abort
from app import db
from models import CartItem, Script

# Set up logging
logger = logging.getLogger(__name__)

def admin_required(f):
    """Decorator to check if user is logged in as admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin') or not session.get('admin_id'):
            flash('Admin login required', 'danger')
            return redirect(url_for('auth.admin_login'))
        return f(*args, **kwargs)
    return decorated_function

def get_cart_items_count(user_id):
    """Get the count of items in a user's cart"""
    from models import Cart, CartItem

    cart = Cart.query.filter_by(user_id=user_id).first()
    if not cart:
        return 0

    return CartItem.query.filter_by(cart_id=cart.id).count()

def get_cart_total(cart_id):
    """Calculate the total price of all items in a cart"""
    cart_items = db.session.query(CartItem, Script).join(
        Script, CartItem.script_id == Script.id
    ).filter(CartItem.cart_id == cart_id).all()

    total = 0
    for cart_item, script in cart_items:
        if cart_item.subscription_type == 'yearly':
            price = script.price_yearly or (script.price * 750)  # Default to 750x USD price if not set
        else:
            price = script.price_monthly or (script.price * 75)  # Default to 75x USD price if not set
        total += price

    return total

def create_razorpay_order(order_id, amount):
    """Create a Razorpay order"""
    # Declare variables at the function level so they're available in exception handling
    order_data = None
    key_id = None
    key_secret = None

    try:
        # Add debug logging for API key (don't log the entire key in production)
        key_id = current_app.config['RAZORPAY_KEY_ID']
        key_secret = current_app.config['RAZORPAY_KEY_SECRET']
        key_secret_masked = '***' + key_secret[-4:] if key_secret else None
        logger.debug(f"Using Razorpay Key ID: {key_id[:4]}... (masked for security)")
        logger.debug(f"Using Razorpay Key Secret: {key_secret_masked} (masked for security)")

        # Initialize Razorpay client
        client = razorpay.Client(auth=(key_id, key_secret))

        # Razorpay expects amount in paise (100 paise = 1 INR)
        amount_paise = int(amount * 100)

        # Create order data exactly as specified in Razorpay docs
        order_data = {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": f"receipt#{order_id}",
            "notes": {
                "order_id": str(order_id)
            }
        }

        logger.debug(f"Creating Razorpay order with amount: INR {amount} ({amount_paise} paise)")
        logger.debug(f"Order data: {order_data}")

        # Create the order with data parameter
        order = client.order.create(data=order_data)

        logger.debug(f"Razorpay order created successfully: {order.get('id', 'unknown')}")

        # Return order info formatted for frontend
        return {
            "key_id": key_id,
            "amount": amount_paise,
            "currency": "INR",
            "order_id": order['id']
        }

    except Exception as e:
        import json
        from requests.exceptions import HTTPError

        # Try to get more detailed error information
        error_details = "Unknown error"
        if isinstance(e, HTTPError) and hasattr(e, 'response') and e.response is not None:
            try:
                error_content = e.response.content.decode('utf-8')
                error_json = json.loads(error_content)
                error_details = json.dumps(error_json, indent=2)
            except:
                error_details = str(e.response.content)

        logger.error(f"Razorpay order creation error: {str(e)}")
        logger.error(f"Detailed error response: {error_details}")

        # Log request details
        if order_data:
            logger.error(f"Request data: {order_data}")
        else:
            logger.error("Request data not available")

        # Log API credentials (masked)
        if key_id and key_secret:
            logger.error(f"API credentials - Key ID: {key_id}, Secret: {key_secret[:3]}...{key_secret[-3:]}")
        else:
            logger.error("API credentials not available or incomplete")

        raise e
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import current_app

def generate_verification_code():
    """Generate a 6-digit verification code"""
    import random
    return str(random.randint(100000, 999999))

def send_verification_email(user_email, code):
    """Send verification code to user email"""
    try:
        # Log email configuration (safely)
        mail_username = current_app.config.get('MAIL_USERNAME')
        mail_password = current_app.config.get('MAIL_PASSWORD')
        mail_sender = current_app.config.get('MAIL_USERNAME') # Changed to MAIL_USERNAME

        logger.info(f"Mail Username exists: {bool(mail_username)}")
        logger.info(f"Mail Password exists: {bool(mail_password)}")
        logger.info(f"Mail Sender exists: {bool(mail_sender)}")

        # Check if email configuration exists
        mail_username = current_app.config.get('MAIL_USERNAME')
        mail_password = current_app.config.get('MAIL_PASSWORD')
        mail_sender = current_app.config.get('MAIL_USERNAME') # Changed to MAIL_USERNAME

        if not all([mail_username, mail_password, mail_sender]):
            logger.error("Missing email configuration. Please check MAIL_USERNAME, MAIL_PASSWORD, and MAIL_USERNAME")
            return False

        msg = MIMEMultipart()
        msg['From'] = current_app.config['MAIL_USERNAME'] # Changed to MAIL_USERNAME
        msg['To'] = user_email
        msg['Subject'] = 'Email Verification - Wealthify'

        body = f"""
Dear User,

Your verification code is: {code}

Please enter this code to complete your registration.

Best regards,
Team Wealthify"""

        msg.attach(MIMEText(body, 'plain'))

        try:
            mail_username = current_app.config.get('MAIL_USERNAME')
            mail_password = current_app.config.get('MAIL_PASSWORD')

            if not mail_username or not mail_password:
                logger.error("Missing SMTP credentials in configuration")
                return False

            server = smtplib.SMTP('smtpout.secureserver.net', 587)
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(mail_username, mail_password)
            text = msg.as_string()
            server.sendmail(current_app.config['MAIL_USERNAME'], user_email, text) # Changed to MAIL_USERNAME
            server.quit()
            logger.info(f"Verification email sent successfully to {user_email}")
            return True
        except Exception as e:
            logger.error(f"Failed to send verification email: {str(e)}")
            return False

    except Exception as e:
        logger.error(f"Failed to send verification email: {str(e)}")
        return False

def send_payment_notification_email(user_email, script_name, amount):
    """Send payment notification email to admin"""
    try:
        msg = MIMEMultipart()
        msg['From'] = current_app.config['MAIL_USERNAME'] # Changed to MAIL_USERNAME
        msg['To'] = current_app.config['ADMIN_EMAIL']
        msg['Subject'] = 'New Payment Received - Script Approval Required'

        body = f"""
Dear Admin,

A new payment has been received:

User Email: {user_email}
Script: {script_name}
Amount: INR {amount}

Please review and approve the script access in the admin dashboard.

Best regards,
Team Wealthify"""

        msg.attach(MIMEText(body, 'plain'))

        try:
            mail_username = current_app.config.get('MAIL_USERNAME')
            mail_password = current_app.config.get('MAIL_PASSWORD')

            if not mail_username or not mail_password:
                logger.error("Missing SMTP credentials in configuration")
                return False

            server = smtplib.SMTP('smtpout.secureserver.net', 587)
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(mail_username, mail_password)
            text = msg.as_string()
            server.sendmail(current_app.config['MAIL_USERNAME'], current_app.config['ADMIN_EMAIL'], text) # Changed to MAIL_USERNAME
            server.quit()
            logger.info(f"Payment notification email sent to admin for user {user_email}")
            return True
        except Exception as e:
            logger.error(f"Failed to send payment notification email: {str(e)}")
            return False

    except Exception as e:
        logger.error(f"Failed to send payment notification email: {str(e)}")
        return False

def send_approval_email(user_email, script_name):
    """Send approval email to user"""
    try:
        msg = MIMEMultipart()
        msg['From'] = current_app.config['MAIL_USERNAME'] # Changed to MAIL_USERNAME
        msg['To'] = user_email
        msg['Subject'] = f'Indicator Access Approved - {script_name}'

        body = f"""
Dear Sir/Madam,

Your access to the Indicator "{script_name}" has been approved.
You can now access the Indicator from your dashboard.

Best regards,
Team Wealthify"""

        msg.attach(MIMEText(body, 'plain'))

        try:
            mail_username = current_app.config.get('MAIL_USERNAME')
            mail_password = current_app.config.get('MAIL_PASSWORD')

            if not mail_username or not mail_password:
                logger.error("Missing SMTP credentials in configuration")
                return False

            server = smtplib.SMTP('smtpout.secureserver.net', 587)
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(mail_username, mail_password)
            text = msg.as_string()
            server.sendmail(current_app.config['MAIL_USERNAME'], user_email, text) # Changed to MAIL_USERNAME
            server.quit()
            logger.info(f"Approval email sent to {user_email} for script {script_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to send approval email: {str(e)}")
            return False

    except Exception as e:
        logger.error(f"Failed to send approval email: {str(e)}")
        return False

def send_rejection_email(user_email, script_name):
    """Send rejection email to user"""
    try:
        msg = MIMEMultipart()
        msg['From'] = current_app.config['MAIL_USERNAME'] # Changed to MAIL_USERNAME
        msg['To'] = user_email
        msg['Subject'] = f'Indicator Access Rejected - {script_name}'
        
        body = f"""
Dear Sir/Madam,

Your access to the Indicator "{script_name}" has been rejected.
Please update your TradingView ID and submit again for approval.

Best regards,
Team Wealthify"""

        msg.attach(MIMEText(body, 'plain'))
        server = smtplib.SMTP('smtpout.secureserver.net', 587)
        server.starttls()
        server.login(current_app.config['MAIL_USERNAME'], current_app.config['MAIL_PASSWORD'])
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        logger.error(f"Failed to send rejection email: {str(e)}")
        return False

def send_new_strategy_notification(user_email, strategy_name, description):
    """Send notification about new strategy to users"""
    try:
        # Only send notification if indicator is active
        script = Script.query.filter_by(name=strategy_name, is_active=True).first()
        if not script:
            return False

        msg = MIMEMultipart()
        msg['From'] = current_app.config['MAIL_USERNAME']
        msg['To'] = user_email
        msg['Subject'] = f'New Trading Indicator Available - {strategy_name}'

        body = f"""
Dear Trader,

We're excited to announce a new trading Indicator available on our platform!

🎯 Indicator Name: {strategy_name}

📊 Description:
{description}

Visit our platform to learn more about this Indicator and start optimizing your trading today!

Best regards,
Team Wealthify"""

        msg.attach(MIMEText(body, 'plain'))
        server = smtplib.SMTP('smtpout.secureserver.net', 587)
        server.starttls()
        server.login(current_app.config['MAIL_USERNAME'], current_app.config['MAIL_PASSWORD'])
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        logger.error(f"Failed to send new strategy notification: {str(e)}")
        return False



        body = f"""
Dear Sir/Madam,

Your access to the script "{script_name}" has been rejected.
Please update your TradingView ID and submit again for approval.

Best regards,
Team Wealthify"""

        msg.attach(MIMEText(body, 'plain'))

        try:
            mail_username = current_app.config.get('MAIL_USERNAME')
            mail_password = current_app.config.get('MAIL_PASSWORD')

            if not mail_username or not mail_password:
                logger.error("Missing SMTP credentials in configuration")
                return False

            server = smtplib.SMTP('smtpout.secureserver.net', 587)
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(mail_username, mail_password)
            text = msg.as_string()
            server.sendmail(current_app.config['MAIL_USERNAME'], user_email, text) # Changed to MAIL_USERNAME
            server.quit()
            logger.info(f"Rejection email sent to {user_email} for script {script_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to send rejection email: {str(e)}")
            return False

    except Exception as e:
        logger.error(f"Failed to send rejection email: {str(e)}")
        return False
def send_script_deactivation_notification(user_email, script_name):
    """Send notification when indicator is deactivated"""
    try:
        msg = MIMEMultipart()
        msg['From'] = current_app.config['MAIL_USERNAME']
        msg['To'] = user_email
        msg['Subject'] = f'Important Update - {script_name} Indicator Deactivated'

        body = f"""
Dear Trader,

We want to inform you that the Indicator "{script_name}" has been deactivated.

You can continue using the Indicator until your current subscription expires.

Best regards,
Team Wealthify"""

        msg.attach(MIMEText(body, 'plain'))
        server = smtplib.SMTP('smtpout.secureserver.net', 587)
        server.starttls()
        server.login(current_app.config['MAIL_USERNAME'], current_app.config['MAIL_PASSWORD'])
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        logger.error(f"Failed to send deactivation notification: {str(e)}")
        return False
