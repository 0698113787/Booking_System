# Wax My Next Door - Booking System

A comprehensive Flask-based booking management system for waxing services with admin dashboard, email notifications, and business hours management.

## 🌟 Features

### User Features
- **User Registration & Authentication**: Secure signup/login system with password hashing
- **Service Booking**: Book waxing appointments with date and time selection
- **Booking Management**: View all bookings (pending, approved, cancelled)
- **Real-time Availability**: See available time slots based on business hours
- **Email Notifications**: Receive confirmation and status update emails
- **One Booking Per Day**: System prevents multiple bookings on the same date

### Admin Features
- **Dashboard**: Overview of all bookings and statistics
- **Booking Management**: Approve or cancel bookings with email notifications
- **User Management**: View users, toggle admin status, delete accounts
- **Business Hours Settings**: Configure weekday and weekend operating hours
- **Advanced Reports**: 
  - Monthly booking trends
  - Service popularity analysis
  - Top customers
  - Day-of-week and time slot analytics
  - Conversion and cancellation rates
- **Email System**: Automated notifications to customers and admins

### Business Logic
- **Smart Validation**: 
  - Prevents double-booking time slots
  - One booking per customer per day
  - Business hours enforcement
- **Weekend Management**: Configure open/closed status for weekends
- **Time Slot Management**: Dynamic availability based on approved bookings

## 🚀 Installation

### Prerequisites
- Python 3.8+
- pip
- SQLite (included with Python)

### Setup Steps

1. **Clone the repository**
```bash
git clone <your-repository-url>
cd wax_booking_system
```

2. **Create virtual environment**
```bash
python -m venv env

# Windows
env\Scripts\activate

# macOS/Linux
source env/bin/activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure environment variables**

Create a `.env` file in the root directory:

```env
# Flask Configuration
SECRET_KEY=your-secret-key-here
FLASK_DEBUG=True
DATABASE_URL=sqlite:///wax_booking.db

# Email Configuration (Gmail example)
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-password

# Admin Email (receives booking notifications)
ADMIN_EMAIL=admin@yourdomain.com
```

**Important**: For Gmail, you need to use an [App Password](https://support.google.com/accounts/answer/185833) instead of your regular password.

5. **Initialize the database**
```bash
python app.py

python -m flask run
```

The application will automatically:
- Create database tables
- Initialize default business settings
- Create an admin account (username: `admin`, password: `admin123`)

6. **Run the application**
```bash
python app.py
```

Visit `http://localhost:5000` in your browser.

## 📁 Project Structure

```
wax_booking_system/
│
├── app.py                          # Main application file
├── requirements.txt                # Python dependencies
├── .env                           # Environment variables (create this)
├── wax_booking.db                 # SQLite database (auto-generated)
│
├── static/                        # Static assets
│   ├── images/
│   │   └── wax_wall.jpeg
│   ├── admin_navbar.css
│   ├── admin_settings.css
│   ├── admin_users.css
│   ├── admin.css
│   ├── booking.css
│   ├── home.css
│   ├── location.css
│   ├── login.css
│   ├── logout.css
│   ├── navbar.css
│   ├── signup.css
│   └── view_bookings.css
│
└── templates/                     # HTML templates
    ├── about.html
    ├── admin_manage_user.html
    ├── admin_navbar.html
    ├── admin_reports.html
    ├── admin_settings.html
    ├── admin_users.html
    ├── admin.html                 # Admin dashboard
    ├── booking.html
    ├── home.html
    ├── location.html
    ├── login.html
    ├── logout.html
    ├── navbar.html
    ├── signup.html
    └── view_bookings.html
```

## 🔧 Configuration

### Business Hours
Admins can configure:
- **Weekday Hours**: Opening and closing times for Monday-Friday
- **Weekend Status**: Closed, Open, or Saturday Only
- **Weekend Hours**: Separate opening and closing times for weekends

Access via: Admin Dashboard → Settings

