import logging
from datetime import datetime
import os
from flask import Blueprint, render_template, request, flash, redirect, url_for, session, abort
from werkzeug.utils import secure_filename
from app import db
from models import Admin, User, Script, Order, UserScript
from forms import ScriptForm, ApprovalForm, AdminPasswordChangeForm
from helpers import admin_required, send_approval_email, send_new_strategy_notification, send_script_deactivation_notification

# Set up logging
logger = logging.getLogger(__name__)

# Create blueprint
admin_bp = Blueprint('admin', __name__)

# Import User model for notifications
from models import User

@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    """Admin dashboard with summary statistics"""
    # Get admin from session
    admin_id = session.get('admin_id')
    admin = Admin.query.get(admin_id)
    password_form = AdminPasswordChangeForm()

    if not admin:
        abort(403)

    # Get counts for dashboard
    user_count = User.query.count()
    script_count = Script.query.count()
    order_count = Order.query.filter_by(status='completed').count()
    pending_approvals = UserScript.query.filter_by(approval_status='pending').count()

    # Get recent orders
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()

    # Calculate total revenue
    total_revenue = db.session.query(db.func.sum(Order.total_amount)).filter_by(status='completed').scalar() or 0

    return render_template(
        'admin/dashboard.html',
        admin=admin,
        user_count=user_count,
        script_count=script_count,
        order_count=order_count,
        pending_approvals=pending_approvals,
        recent_orders=recent_orders,
        total_revenue=total_revenue,
        password_form=password_form
    )

@admin_bp.route('/change-password', methods=['POST'])
@admin_required
def change_password():
    """Handle admin password change"""
    form = AdminPasswordChangeForm()
    if form.validate_on_submit():
        admin = Admin.query.get(session.get('admin_id'))
        if admin and admin.check_password(form.current_password.data):
            admin.set_password(form.new_password.data)
            db.session.commit()
            flash('Password changed successfully', 'success')
        else:
            flash('Current password is incorrect', 'danger')
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/scripts')
@admin_required
def scripts():
    """List all scripts"""
    scripts = Script.query.all()
    return render_template('admin/scripts.html', scripts=scripts)

@admin_bp.route('/scripts/add', methods=['GET', 'POST'])
@admin_required
def add_script():
    """Add a new script"""
    form = ScriptForm()

    if form.validate_on_submit():
        image_url = ''
        if form.image.data:
            file = form.image.data
            # Generate unique filename based on script name and timestamp
            filename = secure_filename(f"{form.name.data.lower().replace(' ', '_')}_{int(datetime.utcnow().timestamp())}{os.path.splitext(file.filename)[1]}")
            upload_dir = os.path.join('static', 'uploads', 'scripts')
            os.makedirs(upload_dir, exist_ok=True)
            file_path = os.path.join(upload_dir, filename)
            file.save(file_path)
            image_url = f'/static/uploads/scripts/{filename}'
        elif form.image_url.data:
            image_url = form.image_url.data.strip()
            upload_dir = os.path.join('static', 'uploads', 'scripts')
            os.makedirs(upload_dir, exist_ok=True)
            file_path = os.path.join(upload_dir, filename)
            file.save(file_path)
            image_url = f'/static/uploads/scripts/{filename}'
            logger.info(f"Saved image to {file_path}")

        # Use existing image URL if no new image is provided
        if not image_url and script.image_url:
            image_url = script.image_url

        script = Script(
            name=form.name.data,
            description=form.description.data,
            price_monthly=form.price_monthly.data,
            price_yearly=form.price_yearly.data,
            image_url=image_url,
            features=form.features.data,
            is_active=form.is_active.data
        )

        db.session.add(script)
        db.session.commit()

        # Only send notifications if script is active
        if script.is_active:
            try:
                users = User.query.filter_by(is_active=True).all()
                for user in users:
                    try:
                        send_new_strategy_notification(user.email, script.name, script.description)
                        logger.info(f"Notification sent to {user.email}")
                    except Exception as e:
                        logger.error(f"Failed to send notification to {user.email}: {str(e)}")
            except Exception as e:
                logger.error(f"Error fetching users: {str(e)}")

        flash('Script added successfully', 'success')
        return redirect(url_for('admin.scripts'))

    return render_template('admin/add_script.html', form=form, title='Add New Script')

