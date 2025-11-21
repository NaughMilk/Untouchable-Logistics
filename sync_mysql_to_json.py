"""
Script để đồng bộ dữ liệu từ MySQL vào JSON files
1. Backup JSON files hiện tại
2. Xóa/clear JSON files cũ
3. Export dữ liệu từ MySQL vào JSON files
"""
import sys
import io
import os
import shutil
import json
from datetime import datetime, date
from pathlib import Path

# Fix encoding cho Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from database import db
from database import (
    User, Customer, Product, Inventory, SalesHistory, Supplier,
    Order, OrderLine, DeliverySchedule, ScheduleItem, Notification,
    DSSForecast, DSSPlan, Config
)
from config import Config as AppConfig

DATA_DIR = "data"
BACKUP_DIR = "data_backup"

def backup_json_files():
    """Backup JSON files hiện tại"""
    print("=" * 60)
    print("📦 BACKUP JSON FILES")
    print("=" * 60)
    
    if not os.path.exists(DATA_DIR):
        print("⚠️ Thư mục data không tồn tại, bỏ qua backup")
        return
    
    # Tạo thư mục backup với timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"{BACKUP_DIR}_{timestamp}"
    os.makedirs(backup_path, exist_ok=True)
    
    json_files = [
        "orders.json",
        "inventory.json",
        "sales.json",
        "dss.json",
        "customers.json",
        "users.json",
        "notifications.json",
        "delivery_schedule.json",
        "customer_seq.json"
    ]
    
    backed_up = 0
    for json_file in json_files:
        src = os.path.join(DATA_DIR, json_file)
        if os.path.exists(src):
            dst = os.path.join(backup_path, json_file)
            shutil.copy2(src, dst)
            backed_up += 1
            print(f"  ✅ Đã backup: {json_file}")
    
    print(f"\n✅ Đã backup {backed_up} files vào {backup_path}")
    return backup_path

def clear_json_files():
    """Xóa hoặc clear JSON files"""
    print("\n" + "=" * 60)
    print("🗑️  XÓA JSON FILES CŨ")
    print("=" * 60)
    
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR, exist_ok=True)
        print("✅ Đã tạo thư mục data")
        return
    
    json_files = [
        "orders.json",
        "inventory.json",
        "sales.json",
        "dss.json",
        "customers.json",
        "users.json",
        "notifications.json",
        "delivery_schedule.json",
        "customer_seq.json"
    ]
    
    cleared = 0
    for json_file in json_files:
        file_path = os.path.join(DATA_DIR, json_file)
        if os.path.exists(file_path):
            # Xóa file
            os.remove(file_path)
            cleared += 1
            print(f"  ✅ Đã xóa: {json_file}")
    
    print(f"\n✅ Đã xóa {cleared} files")

def export_orders(session):
    """Export orders từ MySQL"""
    print("\n[1/8] Export Orders...")
    orders = session.query(Order).order_by(Order.created_at.desc()).all()
    orders_list = []
    
    for order in orders:
        # Lấy order lines
        lines = session.query(OrderLine).filter(OrderLine.order_id == order.order_id).all()
        
        order_data = {
            "id": order.order_id,
            "order_id": order.order_id,
            "customer": order.customer,
            "total": float(order.total) if order.total else 0,
            "status": order.status,
            "window": {
                "min": order.window_min,
                "max": order.window_max
            },
            "lines": [
                {
                    "sku": line.sku,
                    "qty": line.qty,
                    "price": float(line.price) if line.price else 0
                }
                for line in lines
            ],
            "created_at": order.created_at.isoformat() if order.created_at else datetime.now().isoformat()
        }
        orders_list.append(order_data)
    
    # Save to JSON
    with open(f"{DATA_DIR}/orders.json", "w", encoding="utf-8") as f:
        json.dump(orders_list, f, default=str, indent=2, ensure_ascii=False)
    
    print(f"  ✅ Đã export {len(orders_list)} orders")

def export_inventory(session):
    """Export inventory từ MySQL"""
    print("\n[2/8] Export Inventory...")
    inventory_list = session.query(Inventory).all()
    inventory_dict = {}
    
    for inv in inventory_list:
        inventory_dict[inv.sku] = {
            "sku": inv.sku,
            "quantity": inv.quantity,
            "on_order": inv.on_order if inv.on_order else 0,
            "safety_stock": inv.safety_stock if inv.safety_stock else 0
        }
    
    # Save to JSON
    with open(f"{DATA_DIR}/inventory.json", "w", encoding="utf-8") as f:
        json.dump(inventory_dict, f, default=str, indent=2, ensure_ascii=False)
    
    print(f"  ✅ Đã export {len(inventory_dict)} inventory records")

