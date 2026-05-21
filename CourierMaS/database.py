from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, timedelta
import json
import random

db = SQLAlchemy()

def init_db(app):
    db.init_app(app)
    with app.app_context():
        db.create_all()

class Customer(db.Model):
    __tablename__ = 'customers'
    
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.String(30), unique=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100))
    address = db.Column(db.Text)
    customer_type = db.Column(db.String(20))  # sender, receiver, both
    created_date = db.Column(db.DateTime, default=datetime.now)
    
    def __init__(self, name, phone, email=None, address=None, customer_type='sender'):
        self.name = name
        self.phone = phone
        self.email = email
        self.address = address
        self.customer_type = customer_type
        now = datetime.now()
        self.customer_id = f"CUS{now.strftime('%Y%m%d%H%M%S')}{random.randint(100,999)}"

class Employee(UserMixin, db.Model):
    __tablename__ = 'employees'
    
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.String(30), unique=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(100))
    role = db.Column(db.String(20))  # admin, manager, driver, staff
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    active = db.Column(db.Boolean, default=True)
    joined_date = db.Column(db.DateTime, default=datetime.now)
    last_login = db.Column(db.DateTime)
    assigned_zone = db.Column(db.String(100))
    
    def __init__(self, employee_id, name, phone, email, role, username, password_hash):
        self.employee_id = employee_id
        self.name = name
        self.phone = phone
        self.email = email
        self.role = role
        self.username = username
        self.password_hash = password_hash

class Shipment(db.Model):
    __tablename__ = 'shipments'
    
    id = db.Column(db.Integer, primary_key=True)
    shipment_id = db.Column(db.String(30), unique=True)
    tracking_number = db.Column(db.String(50), unique=True, nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey('customers.id'))
    receiver_id = db.Column(db.Integer, db.ForeignKey('customers.id'))
    origin = db.Column(db.String(100))
    destination = db.Column(db.String(100))
    weight = db.Column(db.Float)
    service_type = db.Column(db.String(20))
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='Pending')
    created_date = db.Column(db.DateTime, default=datetime.now)
    estimated_delivery = db.Column(db.DateTime)
    actual_delivery = db.Column(db.DateTime)
    delivered_by = db.Column(db.Integer, db.ForeignKey('employees.id'))
    signature_required = db.Column(db.Boolean, default=False)
    insurance_value = db.Column(db.Float, default=0)
    shipping_cost = db.Column(db.Float)
    created_by = db.Column(db.Integer, db.ForeignKey('employees.id'))
    _status_history = db.Column(db.Text, default='[]')
    
    sender = db.relationship('Customer', foreign_keys=[sender_id])
    receiver = db.relationship('Customer', foreign_keys=[receiver_id])
    
    @property
    def status_history(self):
        return json.loads(self._status_history)
    
    @status_history.setter
    def status_history(self, value):
        self._status_history = json.dumps(value)
    
    def update_status(self, new_status, location, notes=""):
        self.status = new_status
        history = self.status_history
        history.append({
            'status': new_status,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'location': location,
            'notes': notes
        })
        self.status_history = history
        
        if new_status == 'Delivered':
            self.actual_delivery = datetime.now()
    
    def __init__(self, tracking_number, sender_id, receiver_id, origin, destination,
                 weight, service_type, description, shipping_cost, insurance_value=0,
                 signature_required=False, created_by=None):
        now = datetime.now()
        self.shipment_id = f"SHP{now.strftime('%Y%m%d%H%M%S')}{random.randint(1000,9999)}"
        self.tracking_number = tracking_number
        self.sender_id = sender_id
        self.receiver_id = receiver_id
        self.origin = origin
        self.destination = destination
        self.weight = weight
        self.service_type = service_type
        self.description = description
        self.shipping_cost = shipping_cost
        self.insurance_value = insurance_value
        self.signature_required = signature_required
        self.created_by = created_by
        self.created_date = now
        
        delivery_days = {'Standard': 5, 'Express': 3, 'Overnight': 1, 'International': 10}
        days = delivery_days.get(service_type, 5)
        self.estimated_delivery = now + timedelta(days=days)
        
        self.status_history = [{
            'status': 'Pending',
            'timestamp': now.strftime('%Y-%m-%d %H:%M:%S'),
            'location': origin,
            'notes': 'Shipment created'
        }]

class Vehicle(db.Model):
    __tablename__ = 'vehicles'
    
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.String(30), unique=True)
    vehicle_type = db.Column(db.String(20))
    license_plate = db.Column(db.String(20), unique=True)
    capacity = db.Column(db.Float)
    driver_id = db.Column(db.Integer, db.ForeignKey('employees.id'))
    status = db.Column(db.String(20), default='Available')
    last_maintenance = db.Column(db.DateTime)
    
    def __init__(self, vehicle_type, license_plate, capacity):
        now = datetime.now()
        self.vehicle_id = f"VEH{now.strftime('%Y%m%d%H%M%S')}{random.randint(100,999)}"
        self.vehicle_type = vehicle_type
        self.license_plate = license_plate
        self.capacity = capacity
        self.last_maintenance = now

class Payment(db.Model):
    __tablename__ = 'payments'
    
    id = db.Column(db.Integer, primary_key=True)
    payment_id = db.Column(db.String(30), unique=True)
    shipment_id = db.Column(db.Integer, db.ForeignKey('shipments.id'))
    amount = db.Column(db.Float)
    payment_method = db.Column(db.String(20))
    paid_by = db.Column(db.Integer, db.ForeignKey('customers.id'))
    status = db.Column(db.String(20), default='Pending')
    payment_date = db.Column(db.DateTime, default=datetime.now)
    transaction_id = db.Column(db.String(50), unique=True)
    
    def __init__(self, shipment_id, amount, payment_method, paid_by, status='Pending'):
        now = datetime.now()
        self.payment_id = f"PAY{now.strftime('%Y%m%d%H%M%S')}{random.randint(100,999)}"
        self.shipment_id = shipment_id
        self.amount = amount
        self.payment_method = payment_method
        self.paid_by = paid_by
        self.status = status
        self.payment_date = now
        self.transaction_id = f"TXN{now.strftime('%y%m%d%H%M%S')}{random.randint(1000,9999)}"