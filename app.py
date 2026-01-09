from flask import Flask, render_template, request, redirect, url_for, flash, session,jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta, time
import os
import json
from functools import wraps
from dotenv import load_dotenv
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


# Load environment variables
load_dotenv()

app = Flask(__name__)

# Configuration from environment variables
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'fallback-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///wax_booking.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Email configuration with better error handling
app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT', 587))
app.config['MAIL_USE_TLS'] = os.getenv('MAIL_USE_TLS', 'True').lower() == 'true'
app.config['MAIL_USE_SSL'] = False
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')

# Admin email configuration - FIXED TO USE SEPARATE ADMIN EMAIL
ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', 'vuyiswaandile176@gmail.com')  # Admin EMAIL

# Debug email configuration
print("Email Configuration:")
print(f"MAIL_SERVER: {app.config['MAIL_SERVER']}")
print(f"MAIL_PORT: {app.config['MAIL_PORT']}")
print(f"MAIL_USE_TLS: {app.config['MAIL_USE_TLS']}")
print(f"MAIL_USERNAME (SMTP Sender): {app.config['MAIL_USERNAME']}")
print(f"ADMIN_EMAIL (Admin Notifications): {ADMIN_EMAIL}")
print(f"MAIL_PASSWORD: {'*' * len(app.config['MAIL_PASSWORD']) if app.config['MAIL_PASSWORD'] else 'NOT SET'}")

db = SQLAlchemy(app)
mail = Mail(app)

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    service_type = db.Column(db.String(100), nullable=False)
    booking_date = db.Column(db.Date, nullable=False)
    booking_time = db.Column(db.Time, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, approved, cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref=db.backref('bookings', lazy=True))

