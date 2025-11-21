"""
Script migration toàn bộ dữ liệu từ JSON files và in-memory DB vào MySQL
Chạy script này để chuyển tất cả dữ liệu hiện có vào MySQL
"""
import sys
import json
import os
from datetime import datetime
from werkzeug.security import generate_password_hash

# Import database
from database import db, Base
from database import (
    User, Customer, Product, Inventory, SalesHistory, Supplier,
    Order, OrderLine, DeliverySchedule, ScheduleItem, Notification,
    DSSForecast, DSSPlan, Config, StockShortage, ResetToken
)
from config import Config as AppConfig

# Import in-memory DB và utils
from stores.store import DB as StoreDB
from utils.save_data import (
    load_orders, load_inventory, load_sales, load_dss,
    load_customers, load_users, load_notifications, load_delivery_schedule
)

DATA_DIR = "data"

def migrate_all_data():
    """Migrate tất cả dữ liệu từ JSON và in-memory vào MySQL"""
    print("=" * 60)
    print("🔄 MIGRATION: Chuyển dữ liệu từ JSON/In-Memory vào MySQL")
    print("=" * 60)
    
    # 1. Kết nối database
    print("\n[1/8] Kết nối MySQL...")
    try:
        cfg = AppConfig()
        db.connect()
        print(f"✅ Đã kết nối: {cfg.DB_NAME}@{cfg.DB_HOST}:{cfg.DB_PORT}")
    except Exception as e:
        print(f"❌ Lỗi kết nối MySQL: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # 2. Tạo tables
    print("\n[2/8] Tạo tables...")
    try:
        with db.engine.connect() as conn:
            Base.metadata.create_all(db.engine)
        print("✅ Tables đã được tạo/kiểm tra")
    except Exception as e:
        print(f"❌ Lỗi tạo tables: {e}")
        return False
    
    session = db.get_session()
    
    try:
        # 3. Migrate USERS
        print("\n[3/8] Migrate USERS...")
        users_data = {}
        
        # Load từ file JSON
        try:
            users_data = load_users()
            print(f"  📁 Đã load {len(users_data)} users từ file JSON")
        except Exception as e:
            print(f"  ⚠️ Không load được từ file: {e}")
        
        # Load từ in-memory
        from stores.users import USERS
        for username, user_info in USERS.items():
            if username not in users_data:
                users_data[username] = user_info
                print(f"  💾 Thêm user từ in-memory: {username}")
        
        # Migrate vào MySQL
        users_migrated = 0
        for username, user_info in users_data.items():
            existing = session.query(User).filter(User.username == username).first()
            if not existing:
                new_user = User(
                    username=username,
                    password_hash=user_info.get("password_hash", ""),
                    role=user_info.get("role", "customer"),
                    email=user_info.get("email"),
                    created_at=datetime.fromisoformat(user_info.get("created_at", datetime.now().isoformat())) if isinstance(user_info.get("created_at"), str) else datetime.now()
                )
                session.add(new_user)
                users_migrated += 1
        session.commit()
        print(f"  ✅ Đã migrate {users_migrated} users mới")
        
        # 4. Migrate CUSTOMERS
        print("\n[4/8] Migrate CUSTOMERS...")
        customers_data = {}
        
        # Load từ file JSON
        try:
            customers_data = load_customers()
            print(f"  📁 Đã load {len(customers_data)} customers từ file JSON")
        except Exception as e:
            print(f"  ⚠️ Không load được từ file: {e}")
        
        # Load từ in-memory
        in_memory_customers = StoreDB.get("customers", {})
        for cid, customer_info in in_memory_customers.items():
            if cid not in customers_data:
                customers_data[cid] = customer_info
                print(f"  💾 Thêm customer từ in-memory: ID {cid}")
        
        # Migrate vào MySQL
        customers_migrated = 0
        for cid, customer_info in customers_data.items():
            username = customer_info.get("username", "")
            if not username:
                continue
            
            # Tìm user_id từ User table
            user = session.query(User).filter(User.username == username).first()
            if not user:
                print(f"  ⚠️ Không tìm thấy user '{username}' cho customer {cid}, bỏ qua")
                continue
            
            existing = session.query(Customer).filter(
                (Customer.id == int(cid)) | (Customer.username == username)
            ).first()
            
            if not existing:
                new_customer = Customer(
                    id=int(cid) if isinstance(cid, (int, str)) and str(cid).isdigit() else None,
                    user_id=user.id,
                    username=username,
                    full_name=customer_info.get("full_name", ""),
                    phone=customer_info.get("phone", ""),
                    address_line=customer_info.get("address_line", ""),
                    ward=customer_info.get("ward", ""),
                    district=customer_info.get("district", ""),
                    province=customer_info.get("province", ""),
                    note=customer_info.get("note", ""),
                    created_at=datetime.fromisoformat(customer_info.get("created_at", datetime.now().isoformat())) if isinstance(customer_info.get("created_at"), str) else datetime.now(),
                    updated_at=datetime.fromisoformat(customer_info.get("updated_at", datetime.now().isoformat())) if isinstance(customer_info.get("updated_at"), str) else datetime.now()
                )
                session.add(new_customer)
                customers_migrated += 1
        session.commit()
        print(f"  ✅ Đã migrate {customers_migrated} customers mới")
        
        # 5. Migrate PRODUCTS (từ CATALOG)
        print("\n[5/8] Migrate PRODUCTS từ CATALOG...")
        catalog = StoreDB.get("CATALOG", {})
        products_migrated = 0
        
        for category, products in catalog.items():
            for product in products:
                sku = product.get("sku")
                if not sku:
                    continue
                
                existing = session.query(Product).filter(Product.sku == sku).first()
                if not existing:
                    new_product = Product(
                        sku=sku,
                        name=product.get("name", sku),
                        category=category,
                        unit=product.get("unit", "kg"),
                        price=float(product.get("price", 0)),
                        brand=product.get("brand", ""),
                        image_url=product.get("image_url", ""),
                        description=product.get("description", "")
                    )
                    session.add(new_product)
                    products_migrated += 1
        session.commit()
        print(f"  ✅ Đã migrate {products_migrated} products mới")
        
        # 6. Migrate INVENTORY
        print("\n[6/8] Migrate INVENTORY...")
        inventory_data = {}
        
        # Load từ file JSON
        try:
            inventory_data = load_inventory()
            print(f"  📁 Đã load {len(inventory_data)} items từ file JSON")
        except Exception as e:
            print(f"  ⚠️ Không load được từ file: {e}")
        
        # Load từ in-memory
        in_memory_inv = StoreDB.get("D3", {}).get("inventory_realtime", {})
        for sku, qty in in_memory_inv.items():
            if sku not in inventory_data:
                inventory_data[sku] = qty
                print(f"  💾 Thêm inventory từ in-memory: {sku}")
        
        # Migrate vào MySQL
        inventory_migrated = 0
        inventory_updated = 0
        for sku, quantity in inventory_data.items():
            inv = session.query(Inventory).filter(Inventory.sku == sku).first()
            if not inv:
                # Tạo product nếu chưa có
                product = session.query(Product).filter(Product.sku == sku).first()
                if not product:
                    # Tạo product mặc định
                    product = Product(
                        sku=sku,
                        name=sku,
                        category="Khác",
                        unit="kg",
                        price=0
                    )
                    session.add(product)
                    session.flush()
                
                new_inv = Inventory(
                    sku=sku,
                    quantity=int(quantity or 0),
                    on_order=int(StoreDB.get("D3", {}).get("on_order", {}).get(sku, 0) or 0),
                    safety_stock=0
                )
                session.add(new_inv)
                inventory_migrated += 1
            else:
                # Update nếu cần
                if inv.quantity != int(quantity or 0):
                    inv.quantity = int(quantity or 0)
                    inventory_updated += 1
        session.commit()
        print(f"  ✅ Đã migrate {inventory_migrated} items mới, update {inventory_updated} items")
        
        # 7. Migrate SUPPLIERS
        print("\n[7/8] Migrate SUPPLIERS...")
        suppliers_data = StoreDB.get("D4", {}).get("suppliers", {})
        suppliers_migrated = 0
        
        for sku, supplier_info in suppliers_data.items():
            if not isinstance(supplier_info, dict):
                continue
            
            # Primary supplier
            if "primary" in supplier_info and supplier_info["primary"]:
                primary = supplier_info["primary"]
                existing = session.query(Supplier).filter(
                    Supplier.sku == sku,
                    Supplier.supplier_role == "primary"
                ).first()
                if not existing:
                    supplier = Supplier(
                        sku=sku,
                        supplier_name=primary.get("name", ""),
                        supplier_role="primary",
                        cost=float(primary.get("cost", 0)),
                        leadtime=int(primary.get("leadtime", 2)),
                        reliability=float(primary.get("reliability", 0.9))
                    )
                    session.add(supplier)
                    suppliers_migrated += 1
            
            # Alternate suppliers
            if "alts" in supplier_info and isinstance(supplier_info["alts"], list):
                for alt in supplier_info["alts"]:
                    if not isinstance(alt, dict):
                        continue
                    existing = session.query(Supplier).filter(
                        Supplier.sku == sku,
                        Supplier.supplier_name == alt.get("name", ""),
                        Supplier.supplier_role == "alt"
                    ).first()
                    if not existing:
                        supplier = Supplier(
                            sku=sku,
                            supplier_name=alt.get("name", ""),
                            supplier_role="alt",
                            cost=float(alt.get("cost", 0)),
                            leadtime=int(alt.get("leadtime", 3)),
                            reliability=float(alt.get("reliability", 0.9))
                        )
                        session.add(supplier)
                        suppliers_migrated += 1
        session.commit()
        print(f"  ✅ Đã migrate {suppliers_migrated} suppliers mới")
        
        # 8. Migrate SALES HISTORY
        print("\n[8/9] Migrate SALES HISTORY...")
        sales_data = []
        
        # Load từ file JSON
        try:
            sales_data = load_sales()
            print(f"  📁 Đã load {len(sales_data)} records từ file JSON")
        except Exception as e:
            print(f"  ⚠️ Không load được từ file: {e}")
        
        # Load từ in-memory
        in_memory_sales = StoreDB.get("D1", {}).get("sales_history", [])
        sales_data.extend(in_memory_sales)
        
        # Remove duplicates
        seen = set()
        unique_sales = []
        for sale in sales_data:
            key = (sale.get("date"), sale.get("sku"), sale.get("order_id"), sale.get("qty"))
            if key not in seen:
                seen.add(key)
                unique_sales.append(sale)
        
        sales_migrated = 0
        for sale in unique_sales:
            date_str = sale.get("date", "")
            if not date_str:
                continue
            
            try:
                sale_date = datetime.fromisoformat(date_str).date() if "T" not in date_str else datetime.fromisoformat(date_str.split("T")[0]).date()
            except:
                try:
                    sale_date = datetime.strptime(date_str[:10], "%Y-%m-%d").date()
                except:
                    continue
            
            # Check if exists
            existing = session.query(SalesHistory).filter(
                SalesHistory.date == sale_date,
                SalesHistory.sku == sale.get("sku", ""),
                SalesHistory.order_id == sale.get("order_id", "")
            ).first()
            
            if not existing:
                new_sale = SalesHistory(
                    date=sale_date,
                    sku=sale.get("sku", ""),
                    qty=int(sale.get("qty", 0) or 0),
                    price=float(sale.get("price", 0) or 0),
                    customer=sale.get("customer", ""),
                    order_id=sale.get("order_id", "")
                )
                session.add(new_sale)
                sales_migrated += 1
        session.commit()
        print(f"  ✅ Đã migrate {sales_migrated} sales records mới")
        
        # Helper function để map status từ tiếng Việt sang enum
        def map_order_status(status_str):
            """Map order status từ tiếng Việt sang enum values"""
            if not status_str:
                return 'NEW'
            
            status_str = str(status_str).strip()
            
            # Mapping từ tiếng Việt sang enum
            status_mapping = {
                'không đủ khả năng đáp ứng': 'REJECTED',
                'không đủ khả năng': 'REJECTED',
                'đủ khả năng đáp ứng': 'APPROVED',
                'đủ khả năng': 'APPROVED',
                'chờ xử lý': 'PENDING',
                'đã xác nhận': 'CONFIRMED',
                'mới': 'NEW',
                'new': 'NEW',
                'pending': 'PENDING',
                'approved': 'APPROVED',
                'confirmed': 'CONFIRMED',
                'rejected': 'REJECTED'
            }
            
            # Tìm match (case-insensitive)
            status_lower = status_str.lower()
            for key, value in status_mapping.items():
                if key in status_lower:
                    return value
            
            # Nếu không match, kiểm tra xem có phải enum value không
            if status_str.upper() in ['NEW', 'PENDING', 'APPROVED', 'CONFIRMED', 'REJECTED']:
                return status_str.upper()
            
            # Default
            return 'NEW'
        
        # 9. Migrate ORDERS
        print("\n[9/10] Migrate ORDERS...")
        orders_data = []
        
        # Load từ file JSON
        try:
            orders_data = load_orders()
            print(f"  📁 Đã load {len(orders_data)} orders từ file JSON")
        except Exception as e:
            print(f"  ⚠️ Không load được từ file: {e}")
        
        # Load từ in-memory
        in_memory_orders = StoreDB.get("D10", {}).get("orders", [])
        orders_data.extend(in_memory_orders)
        
        # Remove duplicates
        seen_order_ids = set()
        unique_orders = []
        for order in orders_data:
            order_id = order.get("id", "")
            if order_id and order_id not in seen_order_ids:
                seen_order_ids.add(order_id)
                unique_orders.append(order)
        
        orders_migrated = 0
        for order_data in unique_orders:
            order_id = order_data.get("id", "")
            if not order_id:
                continue
            
            # Query order_id trực tiếp để tránh lỗi nếu status không hợp lệ
            try:
                existing = session.query(Order.order_id).filter(Order.order_id == order_id).first()
            except Exception as e:
                # Nếu có lỗi khi query (có thể do status không hợp lệ), bỏ qua và tiếp tục
                print(f"  ⚠️ Lỗi khi query order {order_id}: {e}")
                existing = None
            
            if not existing:
                try:
                    created_at = datetime.fromisoformat(order_data.get("created_at", datetime.now().isoformat())) if isinstance(order_data.get("created_at"), str) else datetime.now()
                except:
                    created_at = datetime.now()
                
                # Map status từ tiếng Việt sang enum
                original_status = order_data.get("status", "NEW")
                mapped_status = map_order_status(original_status)
                
                window = order_data.get("window", {})
                new_order = Order(
                    order_id=order_id,
                    customer=order_data.get("customer", ""),
                    total=float(order_data.get("total", 0) or 0),
                    status=mapped_status,  # Sử dụng mapped status
                    window_min=int(window.get("min", 0)) if isinstance(window, dict) else 0,
                    window_max=int(window.get("max", 0)) if isinstance(window, dict) else 0,
                    created_at=created_at
                )
                session.add(new_order)
                session.flush()
                
                # Add order lines
                for line in order_data.get("lines", []):
                    order_line = OrderLine(
                        order_id=order_id,
                        sku=line.get("sku", ""),
                        qty=int(line.get("qty", 0) or 0),
                        price=float(line.get("price", 0) or 0)
                    )
                    session.add(order_line)
                
                orders_migrated += 1
        session.commit()
        print(f"  ✅ Đã migrate {orders_migrated} orders mới")
        
        # 10. Migrate DELIVERY SCHEDULE
        print("\n[10/12] Migrate DELIVERY SCHEDULE...")
        schedule_data = {}
        
        # Load từ file JSON
        try:
            schedule_data = load_delivery_schedule()
            print(f"  📁 Đã load delivery schedule từ file JSON")
        except Exception as e:
            print(f"  ⚠️ Không load được từ file: {e}")
        
        # Load từ in-memory
        in_memory_schedule = StoreDB.get("D7", {}).get("delivery_schedule", [])
        if in_memory_schedule:
            if isinstance(schedule_data, dict):
                schedule_data["delivery_schedule"] = in_memory_schedule
            else:
                schedule_data = {"delivery_schedule": in_memory_schedule}
        
        schedule_list = schedule_data.get("delivery_schedule", []) if isinstance(schedule_data, dict) else (schedule_data if isinstance(schedule_data, list) else [])
        schedule_migrated = 0
        schedule_skipped = 0
        
        # Lấy danh sách order_id đã có trong database để kiểm tra foreign key
        existing_order_ids = {o.order_id for o in session.query(Order.order_id).all()}
        
        for sched in schedule_list:
            schedule_id = sched.get("id", f"SCH-{sched.get('order_id', 'UNKNOWN')}")
            order_id = sched.get("order_id", "")
            
            if not order_id:
                continue
            
            # Kiểm tra order_id có tồn tại trong orders không (foreign key constraint)
            if order_id not in existing_order_ids:
                print(f"  ⚠️ Bỏ qua schedule {schedule_id}: order_id '{order_id}' không tồn tại trong orders")
                schedule_skipped += 1
                continue
            
            existing = session.query(DeliverySchedule).filter(DeliverySchedule.schedule_id == schedule_id).first()
            if not existing:
                try:
                    ship_date = datetime.fromisoformat(sched.get("ship_date", datetime.now().date().isoformat())).date() if isinstance(sched.get("ship_date"), str) else sched.get("ship_date")
                except:
                    ship_date = datetime.now().date()
                
                new_schedule = DeliverySchedule(
                    schedule_id=schedule_id,
                    order_id=order_id,
                    customer=sched.get("customer", ""),
                    ship_date=ship_date,
                    late=bool(sched.get("late", False)),
                    note=sched.get("note", ""),
                    stock_ok=bool(sched.get("stock_ok", True))
                )
                session.add(new_schedule)
                session.flush()
                
                # Add schedule items
                for item in sched.get("items", []):
                    schedule_item = ScheduleItem(
                        schedule_id=schedule_id,
                        sku=item.get("sku", ""),
                        qty=int(item.get("qty", 0) or 0),
                        before_qty=int(item.get("before", 0) or 0),
                        take_qty=int(item.get("take", 0) or 0),
                        after_qty=int(item.get("after", 0) or 0),
                        remain_qty=int(item.get("remain", 0) or 0)
                    )
                    session.add(schedule_item)
                
                schedule_migrated += 1
        session.commit()
        print(f"  ✅ Đã migrate {schedule_migrated} delivery schedules mới")
        if schedule_skipped > 0:
            print(f"  ⚠️ Đã bỏ qua {schedule_skipped} schedules (order_id không tồn tại)")
        
        # 11. Migrate DSS DATA (P2, P4, P6)
        print("\n[11/12] Migrate DSS DATA...")
        dss_data = {}
        
        # Load từ file JSON
        try:
            dss_data = load_dss()
            print(f"  📁 Đã load DSS data từ file JSON")
        except Exception as e:
            print(f"  ⚠️ Không load được từ file: {e}")
        
        # Load từ in-memory
        in_memory_dss = StoreDB.get("DSS", {})
        if in_memory_dss:
            for key, value in in_memory_dss.items():
                if key not in dss_data:
                    dss_data[key] = value
        
        # Migrate P2 Forecast
        p2_forecast = dss_data.get("P2", {}).get("forecast", {}) if isinstance(dss_data.get("P2"), dict) else {}
        p2_migrated = 0
        for sku, fc_data in p2_forecast.items():
            existing = session.query(DSSForecast).filter(DSSForecast.sku == sku).first()
            if not existing:
                new_fc = DSSForecast(
                    sku=sku,
                    avg_per_day=float(fc_data.get("avg_per_day", 0) or 0),
                    window_days=int(fc_data.get("window_days", 14) or 14),
                    horizon_days=int(fc_data.get("horizon_days", 7) or 7),
                    demand_next=int(fc_data.get("demand_next", 0) or 0),
                    method=fc_data.get("method", "auto")
                )
                session.add(new_fc)
                p2_migrated += 1
        session.commit()
        print(f"  ✅ Đã migrate {p2_migrated} P2 forecasts")
        
        # Migrate P4 Plan
        p4_plan = dss_data.get("P4", {}).get("plan_rows", []) if isinstance(dss_data.get("P4"), dict) else []
        p4_migrated = 0
        for plan_row in p4_plan:
            if not isinstance(plan_row, dict):
                continue
            sku = plan_row.get("sku", "")
            if not sku:
                continue
            
            try:
                plan_date = datetime.fromisoformat(plan_row.get("date", datetime.now().date().isoformat())).date() if isinstance(plan_row.get("date"), str) else datetime.now().date()
            except:
                plan_date = datetime.now().date()
            
            existing = session.query(DSSPlan).filter(
                DSSPlan.sku == sku,
                DSSPlan.date == plan_date
            ).first()
            
            if not existing:
                new_plan = DSSPlan(
                    sku=sku,
                    date=plan_date,
                    qty_suggest=int(plan_row.get("qty", 0) or 0),
                    avg_per_day=float(plan_row.get("avg_per_day", 0) or 0),
                    need_cycle=int(plan_row.get("need_cycle", 0) or 0),
                    cycle_days=int(plan_row.get("cycle_days", 7) or 7),
                    rop=int(plan_row.get("rop", 0) or 0),
                    order_up_to=int(plan_row.get("order_up_to", 50) or 50),
                    on_order=int(plan_row.get("on_order", 0) or 0),
                    lead_time_days=int(plan_row.get("lead_time_days", 2) or 2),
                    safety_stock=int(plan_row.get("safety_stock", 0) or 0),
                    note=plan_row.get("note", "")
                )
                session.add(new_plan)
                p4_migrated += 1
        session.commit()
        print(f"  ✅ Đã migrate {p4_migrated} P4 plan rows")
        
        # 12. Migrate NOTIFICATIONS
        print("\n[12/12] Migrate NOTIFICATIONS...")
        notifs_data = {}
        
        # Load từ file JSON
        try:
            notifs_data = load_notifications()
            print(f"  📁 Đã load notifications từ file JSON")
        except Exception as e:
            print(f"  ⚠️ Không load được từ file: {e}")
        
        # Load từ in-memory
        in_memory_notifs = StoreDB.get("NOTIFS", {})
        if in_memory_notifs:
            for key, value in in_memory_notifs.items():
                if key not in notifs_data:
                    notifs_data[key] = value
        
        notifs_migrated = 0
        # Owner notifications
        owner_notifs = notifs_data.get("owner", [])
        for notif in owner_notifs:
            notif_id = notif.get("id", "")
            if not notif_id:
                continue
            
            existing = session.query(Notification).filter(Notification.notification_id == notif_id).first()
            if not existing:
                try:
                    created_at = datetime.fromisoformat(notif.get("created_at", datetime.now().isoformat())) if isinstance(notif.get("created_at"), str) else datetime.now()
                except:
                    created_at = datetime.now()
                
                new_notif = Notification(
                    notification_id=notif_id,
                    recipient=notif.get("recipient", ""),
                    recipient_role="owner",
                    type=notif.get("type", "info"),
                    title=notif.get("title", ""),
                    message=notif.get("message", notif.get("body", "")),
                    order_id=notif.get("order_id", ""),
                    customer=notif.get("customer", ""),
                    read=bool(notif.get("read", False)),
                    created_at=created_at
                )
                session.add(new_notif)
                notifs_migrated += 1
        
        # Customer notifications
        customer_notifs = notifs_data.get("customer", {})
        if isinstance(customer_notifs, dict):
            for username, user_notifs in customer_notifs.items():
                for notif in user_notifs:
                    notif_id = notif.get("id", "")
                    if not notif_id:
                        continue
                    
                    existing = session.query(Notification).filter(Notification.notification_id == notif_id).first()
                    if not existing:
                        try:
                            created_at = datetime.fromisoformat(notif.get("created_at", datetime.now().isoformat())) if isinstance(notif.get("created_at"), str) else datetime.now()
                        except:
                            created_at = datetime.now()
                        
                        new_notif = Notification(
                            notification_id=notif_id,
                            recipient=username,
                            recipient_role="customer",
                            type=notif.get("type", "info"),
                            title=notif.get("title", ""),
                            message=notif.get("message", ""),
                            order_id=notif.get("order_id", ""),
                            read=bool(notif.get("read", False)),
                            created_at=created_at
                        )
                        session.add(new_notif)
                        notifs_migrated += 1
        
        session.commit()
        print(f"  ✅ Đã migrate {notifs_migrated} notifications mới")
        
        # 13. Migrate CONFIG
        print("\n[13/13] Migrate CONFIG...")
        cfg_data = StoreDB.get("CFG", {})
        config_migrated = 0
        
        for key, value in cfg_data.items():
            existing = session.query(Config).filter(Config.config_key == key).first()
            if not existing:
                new_cfg = Config(
                    config_key=key,
                    config_value=str(value),
                    category="system"
                )
                session.add(new_cfg)
                config_migrated += 1
            else:
                existing.config_value = str(value)
        
        session.commit()
        print(f"  ✅ Đã migrate {config_migrated} config entries")
        
        # Summary
        print("\n" + "=" * 60)
        print("✅ MIGRATION HOÀN TẤT!")
        print("=" * 60)
        print("\n📊 Tổng kết dữ liệu đã migrate:")
        print(f"  - Users: {session.query(User).count()}")
        print(f"  - Customers: {session.query(Customer).count()}")
        print(f"  - Products: {session.query(Product).count()}")
        print(f"  - Inventory: {session.query(Inventory).count()}")
        print(f"  - Suppliers: {session.query(Supplier).count()}")
        print(f"  - Sales History: {session.query(SalesHistory).count()}")
        print(f"  - Orders: {session.query(Order).count()}")
        print(f"  - Delivery Schedules: {session.query(DeliverySchedule).count()}")
        print(f"  - DSS Forecasts: {session.query(DSSForecast).count()}")
        print(f"  - DSS Plans: {session.query(DSSPlan).count()}")
        print(f"  - Notifications: {session.query(Notification).count()}")
        print(f"  - Config: {session.query(Config).count()}")
        print("\n💡 Bây giờ bạn có thể chạy app.py và hệ thống sẽ đọc từ MySQL!")
        print("   Đảm bảo app_init.py đã được cấu hình để sử dụng MySQL.")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Lỗi trong quá trình migration: {e}")
        import traceback
        traceback.print_exc()
        session.rollback()
        return False
    finally:
        session.close()


if __name__ == "__main__":
    try:
        success = migrate_all_data()
        if success:
            print("\n✅ Migration thành công!")
            sys.exit(0)
        else:
            print("\n❌ Migration thất bại!")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n⚠️ Migration bị hủy bởi người dùng")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

