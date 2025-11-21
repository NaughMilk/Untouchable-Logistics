"""
Application initialization
Sets up database connection and creates tables if needed
"""
import warnings
import importlib
from datetime import datetime
from stores.store import DB


def _update_db_references(new_db, use_mysql_flag: bool):
    """Ensure every module that cached DB uses the latest instance."""
    try:
        store_module = importlib.import_module("stores.store")
        store_module.DB = new_db
    except Exception as e:
        print(f"[WARN] Cannot update stores.store DB reference: {e}")

    try:
        app_module = importlib.import_module("app")
        app_module.DB = new_db
        app_module.USE_MYSQL = use_mysql_flag
    except Exception as e:
        print(f"[WARN] Cannot update app.DB reference: {e}")

    for module_name in ("owner.views", "customer.views"):
        try:
            module = importlib.import_module(module_name)
            module.DB = new_db
        except Exception as e:
            print(f"[WARN] Cannot update {module_name}.DB reference: {e}")

def init_sample_data_once():
    """Initialize sample data if DB is empty"""
    from stores.store import DB
    
    # Check if already initialized
    if DB.get("DSS", {}).get("P2", {}).get("forecast"):
        return  # Already initialized
    
    print("[INFO] Initializing sample data...")
    
    try:
        from datetime import datetime, timedelta
        
        # 1. Sample DSS P2 forecast
        DB.setdefault("DSS", {})["P2"] = {
            "forecast": {
                "FF01": {"avg_per_day": 1.0, "horizon_days": 7, "window_days": 14, "demand_next": 7, "method": "auto"},
                "FF02": {"avg_per_day": 0.5, "horizon_days": 7, "window_days": 14, "demand_next": 3, "method": "auto"},
                "FF03": {"avg_per_day": 1.5, "horizon_days": 7, "window_days": 14, "demand_next": 10, "method": "auto"},
            },
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
        
        # 2. Sample DSS P4 plan
        DB.setdefault("DSS", {})["P4"] = {
            "plan_rows": [
                {
                    "date": datetime.now().date().isoformat(),
                    "sku": "FF01", "qty": 0,
                    "avg_per_day": 1.0, "need_cycle": 7, "cycle_days": 7,
                    "rop": 10, "order_up_to": 50, "on_order": 0,
                    "lead_time_days": 2, "safety_stock": 3,
                    "note": "Tồn 40 + Đang về 0 ≥ ROP 10 – chưa cần nhập"
                }
            ],
            "by_sku": {"FF01": {"sku": "FF01", "qty_suggest": 0, "avg_per_day": 1.0}},
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
        
        # 3. Sample orders - Không tạo đơn mẫu, để người dùng tự đặt
        DB.setdefault("D10", {})["orders"] = []
        
        # 4. Sample customers
        DB.setdefault("customers", {})
        if not DB["customers"].get(1):  # alice
            DB["customers"][1] = {
                "id": 1,
                "username": "alice",
                "role": "customer",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "full_name": "",
                "phone": "",
                "address_line": "",
                "ward": "",
                "district": "",
                "province": "",
                "note": "",
            }
        if not DB["customers"].get(2):  # bob
            DB["customers"][2] = {
                "id": 2,
                "username": "bob",
                "role": "customer",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "full_name": "",
                "phone": "",
                "address_line": "",
                "ward": "",
                "district": "",
                "province": "",
                "note": "",
            }
        # Set customer sequence to 2 so next_customer_id will return 3
        DB["_cust_seq"] = 2
        
        # 5. Sample sales history
        sales = []
        for i in range(7):
            date = datetime.now() - timedelta(days=i)
            sales.append({"date": date.date().isoformat(), "sku": "FF01", "qty": 1 + (i % 2), 
                         "price": 189000, "customer": "alice", "order_id": f"DEMO{i:03d}"})
        
        DB.setdefault("D1", {})["sales_history"] = sales
        
        # 6. CFG
        DB["CFG"] = {"company_name": "Untouchable Logistics", "lead_time_days": 2}
        
        # 7. Run P6 to create delivery schedule
        try:
            from services.scheduler import plan_delivery_for_all
            
            result = plan_delivery_for_all(
                DB,
                daily_cap=50,
                many_qty=10,
                short_days=2,
                include_ok_suppliers=True,
                commit=False
            )
            
            # Store in DSS.P6
            DB.setdefault("DSS", {}).setdefault("P6", {})["delivery_schedule"] = result.get("delivery_schedule", [])
            DB["DSS"]["P6"]["priority_board"] = result.get("priority_board", [])
            DB["DSS"]["P6"]["shortages"] = result.get("shortages", [])
            DB["DSS"]["P6"]["generated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            DB["DSS"]["P6"]["config"] = result.get("config", {})
            
            print(f"[OK] Created P6 schedule with {len(result.get('delivery_schedule', []))} orders")
        except Exception as e:
            print(f"[WARN] Could not create P6: {e}")
        
        print("[OK] Sample data initialized")
        
    except Exception as e:
        print(f"[WARN] Could not create sample data: {e}")

def init_app(app):
    """Initialize Flask app with optional MySQL database"""
    use_mysql = False
    
    try:
        # Try to connect to MySQL
        from database import db
        from database_driver import DB as MySQL_DB
        
        print("[INFO] Attempting MySQL connection...")
        db.connect()
        
        # Create tables if they don't exist
        with app.app_context():
            db.create_tables()
            print("[OK] Database tables created/verified")
        
        # Initialize DB driver (test session) và cập nhật reference
        MySQL_DB.get_session()
        print("[OK] MySQL database connected successfully")
        _update_db_references(MySQL_DB, True)
        use_mysql = True
        
        # Load users from MySQL into USERS dict
        with app.app_context():
            from stores.users import USERS
            from database import User, Customer, Order, OrderLine, Product, Inventory
            
            session = MySQL_DB.get_session()
            try:
                # Load users
                mysql_users = session.query(User).all()
                print(f"[INFO] Loading {len(mysql_users)} users from MySQL...")
                
                for user in mysql_users:
                    # Đảm bảo password_hash không None hoặc empty
                    password_hash = user.password_hash
                    if not password_hash or len(password_hash.strip()) == 0:
                        print(f"[WARN] User {user.username} has empty password_hash, skipping...")
                        continue
                    
                    USERS[user.username] = {
                        "password_hash": password_hash,
                        "role": user.role,
                        "email": user.email or "",
                        "created_at": user.created_at.isoformat() if user.created_at else None
                    }
                
                print(f"[OK] Loaded {len(USERS)} users into USERS dict")
                
                # Load và log thông tin customers
                customers = session.query(Customer).all()
                print(f"[OK] Found {len(customers)} customers in MySQL")
                for cust in customers:
                    try:
                        full_name = (cust.full_name or "N/A").encode('ascii', 'ignore').decode('ascii')
                        print(f"  - Customer: {cust.username} (ID: {cust.id}) - {full_name}")
                    except:
                        print(f"  - Customer: {cust.username} (ID: {cust.id})")
                
                # Load và log thông tin orders
                try:
                    orders = session.query(Order).all()
                except LookupError as e:
                    session.rollback()
                    print(f"[WARN] Invalid order statuses detected during init: {e}")
                    from utils.status_mapper import normalize_order_status_column
                    try:
                        normalized = normalize_order_status_column(session)
                        print(f"[OK] Normalized {normalized} legacy order statuses in MySQL")
                    except Exception as norm_err:
                        print(f"[ERROR] Cannot normalize order statuses: {norm_err}")
                        raise
                    orders = session.query(Order).all()
                print(f"[OK] Found {len(orders)} orders in MySQL")
                
                # Đếm orders theo status
                status_count = {}
                for order in orders:
                    status = order.status
                    status_count[status] = status_count.get(status, 0) + 1
                
                print(f"  Orders by status:")
                for status, count in status_count.items():
                    print(f"    - {status}: {count} orders")
                
                # Load và log thông tin products
                products = session.query(Product).all()
                print(f"[OK] Found {len(products)} products in MySQL")
                
                # Load và log thông tin inventory
                inventory = session.query(Inventory).all()
                total_qty = sum(inv.quantity for inv in inventory)
                print(f"[OK] Found {len(inventory)} inventory records (Total quantity: {total_qty})")
                
                # Log một số orders mẫu
                if orders:
                    print(f"\nSample orders (latest 3):")
                    latest_orders = sorted(orders, key=lambda x: x.created_at or datetime.min, reverse=True)[:3]
                    for order in latest_orders:
                        lines_count = session.query(OrderLine).filter(OrderLine.order_id == order.order_id).count()
                        total_str = f"{order.total:,.0f}" if order.total else "0"
                        print(f"  - {order.order_id}: {order.customer} - {order.status} - {lines_count} items - {total_str} VND")
                
            except Exception as e:
                print(f"[WARN] Could not load data from MySQL: {e}")
                import traceback
                traceback.print_exc()
            finally:
                session.close()
        
        # Register teardown to close database session và auto-commit
        @app.teardown_appcontext
        def shutdown_db(exception=None):
            try:
                # Auto-commit trước khi đóng session
                MySQL_DB.commit()
                MySQL_DB.close()
            except:
                pass
        
        # Auto-commit sau mỗi request để đảm bảo dữ liệu được lưu
        @app.after_request
        def auto_commit_after_request(response):
            try:
                MySQL_DB.commit()
            except:
                pass
            return response
        
    except ImportError:
        print("[INFO] MySQL modules not available, using in-memory database")
    except Exception as e:
        print(f"[WARN] Cannot connect to MySQL: {type(e).__name__}")
        print("[INFO] Using in-memory database instead")
        _update_db_references(DB, False)
    
    # Initialize sample data for in-memory DB (only if not using MySQL)
    if not use_mysql:
        with app.app_context():
            # Load data from files
            from utils.save_data import load_all, load_users, save_all
            load_all(DB)
            
            # Load users from file storage
            from stores.users import USERS
            # Lưu default users trước (tránh mất khi update)
            default_users = USERS.copy()
            loaded_users = load_users()
            if loaded_users:
                # Merge: giữ default users và update với users từ file
                # Users từ file sẽ ghi đè default nếu cùng username
                for username, user_data in loaded_users.items():
                    USERS[username] = user_data
            # Nếu không có file hoặc file không có default users, giữ nguyên default
            # Đảm bảo default users luôn tồn tại
            for username, user_data in default_users.items():
                if username not in USERS:
                    USERS[username] = user_data
            print(f"[OK] Loaded {len(USERS)} users (including defaults)")
            
            # Init full inventory cho tất cả SKU
            from init_full_inventory import init_full_inventory
            init_full_inventory()
            
            # Init sample data only if empty
            if not DB.get("D10", {}).get("orders"):
                init_sample_data_once()
            else:
                print(f"[OK] Loaded {len(DB.get('D10', {}).get('orders', []))} orders from storage")
            
            # Auto-save decorator
            @app.after_request
            def save_data_after_request(response):
                save_all(DB)
                return response
    
    return app

