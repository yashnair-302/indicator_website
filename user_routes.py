import logging
import json
import razorpay
from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify, current_app
from flask_login import current_user, login_required
from app import db
from models import Script, Cart, CartItem, Order, OrderItem, UserScript
from forms import ProfileForm, TradingViewIDForm
from helpers import get_cart_items_count, get_cart_total, create_razorpay_order

# Set up logging
logger = logging.getLogger(__name__)

# Create blueprint
user_bp = Blueprint('user', __name__)

@user_bp.route('/dashboard')
@login_required
def dashboard():
    """User dashboard showing purchased scripts and approval status"""
    # Get scripts the user has purchased
    user_scripts = UserScript.query.filter_by(user_id=current_user.id).all()
    
    # Get pending approvals
    pending_approvals = UserScript.query.filter_by(
        user_id=current_user.id, 
        approval_status='pending'
    ).all()
    
    # Get approved scripts
    approved_scripts = UserScript.query.filter_by(
        user_id=current_user.id, 
        approval_status='approved'
    ).all()
    
    return render_template('user/dashboard.html', 
                          user_scripts=user_scripts,
                          pending_approvals=pending_approvals, 
                          approved_scripts=approved_scripts)

@user_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """User profile management"""
    form = ProfileForm(obj=current_user)
    
    if form.validate_on_submit():
        # Check current password if trying to change password
        if form.new_password.data:
            if not current_user.check_password(form.current_password.data):
                flash('Current password is incorrect', 'danger')
                return redirect(url_for('user.profile'))
            
            current_user.set_password(form.new_password.data)
        
        # Update other fields
        current_user.first_name = form.first_name.data
        current_user.last_name = form.last_name.data
        current_user.email = form.email.data
        current_user.tradingview_id = form.tradingview_id.data
        
        db.session.commit()
        flash('Profile updated successfully', 'success')
        return redirect(url_for('user.profile'))
    
    return render_template('user/profile.html', form=form)

@user_bp.route('/cart')
@login_required
def cart():
    """User's shopping cart"""
    # Get user's cart
    cart = Cart.query.filter_by(user_id=current_user.id).first()
    
    if not cart:
        # Create a cart if it doesn't exist
        cart = Cart(user_id=current_user.id)
        db.session.add(cart)
        db.session.commit()
    
    # Get cart items with script details
    cart_items = db.session.query(CartItem, Script).join(
        Script, CartItem.script_id == Script.id
    ).filter(CartItem.cart_id == cart.id).all()
    
    total = get_cart_total(cart.id)
    
    return render_template('user/cart.html', cart_items=cart_items, total=total)

@user_bp.route('/cart/add/<int:script_id>', methods=['POST'])
@login_required
def add_to_cart(script_id):
    """Add a script to cart"""
    script = Script.query.get_or_404(script_id)
    subscription_type = request.form.get('subscription_type', 'monthly')
    
    # Validate subscription type
    if subscription_type not in ['monthly', 'yearly']:
        subscription_type = 'monthly'
    
    cart = Cart.query.filter_by(user_id=current_user.id).first()
    
    if not cart:
        cart = Cart(user_id=current_user.id)
        db.session.add(cart)
        db.session.commit()
    
    # Check if script already in cart
    existing_item = CartItem.query.filter_by(
        cart_id=cart.id, 
        script_id=script_id
    ).first()
    
    if existing_item:
        # Update subscription type if it changed
        if existing_item.subscription_type != subscription_type:
            existing_item.subscription_type = subscription_type
            db.session.commit()
            flash(f'Subscription type updated to {subscription_type}', 'success')
        else:
            flash('This indicator is already in your cart', 'info')
    else:
        cart_item = CartItem(
            cart_id=cart.id, 
            script_id=script_id,
            subscription_type=subscription_type
        )
        db.session.add(cart_item)
        db.session.commit()
        flash('Resource added to cart', 'success')
    
    return redirect(url_for('user.cart'))

