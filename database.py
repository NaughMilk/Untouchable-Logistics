"""
Database connection and models using SQLAlchemy
"""
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Text, Date, Enum, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, scoped_session
from sqlalchemy import func
from datetime import datetime
import config

Base = declarative_base()

# ==================================================
# MODELS
# ==================================================

class User(Base):
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(Enum('owner', 'customer', name='role_enum'), nullable=False)
    email = Column(String(255))
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class Customer(Base):
    __tablename__ = 'customers'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'))
    username = Column(String(50), unique=True, nullable=False, index=True)
    full_name = Column(String(200))
    phone = Column(String(20), index=True)
    address_line = Column(Text)
    ward = Column(String(100))
    district = Column(String(100))
    province = Column(String(100))
    note = Column(Text)
    cart = Column(Text)  # JSON string: {"SKU1": qty1, "SKU2": qty2, ...}
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class Product(Base):
    __tablename__ = 'products'
    
    id = Column(Integer, primary_key=True)
    sku = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    category = Column(String(100), index=True)
    unit = Column(String(20))
    price = Column(Float)
    brand = Column(String(100))
    image_url = Column(String(500))
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class Inventory(Base):
    __tablename__ = 'inventory'
    
    id = Column(Integer, primary_key=True)
    sku = Column(String(50), ForeignKey('products.sku', ondelete='CASCADE'), nullable=False, index=True)
    quantity = Column(Integer, nullable=False, default=0, index=True)
    on_order = Column(Integer, default=0)
    safety_stock = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class SalesHistory(Base):
    __tablename__ = 'sales_history'
    
    id = Column(Integer, primary_key=True)
    date = Column(Date, nullable=False, index=True)
    sku = Column(String(50), ForeignKey('products.sku', ondelete='CASCADE'), nullable=False, index=True)
    qty = Column(Integer, nullable=False)
    price = Column(Float)
    customer = Column(String(100))
    order_id = Column(String(50), index=True)
    created_at = Column(DateTime, default=datetime.now)

class Supplier(Base):
    __tablename__ = 'suppliers'
    
    id = Column(Integer, primary_key=True)
    sku = Column(String(50), ForeignKey('products.sku', ondelete='CASCADE'), nullable=False, index=True)
    supplier_name = Column(String(255), nullable=False)
    supplier_role = Column(Enum('primary', 'alt', name='supplier_role_enum'), default='primary', index=True)
    cost = Column(Float)
    leadtime = Column(Integer)
    reliability = Column(Float)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class Order(Base):
    __tablename__ = 'orders'
    
    id = Column(Integer, primary_key=True)
    order_id = Column(String(50), unique=True, nullable=False, index=True)
    customer = Column(String(100), nullable=False, index=True)
    total = Column(Float, default=0)
    status = Column(Enum('NEW', 'PENDING', 'APPROVED', 'CONFIRMED', 'REJECTED', name='order_status'), default='NEW', index=True)
    window_min = Column(Integer, default=0)
    window_max = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.now, index=True)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class OrderLine(Base):
    __tablename__ = 'order_lines'
    
    id = Column(Integer, primary_key=True)
    order_id = Column(String(50), ForeignKey('orders.order_id', ondelete='CASCADE'), nullable=False, index=True)
    sku = Column(String(50), ForeignKey('products.sku', ondelete='CASCADE'), nullable=False, index=True)
    qty = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.now)

class DeliverySchedule(Base):
    __tablename__ = 'delivery_schedule'
    
    id = Column(Integer, primary_key=True)
    schedule_id = Column(String(50), unique=True, nullable=False)
    order_id = Column(String(50), ForeignKey('orders.order_id', ondelete='CASCADE'), nullable=False, index=True)
    customer = Column(String(100), nullable=False, index=True)
    ship_date = Column(Date, nullable=False, index=True)
    late = Column(Boolean, default=False)
    note = Column(Text)
    stock_ok = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class ScheduleItem(Base):
    __tablename__ = 'schedule_items'
    
    id = Column(Integer, primary_key=True)
    schedule_id = Column(String(50), ForeignKey('delivery_schedule.schedule_id', ondelete='CASCADE'), nullable=False, index=True)
    sku = Column(String(50), ForeignKey('products.sku', ondelete='CASCADE'), nullable=False, index=True)
    qty = Column(Integer, nullable=False)
    before_qty = Column(Integer)
    take_qty = Column(Integer)
    after_qty = Column(Integer)
    remain_qty = Column(Integer)
    created_at = Column(DateTime, default=datetime.now)