### Email Settings
Configure in `.env` file:
- `MAIL_SERVER`: SMTP server address
- `MAIL_PORT`: SMTP port (587 for TLS)
- `MAIL_USERNAME`: Sender email address
- `MAIL_PASSWORD`: Email password or app password
- `ADMIN_EMAIL`: Email for receiving booking notifications

## 👥 Default Admin Account

**Username**: `admin`  
**Password**: `admin123`

⚠️ **Change this password immediately after first login!**

## 📧 Email Notifications

The system sends emails for:
- **Booking Confirmation**: Sent to customer when booking is submitted
- **Booking Approval**: Sent to customer when admin approves booking
- **Booking Cancellation**: Sent to customer when booking is cancelled
- **Admin Notifications**: Sent to admin for all booking activities

## 🗄️ Database Models

### User
- `id`: Primary key
- `username`: Unique username
- `email`: Unique email address
- `password_hash`: Hashed password
- `is_admin`: Admin flag
- `created_at`: Registration timestamp

### Booking
- `id`: Primary key
- `user_id`: Foreign key to User
- `service_type`: Type of service
- `booking_date`: Date of appointment
- `booking_time`: Time of appointment
- `status`: pending/approved/cancelled
- `created_at`: Booking creation timestamp

### BusinessSettings
- `id`: Primary key
- `setting_name`: Setting identifier
- `setting_value`: Setting value
- `updated_at`: Last update timestamp

## 🔒 Security Features

- Password hashing with Werkzeug
- Session-based authentication
- Login required decorators
- Admin-only route protection
- SQL injection prevention via SQLAlchemy ORM
- Input validation and sanitization

## 🚦 API Endpoints

### Public Routes
- `GET /` - Home/redirect
- `GET /signup` - Registration page
- `POST /signup` - User registration
- `GET /login` - Login page
- `POST /login` - User authentication
- `GET /logout` - User logout

### User Routes (Login Required)
- `GET /home` - User home page
- `GET /about` - About page
- `GET /location` - Location page
- `GET /booking` - Booking page
- `POST /booking` - Create booking
- `GET /user/view-bookings` - View user bookings
- `GET /user/cancel-booking/<id>` - Cancel pending booking

### Admin Routes (Admin Required)
- `GET /admin` - Admin dashboard
- `GET /admin/dashboard` - Dashboard overview
- `GET /admin/bookings` - Manage bookings
- `GET /admin/users` - Manage users
- `GET /admin/settings` - Business settings
- `POST /admin/settings/update` - Update settings
- `GET /admin/reports` - Analytics & reports
- `GET /admin/approve/<id>` - Approve booking
- `GET /admin/cancel/<id>` - Cancel booking
- `GET /admin/users/toggle_admin/<id>` - Toggle admin status
- `GET /admin/users/delete/<id>` - Delete user
- `GET /test-email` - Test email functionality
- `GET /admin/api/dashboard-data` - API for dashboard data

## 📊 Reports & Analytics

The admin reports section provides:
- Total users and bookings statistics
- Monthly booking trends
- Service popularity rankings
- Top customers by booking count
- Day-of-week booking patterns
- Peak booking hours
- Conversion and cancellation rates
- 30-day growth metrics

## 🐛 Troubleshooting

### Email Not Sending
1. Check `.env` file for correct credentials
2. For Gmail, ensure App Password is used
3. Verify email address format
4. Check console logs for detailed error messages
5. Test with `/test-email` route

### Booking Validation Issues
- Ensure business hours are configured
- Check if date is within operating hours
- Verify no conflicting bookings exist

## 📝 Development

### Adding New Services
Edit the booking form in `templates/booking.html` and update the service type options.

### Customizing Email Templates
Email templates are in the email sending functions in `app.py`:
- `send_booking_confirmation()`
- `send_customer_approval_email()`
- `send_customer_cancellation_email()`
- `send_admin_notification()`

## 📄 License

This project is proprietary software. All rights reserved.

## 👨‍💻 Author

Wax My Next Door Team

## 📞 Support

For support, email: vuyiswaandile176@gmail.com

---

**Version**: 1.0.0  
**Last Updated**: January 2026