@user_bp.route('/cart/remove/<int:item_id>', methods=['POST'])
@login_required
def remove_from_cart(item_id):
    """Remove an item from cart"""
    cart_item = CartItem.query.get_or_404(item_id)
    
    # Ensure item belongs to current user's cart
    cart = Cart.query.filter_by(user_id=current_user.id).first()
    
    if cart and cart_item.cart_id == cart.id:
        db.session.delete(cart_item)
        db.session.commit()
        flash('Item removed from cart', 'success')
    else:
        flash('Not authorized to remove this item', 'danger')
    
    return redirect(url_for('user.cart'))

@user_bp.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    """Checkout process"""
    # Get user's cart
    cart = Cart.query.filter_by(user_id=current_user.id).first()
    
    if not cart:
        flash('Your cart is empty', 'info')
        return redirect(url_for('user.cart'))
    
    # Get cart items
    cart_items = db.session.query(CartItem, Script).join(
        Script, CartItem.script_id == Script.id
    ).filter(CartItem.cart_id == cart.id).all()
    
    if not cart_items:
        flash('Your cart is empty', 'info')
        return redirect(url_for('user.cart'))
    
    # Get total
    total = get_cart_total(cart.id)
    
    # Create Razorpay order
    if request.method == 'POST':
        try:
            # Create order in database first
            order = Order(
                user_id=current_user.id,
                total_amount=total,
                status='pending'
            )
            db.session.add(order)
            db.session.flush()  # Get order ID without committing
            
            # Add order items
            for cart_item, script in cart_items:
                # Get price based on subscription type
                if cart_item.subscription_type == 'yearly':
                    price = script.price_yearly or script.price * 10
                else:
                    price = script.price_monthly or script.price
                
                order_item = OrderItem(
                    order_id=order.id,
                    script_id=script.id,
                    price=price,
                    subscription_type=cart_item.subscription_type
                )
                db.session.add(order_item)
            
            # Create Razorpay order with improved response format
            razorpay_response = create_razorpay_order(order.id, total)
            
            # Update order with Razorpay order ID
            order.razorpay_order_id = razorpay_response['order_id']
            db.session.commit()
            
            logger.info(f"Order created successfully: {order.id}, Razorpay ID: {razorpay_response['order_id']}")
            
            # Return all necessary details for the Razorpay checkout
            return jsonify({
                'key_id': razorpay_response['key_id'],
                'order_id': razorpay_response['order_id'],
                'amount': razorpay_response['amount'],
                'currency': razorpay_response['currency']
            })
        
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Error creating order: {error_msg}")
            db.session.rollback()
            
            # Handle payment gateway issues with a user-friendly message
            # Do not expose detailed error information to the client
            return jsonify({
                'error': "We're experiencing technical difficulties with our payment system. Please try again later or contact support."
            }), 503  # Service Unavailable
    
    return render_template('user/checkout.html', cart_items=cart_items, total=total)