class Notification(Base):
    __tablename__ = 'notifications'
    
    id = Column(Integer, primary_key=True)
    notification_id = Column(String(50), unique=True, nullable=False)
    recipient = Column(String(50), index=True)
    recipient_role = Column(Enum('owner', 'customer', name='notification_role_enum'), default='owner', index=True)
    type = Column(String(50))
    title = Column(String(255))
    message = Column(Text)
    order_id = Column(String(50))
    customer = Column(String(100))
    read = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=datetime.now, index=True)

class DSSForecast(Base):
    __tablename__ = 'dss_forecast'
    
    id = Column(Integer, primary_key=True)
    sku = Column(String(50), ForeignKey('products.sku', ondelete='CASCADE'), nullable=False, index=True)
    avg_per_day = Column(Float)
    avg_per_day_calendar = Column(Float)  # Calendar-based average (tính theo ngày lịch)
    avg_per_day_sales_days = Column(Float)  # Sales-days-based average (tính theo ngày có bán)
    window_days = Column(Integer)
    horizon_days = Column(Integer)
    demand_next = Column(Integer)
    method = Column(String(50))
    last_run_at = Column(DateTime, default=datetime.now)

class DSSPlan(Base):
    __tablename__ = 'dss_plan'
    
    id = Column(Integer, primary_key=True)
    sku = Column(String(50), ForeignKey('products.sku', ondelete='CASCADE'), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    qty_suggest = Column(Integer, default=0)
    avg_per_day = Column(Float)
    need_cycle = Column(Integer)
    cycle_days = Column(Integer)
    rop = Column(Integer)
    order_up_to = Column(Integer)
    on_order = Column(Integer)
    lead_time_days = Column(Integer)
    safety_stock = Column(Integer)
    note = Column(Text)
    created_at = Column(DateTime, default=datetime.now)

class Config(Base):
    __tablename__ = 'config'
    
    id = Column(Integer, primary_key=True)
    config_key = Column(String(100), unique=True, nullable=False, index=True)
    config_value = Column(Text)
    category = Column(String(50), index=True)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class StockShortage(Base):
    __tablename__ = 'stock_shortages'
    
    id = Column(Integer, primary_key=True)
    order_id = Column(String(50), ForeignKey('orders.order_id', ondelete='CASCADE'), nullable=False, index=True)
    sku = Column(String(50), ForeignKey('products.sku', ondelete='CASCADE'), nullable=False, index=True)
    need_qty = Column(Integer)
    available_qty = Column(Integer)
    deficit_qty = Column(Integer)
    supplier_recommended = Column(String(255))
    created_at = Column(DateTime, default=datetime.now)

class ResetToken(Base):
    __tablename__ = 'reset_tokens'
    
    id = Column(Integer, primary_key=True)
    token = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(50), nullable=False, index=True)
    role = Column(Enum('owner', 'customer', name='token_role_enum'), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.now)


# ==================================================
# DATABASE SESSION
# ==================================================

class Database:
    """Database connection manager"""
    
    def __init__(self):
        self.engine = None
        self.session_factory = None
        self.Session = None
        
    def connect(self):
        """Connect to MySQL database"""
        cfg = config.Config()
        self.engine = create_engine(
            cfg.DATABASE_URI,
            pool_pre_ping=True,
            pool_recycle=3600,
            echo=cfg.DEBUG
        )
        self.session_factory = sessionmaker(bind=self.engine)
        self.Session = scoped_session(self.session_factory)
        return self
    
    def create_tables(self):
        """Create all tables"""
        if self.engine:
            Base.metadata.create_all(self.engine)
    
    def get_session(self):
        """Get database session"""
        if not self.Session:
            raise RuntimeError("Database not connected. Call connect() first.")
        return self.Session()
    
    def close(self):
        """Close all sessions"""
        if self.Session:
            self.Session.remove()

# Global database instance
db = Database()