@admin_bp.route('/scripts/edit/<int:script_id>', methods=['GET', 'POST'])
@admin_required
def edit_script(script_id):
    """Edit an existing script"""
    script = Script.query.get_or_404(script_id)
    form = ScriptForm(obj=script)

    if form.validate_on_submit():
        script.name = form.name.data
        script.description = form.description.data
        script.price_monthly = form.price_monthly.data
        script.price_yearly = form.price_yearly.data

        if form.image.data:
            # Handle new image upload
            file = form.image.data
            if file.filename:  # Check if a file was actually selected
                filename = secure_filename(f"{form.name.data.lower().replace(' ', '_')}_{int(datetime.utcnow().timestamp())}{os.path.splitext(file.filename)[1]}")
                upload_dir = os.path.join('static', 'uploads', 'scripts')
                os.makedirs(upload_dir, exist_ok=True)
                file_path = os.path.join(upload_dir, filename)
                file.save(file_path)
                script.image_url = f'/static/uploads/scripts/{filename}'
                logger.info(f"New image uploaded: {filename}")
        if form.image_url.data:
            script.image_url = form.image_url.data.strip()
            logger.info(f"Image URL updated: {script.image_url}")

        script.features = form.features.data

        # Check script activation status change
        was_inactive = not script.is_active
        was_active = script.is_active
        script.is_active = form.is_active.data
        script.updated_at = datetime.utcnow()
        db.session.commit()

        # Send notifications for activation or deactivation
        if was_inactive and script.is_active:
            # Script being activated
            try:
                users = User.query.filter_by(is_active=True).all()
                for user in users:
                    try:
                        send_new_strategy_notification(user.email, script.name, script.description)
                        logger.info(f"Activation notification sent to {user.email}")
                    except Exception as e:
                        logger.error(f"Failed to send activation notification to {user.email}: {str(e)}")
            except Exception as e:
                logger.error(f"Error fetching users: {str(e)}")

        # Send notifications if script was active and is now being deactivated
        elif was_active and not script.is_active:
            try:
                # Get all active users
                users = User.query.filter_by(is_active=True).all()

                for user in users:
                    try:
                        send_script_deactivation_notification(
                            user.email,
                            script.name
                        )
                        logger.info(f"Deactivation notification sent to {user.email}")
                    except Exception as e:
                        logger.error(f"Failed to send deactivation notification to {user.email}: {str(e)}")
            except Exception as e:
                logger.error(f"Error fetching users: {str(e)}")

        flash('Script updated successfully', 'success')
        return redirect(url_for('admin.scripts'))

    return render_template('admin/edit_script.html', form=form, script=script)

@admin_bp.route('/scripts/delete/<int:script_id>', methods=['POST'])
@admin_required
def delete_script(script_id):
    """Delete a script permanently"""
    script = Script.query.get_or_404(script_id)

    # Delete the script
    db.session.delete(script)
    db.session.commit()

    flash('Script has been permanently deleted', 'success')
    return redirect(url_for('admin.scripts'))




@admin_bp.route('/users')
@admin_required
def users():
    """List all users"""
    users = User.query.all()
    return render_template('admin/users.html', users=users)

@admin_bp.route('/users/toggle/<int:user_id>', methods=['POST'])
@admin_required
def toggle_user(user_id):
    """Toggle user active status"""
    user = User.query.get_or_404(user_id)
    user.is_active = not user.is_active
    db.session.commit()

    status = 'activated' if user.is_active else 'deactivated'
    flash(f'User {user.username} has been {status}', 'success')
    return redirect(url_for('admin.users'))

@admin_bp.route('/orders')
@admin_required
def orders():
    """List all orders"""
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=orders)

@admin_bp.route('/approval-requests')
@admin_required
def approval_requests():
    """List all pending approval requests"""
    form = ApprovalForm()
    pending_requests = db.session.query(
        UserScript, User, Script
    ).join(
        User, UserScript.user_id == User.id
    ).join(
        Script, UserScript.script_id == Script.id
    ).filter(
        UserScript.approval_status == 'pending'
    ).all()

    return render_template('admin/approval_requests.html', pending_requests=pending_requests, form=form)

@admin_bp.route('/approve-script/<int:user_script_id>', methods=['POST'])
@admin_required
def approve_script(user_script_id):
    """Approve a user's script access"""
    user_script = UserScript.query.get_or_404(user_script_id)
    if 'approve' in request.form:
        user_script.approval_status = 'approved'
        user_script.approved_at = datetime.utcnow()

        # Get user and script details for email
        user = User.query.get(user_script.user_id)
        script = Script.query.get(user_script.script_id)

        # Send approval email
        if send_approval_email(user.email, script.name):
            flash('Script access approved and notification email sent', 'success')
        else:
            flash('Script access approved but failed to send notification email', 'warning')

        db.session.commit()
    elif 'reject' in request.form:
        user_script.approval_status = 'rejected'
        if send_rejection_email(user.email, script.name):
            flash('Script access rejected and notification email sent', 'warning')
        else:
            flash('Script access rejected but failed to send notification email', 'warning')
        db.session.commit()

    return redirect(url_for('admin.approval_requests'))