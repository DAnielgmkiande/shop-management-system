# app.py
# Flask and related imports
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# Local imports
from models import db, Admin, User, Product, Receipt, Customer

# Standard library imports
from datetime import datetime
from threading import Lock
import sqlite3
import os
import math

# ------------------------
# Flask App Configuration
# ------------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'

# Define consistent database path
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, 'instance')
os.makedirs(INSTANCE_DIR, exist_ok=True)

DB_PATH = os.path.join(INSTANCE_DIR, 'store.db')

app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Uploads - Move to static directory so Flask can serve them
UPLOAD_DIR = os.path.join(BASE_DIR, 'static', 'uploads', 'products')
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_DIR
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

# ------------------------
# Initialize Flask-Login
# ------------------------
db.init_app(app)
login_manager = LoginManager()
login_manager.login_view = 'admin_login'
login_manager.init_app(app)

# ------------------------
# Logged-in Users Tracker
# ------------------------
logged_in_users = set()
logged_in_users_lock = Lock()

def add_logged_in_user(user_id):
    with logged_in_users_lock:
        logged_in_users.add(user_id)

def remove_logged_in_user(user_id):
    with logged_in_users_lock:
        logged_in_users.discard(user_id)

def get_logged_in_users():
    with logged_in_users_lock:
        return set(logged_in_users)

@login_manager.user_loader
def load_user(user_id):
    try:
        uid = int(user_id)
    except Exception:
        return None
    admin = db.session.get(Admin, uid)
    if admin:
        return admin
    return db.session.get(User, uid)

# ------------------------
# Helper Functions
# ------------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db_connection():
    """Ensures customer data uses the same store.db file."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Creates customers table in the same unified database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT NOT NULL,
        password TEXT NOT NULL,
        phone TEXT
    )
    """)
    conn.commit()
    conn.close()

# ------------------------
# In-Memory Order Storage
# ------------------------
submitted_orders = []
session_customer = {
    "name": "Demo Customer",
    "ward": "Demo Ward",
    "county": "Demo County",
    "phone": "0712345678"
}

# ------------------------
# ROUTES
# ------------------------
@app.route('/')
def home():
    return render_template("home.html")

