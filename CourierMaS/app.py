from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import random
import string
from functools import wraps
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///courier.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

from database import db, init_db, Customer, Shipment, Employee, Vehicle, Payment

init_db(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if current_user.role not in roles:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@login_manager.user_loader
def load_user(user_id):
    return Employee.query.get(int(user_id))

def generate_tracking_number():
    prefix = "COU"
    timestamp = datetime.now().strftime("%y%m%d")
    random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"{prefix}{timestamp}{random_part}"

def calculate_shipping_cost(weight, service_type):
    base_rate = 5.0
    weight_rate = weight * 2.0
    multipliers = {'Standard': 1.0, 'Express': 1.5, 'Overnight': 2.0, 'International': 3.0}
    multiplier = multipliers.get(service_type, 1.0)
    return round((base_rate + weight_rate) * multiplier, 2)

def create_admin_user():
    with app.app_context():
        db.create_all()
        if not Employee.query.filter_by(username='admin').first():
            admin = Employee(
                employee_id='EMP001',
                name='Admin User',
                phone='1234567890',
                email='admin@courier.com',
                role='admin',
                username='admin',
                password_hash=generate_password_hash('admin123')
            )
            db.session.add(admin)
            db.session.commit()
            print("✅ Admin user created: admin/admin123")
        add_default_data()

def add_default_data():
    if Customer.query.count() > 0:
        return
    
    print("📦 Adding default data...")
    
    customers_data = [
        {'name': 'Rahul Sharma', 'phone': '9876543210', 'email': 'rahul@email.com', 
         'address': 'MG Road, Bangalore', 'type': 'both'},
        {'name': 'Priya Patel', 'phone': '9988776655', 'email': 'priya@email.com', 
         'address': 'Linking Road, Mumbai', 'type': 'sender'},
        {'name': 'Amit Kumar', 'phone': '9876512345', 'email': 'amit@email.com', 
         'address': 'Connaught Place, Delhi', 'type': 'receiver'},
        {'name': 'Sunita Reddy', 'phone': '9000123456', 'email': 'sunita@email.com', 
         'address': 'Jubilee Hills, Hyderabad', 'type': 'both'},
        {'name': 'Vikram Singh', 'phone': '9811122233', 'email': 'vikram@email.com', 
         'address': 'Park Street, Kolkata', 'type': 'sender'}
    ]
    
    customer_objects = []
    for c in customers_data:
        customer = Customer(name=c['name'], phone=c['phone'], email=c['email'],
                          address=c['address'], customer_type=c['type'])
        db.session.add(customer)
        customer_objects.append(customer)
    
    db.session.flush()
    
    shipments_data = [
        {'sender': 0, 'receiver': 2, 'origin': 'Bangalore', 'destination': 'Delhi',
         'weight': 2.5, 'service': 'Express', 'desc': 'Mobile Phone', 'status': 'Delivered', 'days': 5},
        {'sender': 1, 'receiver': 3, 'origin': 'Mumbai', 'destination': 'Hyderabad',
         'weight': 1.8, 'service': 'Standard', 'desc': 'Clothes', 'status': 'In Transit', 'days': 2},
        {'sender': 4, 'receiver': 0, 'origin': 'Kolkata', 'destination': 'Bangalore',
         'weight': 3.2, 'service': 'Overnight', 'desc': 'Documents', 'status': 'Out for Delivery', 'days': 1},
        {'sender': 0, 'receiver': 4, 'origin': 'Bangalore', 'destination': 'Kolkata',
         'weight': 5.0, 'service': 'Standard', 'desc': 'Grocery', 'status': 'Pending', 'days': 0},
        {'sender': 2, 'receiver': 1, 'origin': 'Delhi', 'destination': 'Mumbai',
         'weight': 1.2, 'service': 'Express', 'desc': 'Gifts', 'status': 'In Transit', 'days': 3}
    ]
    
    for s in shipments_data:
        created = datetime.now() - timedelta(days=s['days'])
        cost = calculate_shipping_cost(s['weight'], s['service'])
        tracking = f"COU{created.strftime('%y%m%d')}{random.randint(1000,9999)}"
        
        shipment = Shipment(
            tracking_number=tracking,
            sender_id=customer_objects[s['sender']].id,
            receiver_id=customer_objects[s['receiver']].id,
            origin=s['origin'],
            destination=s['destination'],
            weight=s['weight'],
            service_type=s['service'],
            description=s['desc'],
            shipping_cost=cost,
            insurance_value=100.0 if s['weight'] > 3 else 0,
            signature_required=True if s['weight'] > 2 else False,
            created_by=1
        )
        shipment.created_date = created
        shipment.estimated_delivery = created + timedelta(days={'Standard':5,'Express':3,'Overnight':1}.get(s['service'],5))
        
        if s['status'] != 'Pending':
            loc = s['destination'] if s['status'] in ['Delivered','Out for Delivery'] else 'Sorting Center'
            shipment.update_status(s['status'], loc, f'Shipment {s["status"].lower()}')
            if s['status'] == 'Delivered':
                shipment.actual_delivery = created + timedelta(days=s['days']-1)
        
        db.session.add(shipment)
        db.session.flush()
        
        payment = Payment(
            shipment_id=shipment.id,
            amount=cost + shipment.insurance_value + (2.0 if shipment.signature_required else 0),
            payment_method='Cash' if s['days'] > 0 else 'Online',
            paid_by=customer_objects[s['sender']].id,
            status='Paid'
        )
        payment.payment_date = created
        db.session.add(payment)
    
    db.session.commit()
    print(f"✅ Added {len(customers_data)} customers and {len(shipments_data)} shipments")

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = True if request.form.get('remember') else False
        user = Employee.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user, remember=remember)
            user.last_login = datetime.now()
            db.session.commit()
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        email = request.form.get('email')
        role = request.form.get('role')
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('register'))

        if Employee.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
            return redirect(url_for('register'))

        now = datetime.now()
        employee_id = f"EMP{now.strftime('%Y%m%d%H%M%S')}{random.randint(100,999)}"
        new_user = Employee(
            employee_id=employee_id,
            name=name,
            phone=phone,
            email=email,
            role=role,
            username=username,
            password_hash=generate_password_hash(password)
        )
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful! You can now log in.', 'success')
        return redirect(url_for('login'))
        
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    total = Shipment.query.count()
    pending = Shipment.query.filter_by(status='Pending').count()
    transit = Shipment.query.filter_by(status='In Transit').count()
    delivered = Shipment.query.filter_by(status='Delivered').count()
    customers = Customer.query.count()
    revenue_usd = db.session.query(db.func.sum(Payment.amount)).scalar() or 0
    revenue_inr = revenue_usd * 83
    recent = Shipment.query.order_by(Shipment.created_date.desc()).limit(5).all()
    active_shipments = Shipment.query.filter(Shipment.status != 'Delivered').order_by(Shipment.created_date.desc()).limit(50).all()
    
    return render_template('dashboard.html',
                         total_shipments=total, 
                         pending_shipments=pending,
                         in_transit=transit, 
                         delivered=delivered,
                         total_customers=customers, 
                         total_revenue=revenue_inr,
                         recent_shipments=recent, 
                         active_shipments=active_shipments,
                         now=datetime.now)