@user_bp.route('/payment/verify', methods=['POST'])
@login_required
def verify_payment():
    """Verify Razorpay payment and update order"""
    try:
        # Get payment verification data from request
        payment_data = request.json
        
        if not payment_data:
            return jsonify({'success': False, 'message': 'No payment data received'}), 400
        
        # Extract payment details exactly as provided in your example
        razorpay_payment_id = payment_data.get('razorpay_payment_id')
        razorpay_order_id = payment_data.get('razorpay_order_id')
        razorpay_signature = payment_data.get('razorpay_signature')
        # No plan field needed for our implementation
        
        logger.debug(f"Payment verification data received: {payment_data}")
        
        # Verify required fields are present
        if not (razorpay_order_id and razorpay_payment_id and razorpay_signature):
            return jsonify({'success': False, 'message': 'Incomplete payment data'}), 400
        
        # Initialize Razorpay client
        client = razorpay.Client(
            auth=(current_app.config['RAZORPAY_KEY_ID'], 
                  current_app.config['RAZORPAY_KEY_SECRET'])
        )
        
        # Verify signature with minimal parameters
        params_dict = {
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': razorpay_payment_id,
            'razorpay_signature': razorpay_signature
        }
        
        # Log the verification attempt
        logger.debug(f"Verifying payment signature: {params_dict}")
        
        # Verify the signature
        client.utility.verify_payment_signature(params_dict)
        logger.debug("Payment signature verified successfully")
        
        # Find and update order
        order = Order.query.filter_by(razorpay_order_id=razorpay_order_id).first()
        
        if not order:
            logger.error(f"Order not found for Razorpay order ID: {razorpay_order_id}")
            return jsonify({'success': False, 'message': 'Order not found'}), 404
        
        # Update order with payment details
        order.razorpay_payment_id = razorpay_payment_id
        order.status = 'completed'
        
        # Create UserScript entries for each script purchased
        for order_item in order.items:
            # Calculate expiration date based on subscription type
            expires_at = None
            from datetime import datetime, timedelta
            if order_item.subscription_type == 'yearly':
                expires_at = datetime.utcnow() + timedelta(days=365)
            else:  # monthly
                expires_at = datetime.utcnow() + timedelta(days=30)
                
            user_script = UserScript(
                user_id=current_user.id,
                script_id=order_item.script_id,
                order_id=order.id,
                approval_status='pending',
                tradingview_id=current_user.tradingview_id,
                subscription_type=order_item.subscription_type,
                expires_at=expires_at
            )
            db.session.add(user_script)
        
        # Empty the user's cart
        cart = Cart.query.filter_by(user_id=current_user.id).first()
        if cart:
            CartItem.query.filter_by(cart_id=cart.id).delete()
        
        # Commit all changes
        db.session.commit()
        logger.info(f"Payment verified successfully for order {order.id}, user {current_user.id}")

        try:
            # Send notification email to admin for each script purchased
            for order_item in order.items:
                script = Script.query.get(order_item.script_id)
                if not send_payment_notification_email(current_user.email, script.name, order.total_amount):
                    logger.error(f"Failed to send admin notification for order {order.id}, script {script.name}")
        except Exception as e:
            logger.error(f"Error sending admin notification email: {str(e)}")
            # Continue execution even if email fails
            
        return jsonify({
            'success': True, 
            'message': 'Payment verified successfully!',
            'redirect': url_for('user.dashboard')
        }), 200
    
    except Exception as e:
        logger.error(f"Payment verification error: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False, 
            'message': 'There was an issue verifying your payment. Please contact support for assistance.'
        }), 500

@user_bp.route('/purchases')
@login_required
def purchases():
    """View purchase history"""
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('user/purchases.html', orders=orders)

@user_bp.route('/submit-tradingview-id/<int:user_script_id>', methods=['GET', 'POST'])
@login_required
def submit_tradingview_id(user_script_id):
    """Submit or update TradingView ID for script approval"""
    user_script = UserScript.query.get_or_404(user_script_id)
    
    # Ensure user owns the user_script record
    if user_script.user_id != current_user.id:
        flash('Not authorized to update this script', 'danger')
        return redirect(url_for('user.dashboard'))
    
    form = TradingViewIDForm()
    
    if form.validate_on_submit():
        user_script.tradingview_id = form.tradingview_id.data
        
        # If user is updating after a rejection, set status back to pending
        if user_script.approval_status == 'rejected':
            user_script.approval_status = 'pending'
        
        db.session.commit()
        flash('TradingView ID submitted for approval', 'success')
        return redirect(url_for('user.dashboard'))
    
    form.tradingview_id.data = user_script.tradingview_id or current_user.tradingview_id
    script = Script.query.get(user_script.script_id)
    
    return render_template('user/tradingview_id_form.html', form=form, script=script, user_script=user_script)