# --- Submit Order ---
@app.route('/submit_order', methods=['POST'])
def submit_order():
    import json
    
    data = request.get_json() or request.form or {}
    customer_name = data.get('customer', {}).get('name', session_customer.get("name", "Unknown"))
    phone = data.get('customer', {}).get('phone', session_customer.get("phone", ""))
    email = data.get('customer', {}).get('email', "")
    items = data.get("items", [])

    if not items:
        return jsonify({"success": False, "message": "No items submitted"})

    total_amount = sum([float(i.get("price", 0)) for i in items])
    order = {
        "id": len(submitted_orders) + 1,
        "orderId": data.get('orderId', f"ORD-{datetime.now().strftime('%Y%m%d-%H%M%S')}"),
        "customer": customer_name,
        "phone": phone,
        "email": email,
        "items": items,
        "total_items": len(items),
        "total_amount": total_amount,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    
    # Save to in-memory list (existing functionality)
    submitted_orders.append(order)
    
    # Save to admin folder
    try:
        admin_orders_dir = os.path.join(BASE_DIR, 'admin', 'submitted_orders')
        os.makedirs(admin_orders_dir, exist_ok=True)
        
        filename = f"order-{order['orderId']}.json"
        filepath = os.path.join(admin_orders_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(order, f, indent=2, ensure_ascii=False)
            
        print(f"Order saved to: {filepath}")
        
    except Exception as e:
        print(f"Error saving order to file: {e}")
        # Continue execution even if file save fails
    
    return jsonify({"success": True, "message": "Order submitted successfully!", "order_id": order["id"]})

# --- Products API ---
@app.route('/api/products')
def get_products():
    products = Product.query.all()
    print(f"Found {len(products)} products in database")
    product_list = []
    for p in products:
        img = getattr(p, 'image_filename', '')
        image_url = url_for('static', filename=f'uploads/products/{img}', _external=True) if img else ''
        product_data = {
            "id": p.id,
            "name": p.name,
            "category": p.category or 'Other',
            "price": float(p.price),
            "description": p.description,
            "image": image_url
        }
        product_list.append(product_data)
        print(f"Product: {product_data}")
    return jsonify({"products": product_list})

# --- Stock API for Receipt System ---
@app.route('/api/stock')
def get_stock():
    """API endpoint to get stock data for receipt system"""
    products = Product.query.all()
    stock_list = []
    for p in products:
        stock_data = {
            "id": p.id,
            "description": p.name,  # Using name as description for receipt system
            "category": p.category or 'Other',
            "quantity": getattr(p, 'quantity', 0) or 0,  # Default to 0 if no quantity
            "unit_price": float(p.price),
            "unit": "pcs"  # Default unit, can be customized later
        }
        stock_list.append(stock_data)
    return jsonify(stock_list)

# --- Stock Entry Submission API ---
@app.route('/api/submit_stock_items', methods=['POST'])
@login_required
def submit_stock_items():
    """API endpoint to submit stock items from stock entry form"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "message": "No data received"}), 400
        
        items = data.get('items', [])
        if not items:
            return jsonify({"success": False, "message": "No items to submit"}), 400
        
        submitted_count = 0
        for item in items:
            description = item.get('description', '').strip()
            quantity = int(item.get('quantity', 0))
            unit = item.get('unit', '').strip()
            price = float(item.get('price', 0))
            category = item.get('category', 'Other').strip()
            
            if not description or quantity <= 0 or price <= 0:
                continue
            
            # Check if product already exists
            existing_product = Product.query.filter_by(name=description).first()
            
            if existing_product:
                # Update existing product
                existing_product.quantity = (existing_product.quantity or 0) + quantity
                existing_product.price = price
                existing_product.category = category
                print(f"Updated existing product: {description}")
            else:
                # Create new product
                new_product = Product(
                    name=description,
                    category=category,
                    price=price,
                    quantity=quantity,
                    description=f"{description} - {unit}",
                    image_filename=''  # No image for stock entries
                )
                db.session.add(new_product)
                print(f"Created new product: {description}")
            
            submitted_count += 1
        
        db.session.commit()
        
        return jsonify({
            "success": True, 
            "message": f"Successfully submitted {submitted_count} items to stock database."
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"Error submitting stock items: {e}")
        return jsonify({"success": False, "message": f"Error saving stock items: {str(e)}"}), 500

# --- Receipt Submission API ---
@app.route('/api/submit_receipt', methods=['POST'])
@login_required
def submit_receipt():
    """API endpoint to submit receipt and update stock"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "message": "No data received"}), 400
        
        receipt_number = data.get('receiptNumber', '0000')
        customer_name = data.get('customerName', '')
        served_by = data.get('servedBy', '')
        items = data.get('items', [])
        grand_total = data.get('grandTotal', 0)
        date = data.get('date', '')
        time = data.get('time', '')
        
        if not items:
            return jsonify({"success": False, "message": "No items in receipt"}), 400
        
        # Update stock quantities
        for item in items:
            product_id = item.get('product_id')
            quantity_sold = item.get('quantity', 0)
            
            if product_id and quantity_sold > 0:
                product = Product.query.get(product_id)
                if product:
                    current_quantity = getattr(product, 'quantity', 0) or 0
                    new_quantity = max(0, current_quantity - quantity_sold)
                    product.quantity = new_quantity
                    print(f"Updated {product.name}: {current_quantity} -> {new_quantity}")
        
        # Save receipt to database
        receipt = Receipt(
            items_count=len(items),
            submitted_by=served_by,
            items=str(items)  # Store as JSON string
        )
        db.session.add(receipt)
        db.session.commit()
        
        # Also record in stock removal system
        record_receipt_in_stock_removal(receipt_number, customer_name, served_by, items, grand_total, date, time)
        
        return jsonify({
            "success": True, 
            "message": f"Receipt {receipt_number} saved successfully. Stock updated."
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"Error submitting receipt: {e}")
        return jsonify({"success": False, "message": f"Error saving receipt: {str(e)}"}), 500

def record_receipt_in_stock_removal(receipt_number, customer_name, served_by, items, grand_total, date, time):
    """Record receipt data in stock removal system for tracking"""
    try:
        # Create a stock removal record for the receipt
        stock_removal_data = {
            "id": f"RCPT-{receipt_number}",
            "date": f"{date} {time}",
            "customer_name": customer_name,
            "served_by": served_by,
            "items": items,
            "grand_total": grand_total,
            "type": "receipt_sale",
            "status": "completed"
        }
        
        # Save to a dedicated receipts file in admin folder
        import json
        receipts_dir = os.path.join(BASE_DIR, 'admin', 'submitted_receipts')
        os.makedirs(receipts_dir, exist_ok=True)
        
        filename = f"receipt-{receipt_number}.json"
        filepath = os.path.join(receipts_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(stock_removal_data, f, indent=2, ensure_ascii=False)
            
        print(f"Receipt recorded in stock removal system: {filepath}")
        
        # Also save a detailed copy under admin/stock
        try:
            stock_dir = os.path.join(BASE_DIR, 'admin', 'stock')
            os.makedirs(stock_dir, exist_ok=True)
            detailed = {
                "receipt_number": receipt_number,
                "date": date,
                "time": time,
                "customer_name": customer_name,
                "served_by": served_by,
                "items": items,
                "grand_total": grand_total
            }
            detailed_path = os.path.join(stock_dir, f"receipt-{receipt_number}.json")
            with open(detailed_path, 'w', encoding='utf-8') as df:
                json.dump(detailed, df, indent=2, ensure_ascii=False)
            print(f"Detailed receipt saved under admin/stock: {detailed_path}")
        except Exception as e:
            print(f"Error saving detailed receipt under admin/stock: {e}")
        
    except Exception as e:
        print(f"Error recording receipt in stock removal: {e}")

# --- API to get submitted receipts for stock removal ---
@app.route('/api/receipts')
@login_required
def get_submitted_receipts():
    """API endpoint to get submitted receipts for stock removal view"""
    try:
        import json
        import glob
        
        receipts_data = []
        receipts_dir = os.path.join(BASE_DIR, 'admin', 'submitted_receipts')
        
        if os.path.exists(receipts_dir):
            receipt_files = glob.glob(os.path.join(receipts_dir, 'receipt-*.json'))
            
            for filepath in sorted(receipt_files, key=os.path.getmtime, reverse=True):
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        receipt = json.load(f)
                    
                    receipts_data.append({
                        "id": receipt.get('id', 'N/A'),
                        "date": receipt.get('date', 'N/A'),
                        "customer_name": receipt.get('customer_name', 'Unknown'),
                        "served_by": receipt.get('served_by', 'Unknown'),
                        "items_count": len(receipt.get('items', [])),
                        "grand_total": receipt.get('grand_total', 0),
                        "type": receipt.get('type', 'receipt_sale'),
                        "status": receipt.get('status', 'completed')
                    })
                    
                except Exception as e:
                    print(f"Error reading receipt file {filepath}: {e}")
                    continue
        
        return jsonify(receipts_data)
        
    except Exception as e:
        print(f"Error getting submitted receipts: {e}")
        return jsonify([])

# --- API to get detailed receipt information ---
@app.route('/api/receipt-details/<receipt_id>')
@login_required
def get_receipt_details(receipt_id):
    """API endpoint to get detailed receipt information"""
    try:
        import json
        
        receipts_dir = os.path.join(BASE_DIR, 'admin', 'submitted_receipts')
        filename = f"receipt-{receipt_id.replace('RCPT-', '')}.json"
        filepath = os.path.join(receipts_dir, filename)
        
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                receipt = json.load(f)
            return jsonify(receipt)
        else:
            return jsonify({"error": "Receipt not found"}), 404
            
    except Exception as e:
        print(f"Error getting receipt details: {e}")
        return jsonify({"error": "Error loading receipt details"}), 500

# --- Admin Registration/Login/Reset ---
@app.route('/admin/register', methods=['GET', 'POST'])
def admin_register():
    if request.method == 'POST':
        username = request.form.get('username')
        first_name = request.form.get('first_name')
        second_name = request.form.get('second_name')
        email = request.form.get('email')
        password_raw = request.form.get('password')

        # Basic validation
        if not all([username, first_name, second_name, email, password_raw]):
            flash("All fields are required.", "danger")
            return redirect(url_for('admin_register'))

        # Check duplicates
        if Admin.query.filter_by(username=username).first() or Admin.query.filter_by(email=email).first():
            flash("Username or Email already exists.", "danger")
            return redirect(url_for('admin_register'))

        # Hash password
        password = generate_password_hash(password_raw)

        # Create admin record
        new_admin = Admin(
            username=username,
            first_name=first_name,
            second_name=second_name,
            email=email,
            password=password
        )

        try:
            db.session.add(new_admin)
            db.session.commit()
            flash("Admin registered successfully!", "success")
            return redirect(url_for('admin_login'))
        except Exception as e:
            db.session.rollback()
            flash(f"Error creating admin: {str(e)}", "danger")
            return redirect(url_for('admin_register'))

    return render_template('admin/admin_register.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password, password):
            login_user(admin)
            try:
                admin.last_login = datetime.utcnow()
                db.session.commit()
            except Exception:
                db.session.rollback()
            add_logged_in_user(admin.id)
            flash('Login successful!', 'success')
            return redirect(url_for('admin_dashboard'))
        flash('Invalid credentials', 'danger')
    return render_template('admin/admin_login.html')

@app.route('/admin/reset-password', methods=['GET', 'POST'])
def admin_reset_password():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        new_password = request.form['new_password']
        confirm = request.form['confirm_password']
        admin = Admin.query.filter_by(username=username, email=email).first()
        if not admin:
            flash('Admin not found.', 'danger')
        elif new_password != confirm:
            flash('Passwords do not match.', 'danger')
        else:
            admin.password = generate_password_hash(new_password)
            db.session.commit()
            flash('Password reset successful.', 'success')
            return redirect(url_for('admin_login'))
    return render_template('admin/admin_reset_password.html')

# --- Admin Dashboard ---
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    return render_template('admin/admin_dashboard.html')

# --- User Management ---
@app.route('/admin/users')
@login_required
def user_management():
    users = User.query.all()
    logged_in_ids = get_logged_in_users()
    def fmt(dt):
        try:
            return dt.strftime('%Y-%m-%d %H:%M:%S') if dt else ''
        except Exception:
            return ''
    user_list = [{
        'username': u.username,
        'status': 'logged in' if u.id in logged_in_ids else 'registered',
        'orders_placed': getattr(u, 'orders_placed', ''),
        'cancelled_orders': getattr(u, 'cancelled_orders', ''),
        'login_time': fmt(getattr(u, 'last_login', None)),
        'logout_time': fmt(getattr(u, 'last_logout', None))
    } for u in users]
    return render_template('admin/user_management.html', users=user_list)

# --- Products Management ---
@app.route('/admin/products', methods=['GET', 'POST'])
@login_required
def view_products():
    if request.method == 'POST':
        print("Received POST request to add product")
        name = request.form.get('name')
        category = request.form.get('category', 'Other')
        price = float(request.form.get('price', 0))
        description = request.form.get('description')
        file = request.files.get('image')
        
        print(f"Product data: name={name}, category={category}, price={price}, description={description}")
        print(f"File: {file.filename if file else 'None'}")
        
        if not (file and allowed_file(file.filename)):
            print("Invalid image file")
            flash('Invalid image file', 'danger')
            return redirect(url_for('view_products'))
        else:
            try:
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                print(f"File saved to: {filepath}")
                
                product = Product(name=name, category=category, price=price, description=description, image_filename=filename)
                db.session.add(product)
                db.session.commit()
                print("Product saved to database successfully")
                flash('Product added successfully!', 'success')
                return redirect(url_for('view_products'))
            except Exception as e:
                print(f"Error saving product: {e}")
                flash(f'Error adding product: {str(e)}', 'danger')
                return redirect(url_for('view_products'))
    
    products = Product.query.all()
    # Convert Product objects to dictionaries for JSON serialization
    products_data = []
    for product in products:
        product_dict = {
            'id': product.id,
            'name': product.name,
            'category': product.category or 'Other',
            'price': float(product.price),
            'description': product.description,
            'image_filename': product.image_filename or '',
            'quantity': getattr(product, 'quantity', 0) or 0
        }
        products_data.append(product_dict)
    
    return render_template('admin/products.html', products=products_data)

@app.route('/admin/products/delete/<int:pid>', methods=['POST'])
@login_required
def delete_product(pid):
    product = Product.query.get_or_404(pid)
    db.session.delete(product)
    db.session.commit()
    flash('Product deleted successfully!', 'success')
    return redirect(url_for('view_products'))

# --- Product Image Update ---
@app.route('/admin/products/<int:pid>/image', methods=['POST'])
@login_required
def update_product_image(pid):
    """Update a single product's image via multipart form upload (field name: image)."""
    product = Product.query.get_or_404(pid)
    file = request.files.get('image')
    if not file or not allowed_file(getattr(file, 'filename', '')):
        return jsonify({"success": False, "message": "Invalid or missing image file."}), 400

    try:
        filename = secure_filename(file.filename)
        # Ensure upload folder exists
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        # Optionally remove old image file if exists and is different
        old_filename = getattr(product, 'image_filename', '') or ''
        if old_filename and old_filename != filename:
            try:
                old_path = os.path.join(app.config['UPLOAD_FOLDER'], old_filename)
                if os.path.isfile(old_path):
                    os.remove(old_path)
            except Exception:
                # Non-fatal if cleanup fails
                pass

        product.image_filename = filename
        db.session.commit()

        image_url = url_for('static', filename=f'uploads/products/{filename}')
        return jsonify({"success": True, "image": image_url})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500

# --- Stock Management ---
@app.route('/admin/stock/entry', methods=['GET', 'POST'])
@login_required
def stock_entry():
    products = Product.query.all()
    if request.method == 'POST':
        pid = request.form.get('product_id')
        qty = int(request.form.get('quantity', 0))
        product = Product.query.get(pid)
        if product:
            product.quantity = (product.quantity or 0) + qty
            db.session.commit()
            flash('Stock entry successful!', 'success')
        return redirect(url_for('stock_entry'))
    return render_template('admin/stock_entry.html', products=products)

@app.route('/admin/submitted_orders')
@login_required
def submitted_orders_page():
    import json
    import glob
    
    orders_data = []
    
    try:
        # Read orders from admin folder
        admin_orders_dir = os.path.join(BASE_DIR, 'admin', 'submitted_orders')
        
        if os.path.exists(admin_orders_dir):
            # Get all JSON files in the submitted_orders directory
            order_files = glob.glob(os.path.join(admin_orders_dir, 'order-*.json'))
            
            for filepath in sorted(order_files, key=os.path.getmtime, reverse=True):
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        order = json.load(f)
                    
                    # Process each item in the order
                    for item in order.get('items', []):
                        orders_data.append({
                            "order_id": order.get('orderId', 'N/A'),
                            "customer_name": order.get('customer', 'Unknown'),
                            "phone": order.get('phone', 'N/A'),
                            "email": order.get('email', 'N/A'),
                            "product_name": item.get('name', 'Unknown Product'),
                            "category": item.get('category', 'Other'),
                            "price": item.get('price', 0),
                            "date": order.get('date', 'N/A'),
                            "total_amount": order.get('total_amount', 0)
                        })
                        
                except Exception as e:
                    print(f"Error reading order file {filepath}: {e}")
                    continue
    
    except Exception as e:
        print(f"Error reading submitted orders: {e}")
        flash("Error loading submitted orders", "danger")

    return render_template('admin/submitted_orders.html', orders=orders_data)

@app.route('/view_stock')
def view_stock():
    # Redirect or reuse the same view as view_products
    return redirect(url_for('view_products'))

@app.route('/calculator')
@login_required
def calculator():
    return render_template('calculator.html')



@app.route('/admin/stock/removal', methods=['GET', 'POST'])
@login_required
def stock_removal():
    products = Product.query.all()
    receipts = Receipt.query.order_by(Receipt.date.desc()).all()
    if request.method == 'POST':
        flash('Stock removal successful!', 'success')
        return redirect(url_for('stock_removal'))
    return render_template('admin/stock_removal.html', products=products, receipts=receipts, show_receipts_tab=True)

@app.route('/user/stock/removal')
@login_required
def user_stock_removal():
    products = Product.query.all()
    receipts = []
    return render_template('admin/stock_removal.html', products=products, receipts=receipts, show_receipts_tab=False)

# --- User Registration/Login/Reset ---
@app.route('/register', methods=['GET', 'POST'])
def user_register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        email = request.form['email']
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'danger')
        else:
            new_user = User(username=username, email=email, password=password)
            db.session.add(new_user)
            db.session.commit()
            flash('User registered successfully!', 'success')
            return redirect(url_for('user_login'))
    return render_template('user/user_register.html')

@app.route('/user/dashboard')
def user_dashboard():
    return render_template('user/user_dashboard.html')


@app.route('/login', methods=['GET', 'POST'])
def user_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            try:
                user.last_login = datetime.utcnow()
                db.session.commit()
            except Exception:
                db.session.rollback()
            add_logged_in_user(user.id)
            flash('Login successful!', 'success')
            return redirect(url_for('user_dashboard'))
        flash('Invalid credentials', 'danger')
    return render_template('user/user_login.html')

@app.route('/user/reset-password', methods=['GET', 'POST'])
@login_required
def user_reset_password():
    # Check if current user is admin
    if not isinstance(current_user, Admin):
        flash('Access denied. Admin privileges required.', 'danger')
        return redirect(url_for('home'))
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        new_password = request.form['new_password']
        confirm = request.form['confirm_password']
        user = User.query.filter_by(username=username, email=email).first()
        if not user:
            flash('User not found.', 'danger')
        elif new_password != confirm:
            flash('Passwords do not match.', 'danger')
        else:
            user.password = generate_password_hash(new_password)
            db.session.commit()
            flash('Password reset successful.', 'success')
            return redirect(url_for('admin_dashboard'))
    return render_template('user/user_reset_password.html')

@app.route('/logout')
@login_required
def logout():
    try:
        # Record last_logout for Admin or User
        if isinstance(current_user._get_current_object(), Admin):
            admin = Admin.query.get(current_user.id)
            if admin:
                admin.last_logout = datetime.utcnow()
                db.session.commit()
        else:
            usr = User.query.get(current_user.id)
            if usr:
                usr.last_logout = datetime.utcnow()
                db.session.commit()
    except Exception:
        db.session.rollback()
    remove_logged_in_user(current_user.id)
    logout_user()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('home'))

# --- Customer Routes (all use unified DB_PATH) ---
@app.route("/customer/registration", methods=["GET", "POST"])
def customer_registration():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]
        confirm = request.form["confirmPassword"]
        if password != confirm:
            return render_template("customer/registration.html", error="Passwords do not match.")
        hashed = generate_password_hash(password)
        conn = get_db_connection()
        try:
            conn.execute("INSERT INTO customers (username,email,password) VALUES (?,?,?)", (username, email, hashed))
            conn.commit()
        except sqlite3.IntegrityError:
            return render_template("customer/registration.html", error="Username already exists.")
        finally:
            conn.close()
        return redirect(url_for("customer_login"))
    return render_template("customer/registration.html")

@app.route("/customer/login", methods=["GET", "POST"])
def customer_login():
    show_error = False
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]
        phone = request.form.get("phone", "")
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM customers WHERE username=? AND email=?", (username, email)).fetchone()
        conn.close()
        if user and check_password_hash(user["password"], password):
            session["customer_id"] = user["id"]
            return redirect(url_for("dashboard"))
        show_error = True
    return render_template("customer/login.html", show_error=show_error)

@app.route("/customer/dashboard")
def dashboard():
    cid = session.get('customer_id')
    if not cid:
        return redirect(url_for("customer_login"))
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM customers WHERE id=?", (cid,)).fetchone()
    conn.close()
    if user:
        user = dict(user)  # ✅ Fix: convert Row to dict
        customer = {
            "name": user["username"],
            "email": user["email"],
            "phone": user.get("phone", "")
        }
    else:
        customer = {"name": "Unknown", "email": "", "phone": ""}
    return render_template("customer/dashboard.html", customer=customer)

@app.route("/customer/resetpassword", methods=["GET", "POST"])
def reset_password():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        new_password = request.form["new_password"]
        confirm = request.form["confirm_password"]
        if new_password != confirm:
            return redirect(url_for("reset_password", status="mismatch"))
        hashed = generate_password_hash(new_password)
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM customers WHERE username=? AND email=?", (username, email)).fetchone()
        if user:
            conn.execute("UPDATE customers SET password=? WHERE username=? AND email=?", (hashed, username, email))
            conn.commit()
            conn.close()
            return redirect(url_for("customer_login", status="reset_success"))
        conn.close()
        return redirect(url_for("reset_password", status="failed"))
    return render_template("customer/resetpassword.html")

@app.route("/customer/")
def customer_home():
    return redirect(url_for("customer_login"))

# --- User Receipt ---
@app.route('/user/receipt')
@login_required
def user_receipt():
    return render_template('user/receipt.html', username=current_user.username)

# ------------------------
# Database Initialization
# ------------------------
def migrate_database():
    """Add missing columns to existing tables (SQLite lightweight migration)."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # ---- products table ----
        cursor.execute("PRAGMA table_info(products)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'category' not in columns:
            print("Adding category column to products table...")
            cursor.execute("ALTER TABLE products ADD COLUMN category VARCHAR(50) DEFAULT 'Other'")
            conn.commit()
            print("✅ Category column added successfully!")
        else:
            print("✅ Category column already exists.")
            
        if 'quantity' not in columns:
            print("Adding quantity column to products table...")
            cursor.execute("ALTER TABLE products ADD COLUMN quantity INTEGER DEFAULT 0")
            conn.commit()
            print("✅ Quantity column added successfully!")
        else:
            print("✅ Quantity column already exists.")
        
        # ---- users table ----
        cursor.execute("PRAGMA table_info(users)")
        user_cols = [column[1] for column in cursor.fetchall()]
        if 'last_login' not in user_cols:
            print("Adding last_login to users table...")
            cursor.execute("ALTER TABLE users ADD COLUMN last_login DATETIME")
            conn.commit()
        if 'last_logout' not in user_cols:
            print("Adding last_logout to users table...")
            cursor.execute("ALTER TABLE users ADD COLUMN last_logout DATETIME")
            conn.commit()
        
        # ---- admins table ----
        cursor.execute("PRAGMA table_info(admins)")
        admin_cols = [column[1] for column in cursor.fetchall()]
        if 'last_login' not in admin_cols:
            print("Adding last_login to admins table...")
            cursor.execute("ALTER TABLE admins ADD COLUMN last_login DATETIME")
            conn.commit()
        if 'last_logout' not in admin_cols:
            print("Adding last_logout to admins table...")
            cursor.execute("ALTER TABLE admins ADD COLUMN last_logout DATETIME")
            conn.commit()
            
        conn.close()
        
    except Exception as e:
        print(f"❌ Error migrating database: {e}")

with app.app_context():
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    init_db()
    db.create_all()
    migrate_database()

if __name__ == '__main__':
    app.run(debug=True)