@app.route('/shipments')
@login_required
def shipments():
    all_shipments = Shipment.query.order_by(Shipment.created_date.desc()).all()
    return render_template('shipments.html', shipments=all_shipments)

@app.route('/create_shipment', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager', 'staff')
def create_shipment():
    if request.method == 'POST':
        try:
            sender = Customer.query.filter_by(phone=request.form.get('sender_phone')).first()
            if not sender:
                sender = Customer(
                    name=request.form.get('sender_name'),
                    phone=request.form.get('sender_phone'),
                    email=request.form.get('sender_email'),
                    address=request.form.get('sender_address'),
                    customer_type='sender'
                )
                db.session.add(sender)
                db.session.flush()
            
            receiver = Customer.query.filter_by(phone=request.form.get('receiver_phone')).first()
            if not receiver:
                receiver = Customer(
                    name=request.form.get('receiver_name'),
                    phone=request.form.get('receiver_phone'),
                    email=request.form.get('receiver_email'),
                    address=request.form.get('receiver_address'),
                    customer_type='receiver'
                )
                db.session.add(receiver)
                db.session.flush()
            
            weight = float(request.form.get('weight'))
            service = request.form.get('service_type')
            cost = calculate_shipping_cost(weight, service)
            
            shipment = Shipment(
                tracking_number=generate_tracking_number(),
                sender_id=sender.id,
                receiver_id=receiver.id,
                origin=request.form.get('origin'),
                destination=request.form.get('destination'),
                weight=weight,
                service_type=service,
                description=request.form.get('description'),
                shipping_cost=cost,
                insurance_value=float(request.form.get('insurance', 0)),
                signature_required='signature' in request.form,
                created_by=current_user.id
            )
            db.session.add(shipment)
            db.session.flush()
            
            payment = Payment(
                shipment_id=shipment.id,
                amount=cost + float(request.form.get('insurance', 0)) + (2.0 if 'signature' in request.form else 0),
                payment_method=request.form.get('payment_method'),
                paid_by=sender.id,
                status='Pending' if request.form.get('payment_method') == 'COD' else 'Paid'
            )
            db.session.add(payment)
            db.session.commit()
            
            flash(f'Shipment created! Tracking: {shipment.tracking_number}', 'success')
            return redirect(url_for('shipments'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'danger')
    
    return render_template('create_shipment.html')

@app.route('/track', methods=['GET', 'POST'])
def track():
    shipment = None
    if request.method == 'POST':
        tracking = request.form.get('tracking_number')
        shipment = Shipment.query.filter_by(tracking_number=tracking).first()
        if not shipment:
            flash('Shipment not found', 'danger')
    return render_template('track.html', shipment=shipment)

@app.route('/shipment/<int:shipment_id>')
@login_required
def shipment_details(shipment_id):
    shipment = Shipment.query.get_or_404(shipment_id)
    return render_template('shipment_details.html', shipment=shipment)

@app.route('/update_status/<int:shipment_id>', methods=['POST'])
@login_required
@role_required('admin', 'manager', 'staff', 'driver')
def update_status(shipment_id):
    shipment = Shipment.query.get_or_404(shipment_id)
    shipment.update_status(
        request.form.get('status'),
        request.form.get('location'),
        request.form.get('notes')
    )
    db.session.commit()
    flash('Status updated!', 'success')
    return redirect(url_for('shipment_details', shipment_id=shipment_id))

@app.route('/shipment/<int:shipment_id>/label')
@login_required
def print_label(shipment_id):
    shipment = Shipment.query.get_or_404(shipment_id)
    return render_template('label.html', shipment=shipment)

@app.route('/scanner')
@login_required
@role_required('admin', 'manager', 'staff', 'driver')
def scanner():
    return render_template('scanner.html')

@app.route('/process_scan/<tracking_number>')
@login_required
@role_required('admin', 'manager', 'staff', 'driver')
def process_scan(tracking_number):
    shipment = Shipment.query.filter_by(tracking_number=tracking_number).first()
    if shipment:
        return redirect(url_for('shipment_details', shipment_id=shipment.id))
    else:
        flash('Scanned tracking number not found in the system.', 'danger')
        return redirect(url_for('scanner'))

@app.route('/route_optimizer')
@login_required
@role_required('admin', 'manager', 'staff', 'driver')
def route_optimizer():
    active_shipments = Shipment.query.filter(Shipment.status != 'Delivered').order_by(Shipment.created_date.desc()).all()
    return render_template('route_optimizer.html', shipments=active_shipments)

@app.route('/customers')
@login_required
def customers():
    all_customers = Customer.query.all()
    return render_template('customers.html', customers=all_customers)

@app.route('/customer/<int:customer_id>')
@login_required
def customer_details(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    sent = Shipment.query.filter_by(sender_id=customer_id).all()
    received = Shipment.query.filter_by(receiver_id=customer_id).all()
    return render_template('customer_details.html', customer=customer,
                         sent_shipments=sent, received_shipments=received)

@app.route('/add_customer', methods=['POST'])
@login_required
@role_required('admin', 'manager', 'staff')
def add_customer():
    try:
        customer = Customer(
            name=request.form.get('name'),
            phone=request.form.get('phone'),
            email=request.form.get('email'),
            address=request.form.get('address'),
            customer_type=request.form.get('customer_type')
        )
        db.session.add(customer)
        db.session.commit()
        flash('Customer added!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('customers'))

@app.route('/reports')
@login_required
@role_required('admin', 'manager')
def reports():
    return render_template('reports.html')

@app.route('/api/reports/revenue')
@login_required
def revenue_report():
    days = int(request.args.get('days', 30))
    end = datetime.now()
    start = end - timedelta(days=days)
    
    payments = Payment.query.filter(Payment.payment_date >= start).all()
    
    # Initialize dictionary with all days to ensure continuous chart
    daily = {}
    for i in range(days-1, -1, -1):
        d = (end - timedelta(days=i)).strftime('%Y-%m-%d')
        daily[d] = 0
        
    for p in payments:
        date = p.payment_date.strftime('%Y-%m-%d')
        if date in daily:
            daily[date] += p.amount
            
    return jsonify({'labels': list(daily.keys()), 'data': list(daily.values())})

@app.route('/api/reports/shipments-status')
@login_required
def shipment_status_report():
    status = db.session.query(Shipment.status, db.func.count(Shipment.id)).group_by(Shipment.status).all()
    return jsonify({'labels': [s for s,_ in status], 'data': [c for _,c in status]})

# ========== NEW SUMMARY API ADDED HERE ==========
@app.route('/api/reports/summary')
@login_required
def report_summary():
    total = Shipment.query.count()
    revenue_usd = db.session.query(db.func.sum(Payment.amount)).scalar() or 0
    revenue_inr = revenue_usd * 83
    
    # Calculate average delivery time
    delivered = Shipment.query.filter(Shipment.actual_delivery.isnot(None)).all()
    if delivered:
        total_days = 0
        for s in delivered:
            if s.actual_delivery and s.created_date:
                days = (s.actual_delivery - s.created_date).days
                if days >= 0:
                    total_days += days
        avg_days = round(total_days / len(delivered), 1) if len(delivered) > 0 else 0
    else:
        avg_days = 0
    
    # Calculate success rate
    total_delivered = Shipment.query.filter_by(status='Delivered').count()
    success_rate = round((total_delivered / total * 100), 1) if total > 0 else 0
    
    return jsonify({
        'total_shipments': total,
        'total_revenue': revenue_inr,
        'avg_delivery': avg_days,
        'success_rate': success_rate
    })

@app.route('/api/reports/live-activity')
@login_required
def live_activity_report():
    recent_shipments = Shipment.query.order_by(Shipment.id.desc()).limit(15).all()
    events = []
    for s in recent_shipments:
        if s.status_history:
            latest = s.status_history[-1]
            events.append({
                'tracking': s.tracking_number,
                'status': latest['status'],
                'location': latest['location'],
                'timestamp': latest['timestamp'],
                'notes': latest.get('notes', '')
            })
    events.sort(key=lambda x: x['timestamp'], reverse=True)
    return jsonify(events[:10])

@app.route('/api/reports/service-breakdown')
@login_required
def service_breakdown_report():
    breakdown = db.session.query(Shipment.service_type, db.func.count(Shipment.id)).group_by(Shipment.service_type).all()
    return jsonify({'labels': [s for s,_ in breakdown], 'data': [c for _,c in breakdown]})

@app.route('/api/dashboard/performance')
@login_required
def dashboard_performance():
    from datetime import datetime, timedelta
    from sqlalchemy import func
    
    labels = []
    volume = []
    revenue = []
    today = datetime.now()
    
    for i in range(6, -1, -1):
        target_date = today - timedelta(days=i)
        start_of_day = target_date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = target_date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        labels.append(target_date.strftime('%a'))
        
        daily_volume = Shipment.query.filter(
            Shipment.created_date >= start_of_day,
            Shipment.created_date <= end_of_day
        ).count()
        volume.append(daily_volume)
        
        daily_revenue_usd = db.session.query(func.sum(Payment.amount)).filter(
            Payment.payment_date >= start_of_day,
            Payment.payment_date <= end_of_day
        ).scalar() or 0
        
        revenue.append(daily_revenue_usd * 83)
        
    return jsonify({'labels': labels, 'volume': volume, 'revenue': revenue})

@app.route('/profile')
@login_required
def profile():
    return render_template('profile.html', user=current_user)

@app.route('/update_profile', methods=['POST'])
@login_required
def update_profile():
    user = current_user
    user.name = request.form.get('name')
    user.phone = request.form.get('phone')
    user.email = request.form.get('email')
    if request.form.get('new_password'):
        user.password_hash = generate_password_hash(request.form.get('new_password'))
    db.session.commit()
    flash('Profile updated!', 'success')
    return redirect(url_for('profile'))

# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    flash('Page not found', 'danger')
    return redirect(url_for('dashboard'))

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    flash('Internal server error', 'danger')
    return redirect(url_for('dashboard'))

create_admin_user()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)