# NEW MODEL: Business Settings
class BusinessSettings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    setting_name = db.Column(db.String(50), unique=True, nullable=False)
    setting_value = db.Column(db.String(255), nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

# Helper functions for business settings
def get_business_setting(setting_name, default_value=None):
    """Get business setting from database"""
    setting = BusinessSettings.query.filter_by(setting_name=setting_name).first()
    return setting.setting_value if setting else default_value

def set_business_setting(setting_name, setting_value):
    """Set business setting in database"""
    setting = BusinessSettings.query.filter_by(setting_name=setting_name).first()
    if setting:
        setting.setting_value = setting_value
        setting.updated_at = datetime.utcnow()
    else:
        setting = BusinessSettings(setting_name=setting_name, setting_value=setting_value)
        db.session.add(setting)
    db.session.commit()

def get_business_hours():
    """Get current business hours configuration"""
    return {
        'opening_time': get_business_setting('opening_time', '09:00'),
        'closing_time': get_business_setting('closing_time', '17:00'),
        'weekend_status': get_business_setting('weekend_status', 'closed'),
        'weekend_opening_time': get_business_setting('weekend_opening_time', '10:00'),
        'weekend_closing_time': get_business_setting('weekend_closing_time', '15:00')
    }

def is_business_open_on_date(booking_date):
    """Check if business is open on given date"""
    settings = get_business_hours()
    weekday = booking_date.weekday()  # 0=Monday, 6=Sunday
    
    # Check if it's weekend (Saturday=5, Sunday=6)
    if weekday >= 5:
        return settings['weekend_status'] != 'closed'
    
    return True  # Open on weekdays

def get_operating_hours_for_date(booking_date):
    """Get operating hours for specific date"""
    settings = get_business_hours()
    weekday = booking_date.weekday()  # 0=Monday, 6=Sunday
    
    # Check if it's weekend (Saturday=5, Sunday=6)
    if weekday >= 5:
        if settings['weekend_status'] == 'closed':
            return None, None
        return settings['weekend_opening_time'], settings['weekend_closing_time']
    
    return settings['opening_time'], settings['closing_time']

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Admin required decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        user = User.query.get(session['user_id'])
        if not user.is_admin:
            flash('Access denied. Admin privileges required.', 'danger')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated_function

def send_email_flask_mail(to_email, subject, body, html_body=None):
    """Flask-Mail email sending as fallback"""
    try:
        print(f"=== SENDING EMAIL VIA FLASK-MAIL ===")
        print(f"TO: {to_email}")
        print(f"SUBJECT: {subject}")
        print(f"FROM: {app.config['MAIL_USERNAME']}")
        
        # Validate email configuration
        if not app.config['MAIL_USERNAME'] or not app.config['MAIL_PASSWORD']:
            print("ERROR: Email credentials not configured")
            return False
        
        if not to_email or '@' not in to_email:
            print(f"ERROR: Invalid recipient email: {to_email}")
            return False
        
        msg = Message(
            subject=subject,
            recipients=[to_email],
            sender=app.config['MAIL_USERNAME'],
            body=body
        )
        
        if html_body:
            msg.html = html_body
        
        mail.send(msg)
        print(f"✓ Email sent successfully to {to_email}")
        return True
        
    except Exception as e:
        print(f"✗ Failed to send email to {to_email}")
        print(f"Error details: {str(e)}")
        return False

def send_email(to_email, subject, body, html_body=None):
    """Main email sending function with fallback"""
    # Validate email address first
    if not to_email or '@' not in to_email or '.' not in to_email:
        print(f"ERROR: Invalid email address format: {to_email}")
        return False
    
    print(f"=== ATTEMPTING TO SEND EMAIL ===")
    print(f"Recipient: {to_email}")
    print(f"Subject: {subject}")
    
    # Use Flask-Mail
    return send_email_flask_mail(to_email, subject, body, html_body)

def send_admin_notification(booking, action):
    """Send notification to admin about booking actions - FIXED TO USE ADMIN EMAIL"""
    # Use the dedicated admin email from environment variables
    admin_email = ADMIN_EMAIL
    
    print(f"=== SENDING ADMIN NOTIFICATION ===")
    print(f"Admin Email (Recipient): {admin_email}")
    print(f"SMTP Sender Email: {app.config['MAIL_USERNAME']}")
    print(f"Action: {action}")
    print(f"Booking ID: {booking.id}")
    
    if not admin_email:
        print("ERROR: Admin email not configured in .env file")
        return False
    
    # Validate admin email format
    if '@' not in admin_email or '.' not in admin_email:
        print(f"ERROR: Invalid admin email format: {admin_email}")
        return False
    
    try:
        user = User.query.get(booking.user_id)
        if not user:
            print(f"ERROR: User with ID {booking.user_id} not found")
            return False
        
        subject = f"[ADMIN NOTIFICATION] Booking {action.title()} - {booking.service_type}"
        body = f"""
ADMIN NOTIFICATION - New Booking Activity

A booking has been {action}:

=== CUSTOMER DETAILS ===
Customer Name: {user.username}
Customer Email: {user.email}
Customer ID: {user.id}

=== BOOKING DETAILS ===
Service Type: {booking.service_type}
Date: {booking.booking_date.strftime('%A, %B %d, %Y')}
Time: {booking.booking_time.strftime('%I:%M %p')}
Status: {booking.status.upper()}
Booking Reference: #{booking.id}

=== ACTION DETAILS ===
Action Taken: {action.upper()}
Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

This is an automated notification for admin record keeping.

---
Wax My Next Door Admin System
"""
        
        html_body = f"""
<html>
<body style="font-family: Arial, sans-serif; line-height: 1.6;">
    <div style="background-color: #f4f4f4; padding: 20px;">
        <div style="background-color: white; padding: 20px; border-radius: 5px;">
            <h2 style="color: #333; border-bottom: 2px solid #007bff; padding-bottom: 10px;">
                📧 ADMIN NOTIFICATION - Booking {action.title()}
            </h2>
            
            <div style="background-color: #e9ecef; padding: 15px; border-radius: 5px; margin: 15px 0;">
                <p><strong>A booking has been {action}!</strong></p>
            </div>
            
            <h3 style="color: #007bff;">👤 Customer Details</h3>
            <ul style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid #007bff;">
                <li><strong>Name:</strong> {user.username}</li>
                <li><strong>Email:</strong> {user.email}</li>
                <li><strong>Customer ID:</strong> {user.id}</li>
            </ul>
            
            <h3 style="color: #007bff;">📅 Booking Details</h3>
            <ul style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid #28a745;">
                <li><strong>Service:</strong> {booking.service_type}</li>
                <li><strong>Date:</strong> {booking.booking_date.strftime('%A, %B %d, %Y')}</li>
                <li><strong>Time:</strong> {booking.booking_time.strftime('%I:%M %p')}</li>
                <li><strong>Status:</strong> <span style="color: {'green' if booking.status == 'approved' else 'red' if booking.status == 'cancelled' else 'orange'}; font-weight: bold;">{booking.status.upper()}</span></li>
                <li><strong>Booking Reference:</strong> #{booking.id}</li>
            </ul>
            
            <h3 style="color: #007bff;">⚡ Action Details</h3>
            <ul style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid #ffc107;">
                <li><strong>Action Taken:</strong> {action.upper()}</li>
                <li><strong>Timestamp:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</li>
            </ul>
            
            <div style="margin-top: 20px; padding: 15px; background-color: #d4edda; border: 1px solid #c3e6cb; border-radius: 5px;">
                <p style="margin: 0; color: #155724;"><strong>Note:</strong> This email means you have to login to the system and approve the customer</p>
            </div>
            
            <hr style="margin: 20px 0;">
            <p style="color: #6c757d; font-size: 14px; margin: 0;">
                <strong>Wax My Next Door Admin System</strong><br>
            </p>
        </div>
    </div>
</body>
</html>
"""
        
        # Send to the dedicated admin email address
        result = send_email(admin_email, subject, body, html_body)
        if result:
            print(f"✓ Admin notification sent successfully to {admin_email} for {action} booking")
        else:
            print(f"✗ Failed to send admin notification to {admin_email} for {action} booking")
        return result
        
    except Exception as e:
        print(f"ERROR in send_admin_notification: {str(e)}")
        return False

def send_booking_confirmation(booking):
    """Send booking confirmation to user"""
    try:
        user = User.query.get(booking.user_id)
        if not user:
            print(f"ERROR: User with ID {booking.user_id} not found")
            return False
        
        print(f"=== SENDING BOOKING CONFIRMATION ===")
        print(f"Booking ID: {booking.id}")
        print(f"User ID: {booking.user_id}")
        print(f"User Email: {user.email}")
        print(f"User Username: {user.username}")
        print(f"Service: {booking.service_type}")
        
        # Validate user email
        if not user.email or '@' not in user.email:
            print(f"ERROR: Invalid user email: {user.email}")
            return False
        
        subject = 'Booking Confirmation - Wax My Next Door'
        
        body = f"""
Dear {user.username},

Thank you for your booking request!

Booking Details:
Service: {booking.service_type}
Date: {booking.booking_date.strftime('%A, %B %d, %Y')}
Time: {booking.booking_time.strftime('%I:%M %p')}
Status: Pending
Booking Reference: #{booking.id}

Your booking is currently being reviewed and you will receive a confirmation email once approved.

Best regards,
Wax My Next Door Team

Contact: {ADMIN_EMAIL}
"""
        
        html_body = f"""
<html>
<body>
    <h2>Booking Confirmation</h2>
    <p>Dear <strong>{user.username}</strong>,</p>
    <p>Thank you for your booking request!</p>
    
    <h3>Booking Details:</h3>
    <ul>
        <li><strong>Service:</strong> {booking.service_type}</li>
        <li><strong>Date:</strong> {booking.booking_date.strftime('%A, %B %d, %Y')}</li>
        <li><strong>Time:</strong> {booking.booking_time.strftime('%I:%M %p')}</li>
        <li><strong>Status:</strong> <span style="color: orange;">Pending</span></li>
        <li><strong>Booking Reference:</strong> #{booking.id}</li>
    </ul>
    
    <p>Your booking is currently being reviewed and you will receive a confirmation email once approved.</p>
    
    <p>Best regards,<br>
    <strong>Wax My Next Door Team</strong></p>
    
    <p><small>Contact: {ADMIN_EMAIL}</small></p>
</body>
</html>
"""
        
        result = send_email(user.email, subject, body, html_body)
        print(f"Booking confirmation email result: {result}")
        return result
        
    except Exception as e:
        print(f"ERROR in send_booking_confirmation: {str(e)}")
        return False

def send_customer_approval_email(booking):
    """Send approval email to customer"""
    try:
        user = User.query.get(booking.user_id)
        if not user:
            print(f"ERROR: User with ID {booking.user_id} not found")
            return False
        
        print(f"=== SENDING CUSTOMER APPROVAL EMAIL ===")
        print(f"Booking ID: {booking.id}")
        print(f"User ID: {booking.user_id}")
        print(f"Customer Email: {user.email}")
        print(f"Customer Name: {user.username}")
        print(f"Service: {booking.service_type}")
        print(f"Date: {booking.booking_date}")
        print(f"Time: {booking.booking_time}")
        
        # Validate user email
        if not user.email or '@' not in user.email:
            print(f"ERROR: Invalid user email: {user.email}")
            return False
        
        subject = 'Booking Approved - Wax My Next Door'
        
        body = f"""
Dear {user.username},

Great news! Your booking has been APPROVED!

Booking Details:
Service: {booking.service_type}
Date: {booking.booking_date.strftime('%A, %B %d, %Y')}
Time: {booking.booking_time.strftime('%I:%M %p')}
Status: APPROVED
Booking Reference: #{booking.id}

Important Reminders:
- Please arrive 10 minutes early for your appointment
- Bring a valid ID
- If you need to reschedule, please contact us at least 24 hours in advance

We look forward to seeing you!

Best regards,
Wax My Next Door Team

Contact: {ADMIN_EMAIL}
"""
        
        html_body = f"""
<html>
<body>
    <h2 style="color: green;">Booking Approved!</h2>
    <p>Dear <strong>{user.username}</strong>,</p>
    <p>Great news! Your booking has been <strong>APPROVED</strong>!</p>
    
    <h3>Booking Details:</h3>
    <ul>
        <li><strong>Service:</strong> {booking.service_type}</li>
        <li><strong>Date:</strong> {booking.booking_date.strftime('%A, %B %d, %Y')}</li>
        <li><strong>Time:</strong> {booking.booking_time.strftime('%I:%M %p')}</li>
        <li><strong>Status:</strong> <span style="color: green; font-weight: bold;">APPROVED</span></li>
        <li><strong>Booking Reference:</strong> #{booking.id}</li>
    </ul>
    
    <h3>Important Reminders:</h3>
    <ul>
        <li>Please arrive 10 minutes early for your appointment</li>
        <li>Bring a valid ID</li>
        <li>If you need to reschedule, please contact us at least 24 hours in advance</li>
    </ul>
    
    <p>We look forward to seeing you!</p>
    
    <p>Best regards,<br>
    <strong>Wax My Next Door Team</strong></p>
    
    <p><small>Contact: {ADMIN_EMAIL}</small></p>
</body>
</html>
"""
        
        # Send email to customer's email address
        result = send_email(user.email, subject, body, html_body)
        print(f"Customer approval email sending result: {result}")
        return result
        
    except Exception as e:
        print(f"ERROR in send_customer_approval_email: {str(e)}")
        return False

def send_customer_cancellation_email(booking):
    """Send cancellation email to customer"""
    try:
        user = User.query.get(booking.user_id)
        if not user:
            print(f"ERROR: User with ID {booking.user_id} not found")
            return False
        
        print(f"=== SENDING CUSTOMER CANCELLATION EMAIL ===")
        print(f"Booking ID: {booking.id}")
        print(f"Customer Email: {user.email}")
        print(f"Customer Name: {user.username}")
        
        # Validate user email
        if not user.email or '@' not in user.email:
            print(f"ERROR: Invalid user email: {user.email}")
            return False
        
        subject = 'Booking Cancelled - Wax My Next Door'
        
        body = f"""
Dear {user.username},

We regret to inform you that your booking has been cancelled.

Cancelled Booking Details:
Service: {booking.service_type}
Date: {booking.booking_date.strftime('%A, %B %d, %Y')}
Time: {booking.booking_time.strftime('%I:%M %p')}
Status: CANCELLED
Booking Reference: #{booking.id}

We apologize for any inconvenience caused. Please feel free to book another appointment at your convenience.

If you have any questions, please don't hesitate to contact us.

Best regards,
Wax My Next Door Team

Contact: {ADMIN_EMAIL}
"""
        
        html_body = f"""
<html>
<body>
    <h2 style="color: red;">Booking Cancelled</h2>
    <p>Dear <strong>{user.username}</strong>,</p>
    <p>We regret to inform you that your booking has been cancelled.</p>
    
    <h3>Cancelled Booking Details:</h3>
    <ul>
        <li><strong>Service:</strong> {booking.service_type}</li>
        <li><strong>Date:</strong> {booking.booking_date.strftime('%A, %B %d, %Y')}</li>
        <li><strong>Time:</strong> {booking.booking_time.strftime('%I:%M %p')}</li>
        <li><strong>Status:</strong> <span style="color: red; font-weight: bold;">CANCELLED</span></li>
        <li><strong>Booking Reference:</strong> #{booking.id}</li>
    </ul>
    
    <p>We apologize for any inconvenience caused. Please feel free to book another appointment at your convenience.</p>
    
    <p>If you have any questions, please don't hesitate to contact us.</p>
    
    <p>Best regards,<br>
    <strong>Wax My Next Door Team</strong></p>
    
    <p><small>Contact: {ADMIN_EMAIL}</small></p>
</body>
</html>
"""
        
        result = send_email(user.email, subject, body, html_body)
        print(f"Customer cancellation email result: {result}")
        return result
        
    except Exception as e:
        print(f"ERROR in send_customer_cancellation_email: {str(e)}")
        return False

# Test email function - UPDATED TO SHOW EMAIL ROUTING
@app.route('/test-email')
@admin_required
def test_email():
    """Test email functionality"""
    test_recipient = request.args.get('email', ADMIN_EMAIL)  # Allow testing with different emails
    
    subject = "Test Email - Wax My Next Door"
    body = f"""
This is a test email sent to {test_recipient} to verify email functionality is working.

Email Configuration Test:
- SMTP Server: {app.config['MAIL_SERVER']}
- SMTP Sender: {app.config['MAIL_USERNAME']}
- Admin Email: {ADMIN_EMAIL}
- Test Recipient: {test_recipient}

If you receive this email, the email system is working correctly!
"""
    html_body = f"""
    <html>
    <body>
        <h2>Test Email - Email System Working!</h2>
        <p>This is a test email sent to <strong>{test_recipient}</strong> to verify email functionality is working.</p>
        
        <h3>Email Configuration Test:</h3>
        <ul>
            <li><strong>SMTP Server:</strong> {app.config['MAIL_SERVER']}</li>
            <li><strong>SMTP Sender:</strong> {app.config['MAIL_USERNAME']}</li>
            <li><strong>Admin Email:</strong> {ADMIN_EMAIL}</li>
            <li><strong>Test Recipient:</strong> {test_recipient}</li>
        </ul>
        
        <p style="color: green;"><strong>✓ If you receive this email, the email system is working correctly!</strong></p>
        <p>Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
    </body>
    </html>
    """
    
    if send_email(test_recipient, subject, body, html_body):
        flash(f'Test email sent successfully to {test_recipient}!', 'success')
    else:
        flash(f'Failed to send test email to {test_recipient}!', 'danger')
    
    return redirect(url_for('admin_dashboard'))

# Routes
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('login'))
    return redirect(url_for('signup'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['is_admin'] = user.is_admin
            flash('Login successful!', 'success')
            
            # Redirect admin users to admin dashboard, regular users to home
            if user.is_admin:
                return redirect(url_for('admin'))
            else:
                return redirect(url_for('home'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email'].strip().lower()  # Clean email input
        password = request.form['password']
        
        # Validate email format
        if not email or '@' not in email or '.' not in email:
            flash('Please enter a valid email address', 'danger')
            return render_template('signup.html')
        
        # Check if user already exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'danger')
            return render_template('signup.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
            return render_template('signup.html')
        
        # Create new user
        new_user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        print(f"New user registered: {username} with email: {email}")
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('signup.html')

@app.route('/home')
@login_required
def home():
    return render_template('home.html')

@app.route('/about')
@login_required
def about():
    return render_template('about.html')

@app.route('/location')
@login_required
def location():
    return render_template('location.html')

@app.route('/booking', methods=['GET', 'POST'])
@login_required
def booking():
    if request.method == 'POST':
        service_type = request.form['service_type']
        booking_date_str = request.form['booking_date']
        booking_time_str = request.form['booking_time']
        
        booking_date = datetime.strptime(booking_date_str, '%Y-%m-%d').date()
        booking_time = datetime.strptime(booking_time_str, '%H:%M').time()
        
        # NEW: Check business hours using admin settings
        if not is_business_open_on_date(booking_date):
            flash('We are closed on this date based on current business settings.', 'danger')
            return redirect(url_for('booking'))
        
        # NEW: Get operating hours for the selected date
        opening_time_str, closing_time_str = get_operating_hours_for_date(booking_date)
        if not opening_time_str or not closing_time_str:
            flash('We are closed on this date.', 'danger')
            return redirect(url_for('booking'))
        
        # Convert time strings to time objects for comparison
        opening_time = datetime.strptime(opening_time_str, '%H:%M').time()
        closing_time = datetime.strptime(closing_time_str, '%H:%M').time()
        
        # Check if time is within operating hours
        if booking_time < opening_time or booking_time >= closing_time:
            flash(f'Please choose a time between {opening_time_str} and {closing_time_str} for this date.', 'danger')
            return redirect(url_for('booking'))
        
        # NEW VALIDATION: Check if user already has a booking on the same date (any status except cancelled)
        existing_user_booking = Booking.query.filter_by(
            user_id=session['user_id'],
            booking_date=booking_date
        ).filter(Booking.status != 'cancelled').first()
        
        if existing_user_booking:
            flash('You can only book one appointment per day. You already have a booking on this date.', 'danger')
            return redirect(url_for('booking'))
        
        # Check if slot is already booked (approved bookings only)
        existing_booking = Booking.query.filter_by(
            booking_date=booking_date,
            booking_time=booking_time,
            status='approved'
        ).first()
        
        if existing_booking:
            flash('This time slot is already booked. Please choose another time.', 'danger')
            return redirect(url_for('booking'))
        
        # Create new booking
        new_booking = Booking(
            user_id=session['user_id'],
            service_type=service_type,
            booking_date=booking_date,
            booking_time=booking_time
        )
        
        db.session.add(new_booking)
        db.session.commit()
        
        print(f"New booking created: ID {new_booking.id}")
        
        # Send confirmation email to user
        user_email_sent = send_booking_confirmation(new_booking)
        
        # Send notification to admin
        admin_email_sent = send_admin_notification(new_booking, 'submitted')
        
        if user_email_sent:
            flash('Booking request submitted! Confirmation email sent.', 'success')
        else:
            flash('Booking request submitted! (Confirmation email failed - please check your email address)', 'warning')
        
        return redirect(url_for('home'))
    
    # Get business hours for the frontend
    business_hours = get_business_hours()
    
    # Get booked times for the frontend (only approved bookings)
    booked_times = {}
    try:
        booked_slots = Booking.query.filter_by(status='approved').all()
        for slot in booked_slots:
            if slot.booking_date and slot.booking_time:
                date_str = slot.booking_date.strftime('%Y-%m-%d')
                time_str = slot.booking_time.strftime('%H:%M')
                
                if date_str not in booked_times:
                    booked_times[date_str] = []
                booked_times[date_str].append(time_str)
    except Exception as e:
        print(f"Error processing booked times: {e}")
        booked_times = {}
    
    # Get user's existing bookings for the current date validation
    user_bookings = {}
    try:
        user_slots = Booking.query.filter_by(user_id=session['user_id']).filter(Booking.status != 'cancelled').all()
        for slot in user_slots:
            if slot.booking_date:
                date_str = slot.booking_date.strftime('%Y-%m-%d')
                user_bookings[date_str] = True
    except Exception as e:
        print(f"Error processing user bookings: {e}")
        user_bookings = {}
    
    return render_template('booking.html', booked_times=booked_times, user_bookings=user_bookings, business_hours=business_hours)

# UPDATED ADMIN ROUTES - Enhanced Admin Dashboard System

@app.route('/admin')
@admin_required
def admin():
    # Redirect to the new admin dashboard
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    """Main admin dashboard with overview statistics"""
    pending_bookings = Booking.query.filter_by(status='pending').all()
    approved_bookings = Booking.query.filter_by(status='approved').all()
    cancelled_bookings = Booking.query.filter_by(status='cancelled').all()
    
    # Get recent users (last 10)
    recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
    
    # Get total user count
    total_users = User.query.count()
    
    # Statistics for dashboard
    stats = {
        'total_bookings': len(pending_bookings) + len(approved_bookings) + len(cancelled_bookings),
        'pending_count': len(pending_bookings),
        'approved_count': len(approved_bookings),
        'cancelled_count': len(cancelled_bookings),
        'total_users': total_users
    }
    
    return render_template('admin.html', 
                         pending_bookings=pending_bookings,
                         approved_bookings=approved_bookings,
                         cancelled_bookings=cancelled_bookings,
                         recent_users=recent_users,
                         total_users=total_users,
                         stats=stats)

@app.route('/admin/bookings')
@admin_required
def admin_bookings():
    """Dedicated bookings management page"""
    pending_bookings = Booking.query.filter_by(status='pending').all()
    approved_bookings = Booking.query.filter_by(status='approved').all()
    cancelled_bookings = Booking.query.filter_by(status='cancelled').all()
    
    return render_template('admin_bookings.html', 
                         pending_bookings=pending_bookings,
                         approved_bookings=approved_bookings,
                         cancelled_bookings=cancelled_bookings)

@app.route('/admin/users')
@admin_required
def admin_users():
    """User management page"""
    users = User.query.order_by(User.created_at.desc()).all()
    
    # Add booking count for each user
    for user in users:
        user.booking_count = len(user.bookings)
    
    return render_template('admin_users.html', users=users)

@app.route('/admin/users/toggle_admin/<int:user_id>')
@admin_required
def toggle_admin(user_id):
    """Toggle user admin status"""
    user = User.query.get_or_404(user_id)
    
    # Prevent admin from removing their own admin status
    if user.id == session['user_id']:
        flash('You cannot modify your own admin status!', 'danger')
        return redirect(url_for('admin_users'))
    
    user.is_admin = not user.is_admin
    db.session.commit()
    
    status = 'Admin' if user.is_admin else 'User'
    flash(f'User {user.username} is now a {status}!', 'success')
    
    return redirect(url_for('admin_users'))

@app.route('/admin/users/delete/<int:user_id>')
@admin_required
def delete_user(user_id):
    """Delete user and their bookings"""
    user = User.query.get_or_404(user_id)
    
    # Prevent admin from deleting themselves
    if user.id == session['user_id']:
        flash('You cannot delete your own account!', 'danger')
        return redirect(url_for('admin_users'))
    
    # Delete user's bookings first (cascade)
    Booking.query.filter_by(user_id=user.id).delete()
    
    # Delete the user
    db.session.delete(user)
    db.session.commit()
    
    flash(f'User {user.username} has been deleted!', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/settings')
@admin_required
def admin_settings():
    """Admin settings page"""
    # Get current business settings
    business_hours = get_business_hours()
    
    return render_template('admin_settings.html', 
                         admin_email=ADMIN_EMAIL,
                         mail_server=app.config['MAIL_SERVER'],
                         mail_username=app.config['MAIL_USERNAME'],
                         business_hours=business_hours)

@app.route('/admin/settings/update', methods=['POST'])
@admin_required
def update_admin_settings():
    """Update admin settings"""
    try:
        # Get form data
        opening_time = request.form.get('opening_time', '09:00')
        closing_time = request.form.get('closing_time', '17:00')
        weekend_status = request.form.get('weekend_status', 'closed')
        weekend_opening_time = request.form.get('weekend_opening_time', '10:00')
        weekend_closing_time = request.form.get('weekend_closing_time', '15:00')
        
        # Validate time format
        try:
            datetime.strptime(opening_time, '%H:%M')
            datetime.strptime(closing_time, '%H:%M')
            datetime.strptime(weekend_opening_time, '%H:%M')
            datetime.strptime(weekend_closing_time, '%H:%M')
        except ValueError:
            flash('Invalid time format. Please use HH:MM format.', 'danger')
            return redirect(url_for('admin_settings'))
        
        # Save settings to database
        set_business_setting('opening_time', opening_time)
        set_business_setting('closing_time', closing_time)
        set_business_setting('weekend_status', weekend_status)
        set_business_setting('weekend_opening_time', weekend_opening_time)
        set_business_setting('weekend_closing_time', weekend_closing_time)
        
        # Create success message based on weekend status
        weekend_msg = {
            'closed': 'Closed on weekends',
            'open': 'Open on weekends',
            'saturday_only': 'Open on Saturday only'
        }.get(weekend_status, 'Weekend status updated')
        
        flash(f'Business settings updated successfully! Weekday hours: {opening_time}-{closing_time}, {weekend_msg}.', 'success')
        
    except Exception as e:
        print(f"Error updating business settings: {str(e)}")
        flash('Failed to update business settings. Please try again.', 'danger')
    
    return redirect(url_for('admin_settings'))

# ENHANCED ADMIN BOOKING MANAGEMENT ROUTES WITH NEW VALIDATIONS

@app.route('/admin/approve/<int:booking_id>')
@admin_required
def approve_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    
    # Check if booking is already approved or cancelled
    if booking.status != 'pending':
        flash(f'Booking is already {booking.status}!', 'warning')
        return redirect(url_for('admin_dashboard'))
    
    # NEW VALIDATION 1: Check if this time slot is already approved for another booking
    existing_approved_booking = Booking.query.filter(
        Booking.id != booking.id,  # Exclude current booking
        Booking.booking_date == booking.booking_date,
        Booking.booking_time == booking.booking_time,
        Booking.status == 'approved'
    ).first()
    
    if existing_approved_booking:
        existing_user = User.query.get(existing_approved_booking.user_id)
        flash(f'Sorry! This time slot ({booking.booking_date.strftime("%Y-%m-%d")} at {booking.booking_time.strftime("%H:%M")}) is already booked by {existing_user.username}. Please cancel this booking or ask the customer to choose another time.', 'danger')
        return redirect(url_for('admin_dashboard'))
    
    # NEW VALIDATION 2: Check if this user already has an approved booking on the same date
    existing_user_booking = Booking.query.filter(
        Booking.id != booking.id,  # Exclude current booking
        Booking.user_id == booking.user_id,
        Booking.booking_date == booking.booking_date,
        Booking.status == 'approved'
    ).first()
    
    if existing_user_booking:
        user = User.query.get(booking.user_id)
        flash(f'Sorry! {user.username} already has an approved booking on {booking.booking_date.strftime("%Y-%m-%d")} at {existing_user_booking.booking_time.strftime("%H:%M")}. A customer can only have one booking per day. Please cancel this booking.', 'danger')
        return redirect(url_for('admin_dashboard'))
    
    # Get user details for debugging
    user = User.query.get(booking.user_id)
    print(f"=== APPROVING BOOKING ===")
    print(f"Booking ID: {booking.id}")
    print(f"User ID: {user.id}")
    print(f"User Email: {user.email}")
    print(f"User Username: {user.username}")
    print(f"Admin Email: {ADMIN_EMAIL}")
    
    # All validations passed - approve the booking
    booking.status = 'approved'
    db.session.commit()
    
    # Send email to customer
    email_sent = send_customer_approval_email(booking)
    
    if email_sent:
        flash(f'Booking approved successfully! Confirmation email sent to {user.email}.', 'success')
        print(f"SUCCESS: Approval email sent to customer {user.email}")
    else:
        flash(f'Booking approved but failed to send email to {user.email}. Please contact customer directly.', 'warning')
        print(f"FAILED: Could not send approval email to customer {user.email}")
    
    # Send notification to admin about the approval
    send_admin_notification(booking, 'approved')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/cancel/<int:booking_id>')
@admin_required
def cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    
    # Check if booking is already cancelled
    if booking.status == 'cancelled':
        flash('Booking is already cancelled!', 'warning')
        return redirect(url_for('admin_dashboard'))
    
    # Get user details for debugging
    user = User.query.get(booking.user_id)
    print(f"=== CANCELLING BOOKING ===")
    print(f"Booking ID: {booking.id}")
    print(f"User Email: {user.email}")
    print(f"User Username: {user.username}")
    
    booking.status = 'cancelled'
    db.session.commit()
    
    # Send email to customer
    email_sent = send_customer_cancellation_email(booking)
    
    if email_sent:
        flash(f'Booking cancelled and notification email sent to {user.email}!', 'success')
        print(f"SUCCESS: Cancellation email sent to customer {user.email}")
    else:
        flash(f'Booking cancelled but failed to send email to {user.email}. Please contact customer directly.', 'warning')
        print(f"FAILED: Could not send cancellation email to customer {user.email}")
    
    # Send notification to admin about the cancellation
    send_admin_notification(booking, 'cancelled')
    
    return redirect(url_for('admin_dashboard'))


# Report route
@app.route('/admin/reports')
@admin_required
def admin_reports():
    """Enhanced admin reports with interactive visualizations and ML insights"""
    from sqlalchemy import func, extract, case
    
    # Basic statistics
    total_users = User.query.count()
    total_bookings = Booking.query.count()
    pending_bookings = Booking.query.filter_by(status='pending').count()
    approved_bookings = Booking.query.filter_by(status='approved').count()
    cancelled_bookings = Booking.query.filter_by(status='cancelled').count()
    
    # Monthly booking statistics for trends
    monthly_stats_raw = db.session.query(
        extract('month', Booking.created_at).label('month'),
        extract('year', Booking.created_at).label('year'),
        func.count(Booking.id).label('count'),
        func.count(case((Booking.status == 'approved', 1))).label('approved'),
        func.count(case((Booking.status == 'cancelled', 1))).label('cancelled'),
        func.count(case((Booking.status == 'pending', 1))).label('pending')
    ).group_by('year', 'month').order_by('year', 'month').all()
    
    # Convert to list of dicts
    monthly_stats = [
        {
            'month': int(row.month),
            'year': int(row.year),
            'count': row.count,
            'approved': row.approved,
            'cancelled': row.cancelled,
            'pending': row.pending
        }
        for row in monthly_stats_raw
    ]
    
    # Service popularity
    service_stats_raw = db.session.query(
        Booking.service_type,
        func.count(Booking.id).label('total'),
        func.count(case((Booking.status == 'approved', 1))).label('approved'),
        func.count(case((Booking.status == 'cancelled', 1))).label('cancelled')
    ).group_by(Booking.service_type).order_by(func.count(Booking.id).desc()).all()
    
    # Convert to list of dicts
    service_stats = [
        {
            'service_type': row.service_type,
            'total': row.total,
            'approved': row.approved,
            'cancelled': row.cancelled
        }
        for row in service_stats_raw
    ]
    
    # Top booking users
    top_users_raw = db.session.query(
        User.username,
        User.email,
        User.id,
        func.count(Booking.id).label('booking_count'),
        func.count(case((Booking.status == 'approved', 1))).label('approved_count')
    ).join(Booking, User.id == Booking.user_id)\
     .group_by(User.id, User.username, User.email)\
     .order_by(func.count(Booking.id).desc())\
     .limit(10).all()
    
    # Convert to list of dicts
    top_users = [
        {
            'username': row.username,
            'email': row.email,
            'id': row.id,
            'booking_count': row.booking_count,
            'approved_count': row.approved_count
        }
        for row in top_users_raw
    ]
    
    # Gender analysis - Extract from usernames or email patterns
    # This is a simplified approach - you might want to add a gender field to User model
    male_count = User.query.filter(User.username.like('%male%')).count()
    female_count = User.query.filter(User.username.like('%female%')).count()
    unknown_count = total_users - male_count - female_count
    
    # Day of week analysis
    day_of_week_stats_raw = db.session.query(
        extract('dow', Booking.booking_date).label('day'),
        func.count(Booking.id).label('count')
    ).group_by('day').order_by('day').all()
    
    # Convert day of week to names
    day_names = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
    day_stats = [
        {
            'day': day_names[int(row.day)],
            'count': row.count
        }
        for row in day_of_week_stats_raw
    ]
    
    # Time slot popularity
    time_slot_stats_raw = db.session.query(
        extract('hour', Booking.booking_time).label('hour'),
        func.count(Booking.id).label('count')
    ).group_by('hour').order_by('hour').all()
    
    # Convert to list of dicts
    time_slot_stats = [
        {
            'hour': int(row.hour),
            'count': row.count
        }
        for row in time_slot_stats_raw
    ]
    
    # Booking conversion rate
    conversion_rate = (approved_bookings / total_bookings * 100) if total_bookings > 0 else 0
    cancellation_rate = (cancelled_bookings / total_bookings * 100) if total_bookings > 0 else 0
    
    # Recent growth - last 30 days vs previous 30 days
    today = datetime.now().date()
    last_30_days = today - timedelta(days=30)
    previous_30_days = today - timedelta(days=60)
    
    recent_bookings = Booking.query.filter(Booking.created_at >= last_30_days).count()
    previous_bookings = Booking.query.filter(
        Booking.created_at >= previous_30_days,
        Booking.created_at < last_30_days
    ).count()
    
    growth_rate = ((recent_bookings - previous_bookings) / previous_bookings * 100) if previous_bookings > 0 else 0
    
    # Peak booking hours
    peak_hours_raw = db.session.query(
        extract('hour', Booking.booking_time).label('hour'),
        func.count(Booking.id).label('count')
    ).group_by('hour').order_by(func.count(Booking.id).desc()).limit(5).all()
    
    # Convert to list of dicts
    peak_hours = [
        {
            'hour': int(row.hour),
            'count': row.count
        }
        for row in peak_hours_raw
    ]
    
    return render_template('admin_reports.html',
                         total_users=total_users,
                         total_bookings=total_bookings,
                         pending_bookings=pending_bookings,
                         approved_bookings=approved_bookings,
                         cancelled_bookings=cancelled_bookings,
                         monthly_stats=monthly_stats,
                         service_stats=service_stats,
                         top_users=top_users,
                         male_count=male_count,
                         female_count=female_count,
                         unknown_count=unknown_count,
                         day_stats=day_stats,
                         time_slot_stats=time_slot_stats,
                         conversion_rate=round(conversion_rate, 2),
                         cancellation_rate=round(cancellation_rate, 2),
                         growth_rate=round(growth_rate, 2),
                         peak_hours=peak_hours,
                         recent_bookings=recent_bookings)

# API endpoint for real-time data updates
@app.route('/admin/api/dashboard-data')
@admin_required
def dashboard_data():
    """API endpoint for fetching dashboard data dynamically"""
    data = {
        'total_users': User.query.count(),
        'total_bookings': Booking.query.count(),
        'pending': Booking.query.filter_by(status='pending').count(),
        'approved': Booking.query.filter_by(status='approved').count(),
        'cancelled': Booking.query.filter_by(status='cancelled').count()
    }
    return jsonify(data)


# User Booking Management Routes
@app.route('/user/view-bookings')
@login_required
def view_bookings():
    """View all bookings for the logged-in user"""
    user_id = session['user_id']
    
    # Get all bookings for this user, ordered by date (newest first)
    all_bookings = Booking.query.filter_by(user_id=user_id)\
                                .order_by(Booking.booking_date.desc(), Booking.booking_time.desc())\
                                .all()
    
    # Count bookings by status
    pending_count = sum(1 for b in all_bookings if b.status == 'pending')
    approved_count = sum(1 for b in all_bookings if b.status == 'approved')
    cancelled_count = sum(1 for b in all_bookings if b.status == 'cancelled')
    total_count = len(all_bookings)
    
    return render_template('view_bookings.html',
                         bookings=all_bookings,
                         pending_count=pending_count,
                         approved_count=approved_count,
                         cancelled_count=cancelled_count,
                         total_count=total_count)

@app.route('/user/cancel-booking/<int:booking_id>')
@login_required
def user_cancel_booking(booking_id):
    """Allow user to cancel their own pending booking"""
    booking = Booking.query.get_or_404(booking_id)
    
    # Security check: Make sure the booking belongs to the logged-in user
    if booking.user_id != session['user_id']:
        flash('You do not have permission to cancel this booking.', 'danger')
        return redirect(url_for('view_bookings'))
    
    # Check if booking is already cancelled
    if booking.status == 'cancelled':
        flash('This booking is already cancelled.', 'warning')
        return redirect(url_for('view_bookings'))
    
    # Check if booking is approved
    if booking.status == 'approved':
        flash('Cannot cancel approved bookings. Please contact admin for assistance.', 'warning')
        return redirect(url_for('view_bookings'))
    
    # Only allow cancellation of pending bookings
    if booking.status == 'pending':
        booking.status = 'cancelled'
        db.session.commit()
        
        # Send cancellation notification to admin
        send_admin_notification(booking, 'cancelled by user')
        
        flash('Your booking has been cancelled successfully.', 'success')
    else:
        flash('This booking cannot be cancelled.', 'warning')
    
    return redirect(url_for('view_bookings'))

@app.route('/logout')
def logout():
    session.clear()
    return render_template('logout.html')

# Create database tables
with app.app_context():
    db.create_all()
    
    # Initialize default business settings if they don't exist
    if not BusinessSettings.query.filter_by(setting_name='opening_time').first():
        default_settings = [
            ('opening_time', '09:00'),
            ('closing_time', '17:00'),
            ('weekend_status', 'closed'),
            ('weekend_opening_time', '10:00'),
            ('weekend_closing_time', '15:00')
        ]
        
        for setting_name, setting_value in default_settings:
            setting = BusinessSettings(setting_name=setting_name, setting_value=setting_value)
            db.session.add(setting)
        
        db.session.commit()
        print("Default business settings initialized")
    
    # Create admin user if not exists
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            email=os.getenv('MAIL_USERNAME', 'Ayandiswa@gmail.com'),
            password_hash=generate_password_hash('admin123'),
            is_admin=True
        )
        db.session.add(admin)
        db.session.commit()

if __name__ == '__main__':
    
    app.run(debug=os.getenv('FLASK_DEBUG', 'True').lower() == 'true')