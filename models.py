from datetime import datetime
from app import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class User(UserMixin, db.Model):
    """User model for regular platform users"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    first_name = db.Column(db.String(64))
    last_name = db.Column(db.String(64))
    tradingview_id = db.Column(db.String(128), comment='TradingView Username')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    # Relationships
    orders = db.relationship('Order', backref='user', lazy=True)
    cart = db.relationship('Cart', backref='user', uselist=False, lazy=True)

    def set_password(self, password):
        """Set password hash"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Check if password is correct"""
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'

class Admin(UserMixin, db.Model):
    """Admin model for platform administrators"""
    __tablename__ = 'admins'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    def set_password(self, password):
        """Set password hash"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Check if password is correct"""
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        """Return the admin ID as a unicode string for Flask-Login"""
        return f"admin_{self.id}"

    def __repr__(self):
        return f'<Admin {self.username}>'

    @staticmethod
    def create_default_admin():
        """Create default admin user if not exists"""
        admin = Admin.query.filter_by(username="admin").first()
        if not admin:
            admin = Admin(username="admin", email="admin@example.com")
            admin.set_password("admin123")
            db.session.add(admin)
            db.session.commit()
            return admin
        return None

class Script(db.Model):
    """Model for trading scripts"""
    __tablename__ = 'scripts'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text)
    price_monthly = db.Column(db.Float, nullable=False)  # Monthly price in INR
    price_yearly = db.Column(db.Float, nullable=False)   # Yearly price in INR
    image_url = db.Column(db.String(256))
    features = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    # Relationships
    order_items = db.relationship('OrderItem', backref='script', lazy=True)
    cart_items = db.relationship('CartItem', backref='script', lazy=True)

    def __repr__(self):
        return f'<Script {self.name}>'

    def get_price(self, subscription_type):
        """Get price based on subscription type"""
        if subscription_type == 'yearly':
            return self.price_yearly
        return self.price_monthly

    def calculate_yearly_savings(self):
        """Calculate percentage savings for yearly subscription"""
        if not self.price_monthly or not self.price_yearly:
            return 0
            
        monthly_annual = self.price_monthly * 12
        if monthly_annual <= 0:  # Avoid division by zero
            return 0
            
        savings = ((monthly_annual - self.price_yearly) / monthly_annual) * 100
        return round(savings)  # Round to nearest integer

    def __repr__(self):
        return f'<Script {self.name}>'

class UserScript(db.Model):
    """Many-to-many relationship between users and their approved scripts"""
    __tablename__ = 'user_scripts'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    script_id = db.Column(db.Integer, db.ForeignKey('scripts.id'), nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    approval_status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    approved_at = db.Column(db.DateTime)
    tradingview_id = db.Column(db.String(128), comment='TradingView Username')
    subscription_type = db.Column(db.String(20), default='monthly')  # monthly or yearly
    expires_at = db.Column(db.DateTime)  # When subscription expires

    # Relationships
    user = db.relationship('User', backref=db.backref('user_scripts', lazy=True))
    script = db.relationship('Script', backref=db.backref('user_scripts', lazy=True))
    order = db.relationship('Order', backref=db.backref('user_scripts', lazy=True))

    def is_subscription_expired(self):
        """Check if the subscription has expired"""
        if not self.expires_at:
            return False
        return datetime.utcnow() > self.expires_at

    def __repr__(self):
        return f'<UserScript {self.user_id}:{self.script_id}>'

class Order(db.Model):
    """Order model for user purchases"""
    __tablename__ = 'orders'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    razorpay_order_id = db.Column(db.String(128))
    razorpay_payment_id = db.Column(db.String(128))
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, completed, failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    items = db.relationship('OrderItem', backref='order', lazy=True)

    def __repr__(self):
        return f'<Order {self.id}>'

class OrderItem(db.Model):
    """OrderItem model for items in an order"""
    __tablename__ = 'order_items'

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    script_id = db.Column(db.Integer, db.ForeignKey('scripts.id'), nullable=False)
    price = db.Column(db.Float, nullable=False)
    subscription_type = db.Column(db.String(20), default='monthly')  # monthly or yearly

    def __repr__(self):
        return f'<OrderItem {self.id}>'

class Cart(db.Model):
    """Cart model for user's shopping cart"""
    __tablename__ = 'carts'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    items = db.relationship('CartItem', backref='cart', lazy=True)

    def __repr__(self):
        return f'<Cart {self.id}>'

class CartItem(db.Model):
    """CartItem model for items in a cart"""
    __tablename__ = 'cart_items'

    id = db.Column(db.Integer, primary_key=True)
    cart_id = db.Column(db.Integer, db.ForeignKey('carts.id'), nullable=False)
    script_id = db.Column(db.Integer, db.ForeignKey('scripts.id'), nullable=False)
    subscription_type = db.Column(db.String(20), default='monthly')  # monthly or yearly

    def __repr__(self):
        return f'<CartItem {self.id}>'

class Contact(db.Model):
    """Contact model for contact form submissions"""
    __tablename__ = 'contacts'

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(64), nullable=False)
    last_name = db.Column(db.String(64), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Contact {self.email}>'