# Shop Management System

A comprehensive Flask-based e-commerce and inventory management system with admin and customer interfaces.

## Features

### Admin Features
- **Product Management**: Add, edit, delete products with image uploads
- **Stock Management**: Track inventory levels and stock entries/removals
- **Order Management**: View and manage customer orders
- **User Management**: Monitor registered users and their activity
- **Receipt System**: Generate and manage receipts
- **Scientific Calculator**: Built-in calculator for calculations

### Customer Features
- **Product Catalog**: Browse products by category
- **Shopping Cart**: Add items to cart and manage quantities
- **Order Placement**: Submit orders with customer details
- **User Registration/Login**: Secure authentication system
- **Profile Management**: Update personal information

### Technical Features
- **Image Upload**: Dynamic product image updates
- **Responsive Design**: Mobile-friendly interface
- **Real-time Updates**: Live inventory and order tracking
- **Secure Authentication**: Session-based login system
- **Database Integration**: SQLite database with SQLAlchemy ORM

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/shop-management-system.git
   cd shop-management-system
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   ```bash
   # Create .env file
   SECRET_KEY=your-secret-key-here
   TWILIO_ACCOUNT_SID=your-twilio-sid
   TWILIO_AUTH_TOKEN=your-twilio-token
   TWILIO_PHONE_NUMBER=your-twilio-number
   ```

5. **Initialize database**
   ```bash
   python app.py
   ```

6. **Run the application**
   ```bash
   python app.py
   ```

## Usage

### Admin Access
- Navigate to `/admin/login`
- Default admin credentials (change in production):
  - Username: `admin`
  - Password: `admin123`

### Customer Access
- Navigate to `/customer/login`
- Register new account or use existing credentials

## Project Structure

```
shop-management-system/
├── app.py                 # Main Flask application
├── config.py             # Configuration settings
├── models.py             # Database models
├── extensions.py         # Flask extensions
├── requirements.txt      # Python dependencies
├── templates/            # HTML templates
│   ├── admin/           # Admin interface templates
│   ├── customer/        # Customer interface templates
│   └── user/           # User interface templates
├── static/              # Static files (CSS, JS, images)
│   ├── css/
│   ├── uploads/        # Product images
│   └── admin/
├── instance/            # Database files
└── admin/              # Order and receipt data
```

## API Endpoints

### Admin Endpoints
- `GET/POST /admin/products` - Product management
- `POST /admin/products/<id>/image` - Update product image
- `POST /admin/products/delete/<id>` - Delete product
- `GET /admin/stock/entry` - Stock entry management
- `GET /admin/submitted_orders` - View orders

### Customer Endpoints
- `GET /api/products` - Get product catalog
- `POST /submit_order` - Submit customer order
- `GET /customer/dashboard` - Customer dashboard

## Deployment

### Heroku Deployment
1. Create `Procfile`:
   ```
   web: python app.py
   ```

2. Add Heroku buildpack:
   ```bash
   heroku buildpacks:set heroku/python
   ```

3. Deploy:
   ```bash
   git add .
   git commit -m "Initial deployment"
   git push heroku main
   ```

### Railway Deployment
1. Connect GitHub repository to Railway
2. Set environment variables in Railway dashboard
3. Deploy automatically

## Technologies Used

- **Backend**: Flask, SQLAlchemy, Flask-Login
- **Frontend**: HTML5, CSS3, JavaScript, Bootstrap
- **Database**: SQLite
- **Authentication**: Session-based with Flask-Login
- **File Upload**: Werkzeug secure filename handling
- **Styling**: Custom CSS with CSS variables

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support, email your-email@example.com or create an issue in the repository.