def export_sales_history(session):
    """Export sales history từ MySQL"""
    print("\n[3/8] Export Sales History...")
    sales = session.query(SalesHistory).order_by(SalesHistory.date.desc()).all()
    sales_list = []
    
    for sale in sales:
        sales_list.append({
            "date": sale.date.isoformat() if isinstance(sale.date, date) else str(sale.date),
            "sku": sale.sku,
            "qty": sale.qty,
            "price": float(sale.price) if sale.price else 0,
            "customer": sale.customer or "",
            "order_id": sale.order_id or ""
        })
    
    # Save to JSON
    with open(f"{DATA_DIR}/sales.json", "w", encoding="utf-8") as f:
        json.dump(sales_list, f, default=str, indent=2, ensure_ascii=False)
    
    print(f"  ✅ Đã export {len(sales_list)} sales records")

def export_dss_data(session):
    """Export DSS data (P2, P4) từ MySQL"""
    print("\n[4/8] Export DSS Data...")
    
    # P2: DSS Forecast
    forecasts = session.query(DSSForecast).all()
    forecast_dict = {}
    
    for f in forecasts:
        forecast_dict[f.sku] = {
            "avg_per_day": float(f.avg_per_day) if f.avg_per_day else 0,
            "horizon_days": f.horizon_days if f.horizon_days else 7,
            "window_days": f.window_days if f.window_days else 14,
            "demand_next": f.demand_next if f.demand_next else 0,
            "method": f.method or "auto"
        }
    
    # P4: DSS Plan
    plans = session.query(DSSPlan).order_by(DSSPlan.date.desc()).all()
    plan_rows = []
    
    for plan in plans:
        plan_rows.append({
            "date": plan.date.isoformat() if isinstance(plan.date, date) else str(plan.date),
            "sku": plan.sku,
            "qty": plan.qty_suggest if plan.qty_suggest else 0,
            "avg_per_day": float(plan.avg_per_day) if plan.avg_per_day else 0,
            "need_cycle": plan.need_cycle if plan.need_cycle else 0,
            "cycle_days": plan.cycle_days if plan.cycle_days else 0,
            "rop": plan.rop if plan.rop else 0,
            "order_up_to": plan.order_up_to if plan.order_up_to else 0,
            "on_order": plan.on_order if plan.on_order else 0,
            "lead_time_days": plan.lead_time_days if plan.lead_time_days else 0,
            "safety_stock": plan.safety_stock if plan.safety_stock else 0,
            "note": plan.note or ""
        })
    
    # Build DSS structure
    dss_data = {
        "P2": {
            "forecast": forecast_dict,
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        },
        "P4": {
            "plan_rows": plan_rows,
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
    }
    
    # Save to JSON
    with open(f"{DATA_DIR}/dss.json", "w", encoding="utf-8") as f:
        json.dump(dss_data, f, default=str, indent=2, ensure_ascii=False)
    
    print(f"  ✅ Đã export {len(forecast_dict)} forecasts và {len(plan_rows)} plan rows")

def export_customers(session):
    """Export customers từ MySQL"""
    print("\n[5/8] Export Customers...")
    customers = session.query(Customer).all()
    customers_dict = {}
    
    for cust in customers:
        customers_dict[str(cust.id)] = {
            "id": cust.id,
            "username": cust.username,
            "full_name": cust.full_name or "",
            "phone": cust.phone or "",
            "address_line": cust.address_line or "",
            "ward": cust.ward or "",
            "district": cust.district or "",
            "province": cust.province or "",
            "note": cust.note or "",
            "created_at": cust.created_at.isoformat() if cust.created_at else datetime.now().isoformat()
        }
    
    # Save to JSON
    with open(f"{DATA_DIR}/customers.json", "w", encoding="utf-8") as f:
        json.dump(customers_dict, f, default=str, indent=2, ensure_ascii=False)
    
    print(f"  ✅ Đã export {len(customers_dict)} customers")
    
    # Export customer sequence
    if customers:
        max_id = max(c.id for c in customers)
        with open(f"{DATA_DIR}/customer_seq.json", "w", encoding="utf-8") as f:
            json.dump({"seq": max_id}, f, indent=2)
        print(f"  ✅ Customer sequence: {max_id}")

def export_users(session):
    """Export users từ MySQL"""
    print("\n[6/8] Export Users...")
    users = session.query(User).all()
    users_dict = {}
    
    for user in users:
        users_dict[user.username] = {
            "username": user.username,
            "password_hash": user.password_hash,
            "role": user.role,
            "email": user.email or "",
            "created_at": user.created_at.isoformat() if user.created_at else datetime.now().isoformat()
        }
    
    # Save to JSON
    with open(f"{DATA_DIR}/users.json", "w", encoding="utf-8") as f:
        json.dump(users_dict, f, default=str, indent=2, ensure_ascii=False)
    
    print(f"  ✅ Đã export {len(users_dict)} users")

def export_notifications(session):
    """Export notifications từ MySQL"""
    print("\n[7/8] Export Notifications...")
    notifications = session.query(Notification).order_by(Notification.created_at.desc()).all()
    notifications_list = []
    
    for notif in notifications:
        notifications_list.append({
            "id": notif.notification_id,
            "notification_id": notif.notification_id,
            "recipient": notif.recipient,
            "recipient_role": notif.recipient_role,
            "type": notif.type,
            "title": notif.title,
            "message": notif.message,
            "order_id": notif.order_id or "",
            "customer": notif.customer or "",
            "read": bool(notif.read),
            "created_at": notif.created_at.isoformat() if notif.created_at else datetime.now().isoformat()
        })
    
    # Save to JSON
    with open(f"{DATA_DIR}/notifications.json", "w", encoding="utf-8") as f:
        json.dump(notifications_list, f, default=str, indent=2, ensure_ascii=False)
    
    print(f"  ✅ Đã export {len(notifications_list)} notifications")

def export_delivery_schedule(session):
    """Export delivery schedule từ MySQL"""
    print("\n[8/8] Export Delivery Schedule...")
    schedules = session.query(DeliverySchedule).all()
    schedule_list = []
    
    for sched in schedules:
        # Lấy schedule items
        items = session.query(ScheduleItem).filter(ScheduleItem.schedule_id == sched.schedule_id).all()
        
        schedule_data = {
            "id": sched.schedule_id,
            "schedule_id": sched.schedule_id,
            "order_id": sched.order_id,
            "customer": sched.customer,
            "ship_date": sched.ship_date.isoformat() if isinstance(sched.ship_date, date) else str(sched.ship_date),
            "late": bool(sched.late),
            "note": sched.note or "",
            "stock_ok": bool(sched.stock_ok),
            "items": [
                {
                    "sku": item.sku,
                    "qty": item.qty,
                    "before": item.before_qty if item.before_qty else 0,
                    "take": item.take_qty if item.take_qty else 0,
                    "after": item.after_qty if item.after_qty else 0,
                    "remain": item.remain_qty if item.remain_qty else 0
                }
                for item in items
            ],
            "created_at": sched.created_at.isoformat() if sched.created_at else datetime.now().isoformat()
        }
        schedule_list.append(schedule_data)
    
    # Save to JSON
    with open(f"{DATA_DIR}/delivery_schedule.json", "w", encoding="utf-8") as f:
        json.dump({"delivery_schedule": schedule_list}, f, default=str, indent=2, ensure_ascii=False)
    
    print(f"  ✅ Đã export {len(schedule_list)} delivery schedules")

def sync_mysql_to_json():
    """Main function: Sync MySQL to JSON files"""
    print("=" * 60)
    print("🔄 ĐỒNG BỘ DỮ LIỆU TỪ MYSQL VÀO JSON FILES")
    print("=" * 60)
    
    try:
        # 1. Backup
        backup_path = backup_json_files()
        
        # 2. Clear old files
        clear_json_files()
        
        # 3. Connect to MySQL
        print("\n" + "=" * 60)
        print("🔌 KẾT NỐI MYSQL")
        print("=" * 60)
        cfg = AppConfig()
        db.connect()
        print(f"✅ Đã kết nối: {cfg.DB_NAME}@{cfg.DB_HOST}\n")
        
        session = db.get_session()
        
        try:
            # 4. Export all data
            export_orders(session)
            export_inventory(session)
            export_sales_history(session)
            export_dss_data(session)
            export_customers(session)
            export_users(session)
            export_notifications(session)
            export_delivery_schedule(session)
            
            print("\n" + "=" * 60)
            print("✅ ĐỒNG BỘ HOÀN TẤT!")
            print("=" * 60)
            print(f"📦 Backup cũ: {backup_path}")
            print(f"📁 Dữ liệu mới: {DATA_DIR}/")
            print("\n💡 Bây giờ bạn có thể restart app để load dữ liệu từ JSON files")
            
        finally:
            session.close()
            
    except Exception as e:
        print(f"\n❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True

if __name__ == "__main__":
    try:
        success = sync_mysql_to_json()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n⚠️ Bị hủy bởi người dùng")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

