"""
Script kiểm tra dữ liệu đã được migrate vào MySQL
Chạy script này sau khi migration để xác nhận dữ liệu đã được chuyển đúng
"""
import sys
import io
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

def verify_data():
    """Kiểm tra dữ liệu trong MySQL"""
    print("=" * 60)
    print("🔍 KIỂM TRA DỮ LIỆU TRONG MYSQL")
    print("=" * 60)
    
    try:
        # Kết nối
        cfg = AppConfig()
        db.connect()
        print(f"✅ Đã kết nối: {cfg.DB_NAME}@{cfg.DB_HOST}\n")
        
        session = db.get_session()
        
        try:
            # Đếm dữ liệu
            counts = {
                "Users": session.query(User).count(),
                "Customers": session.query(Customer).count(),
                "Products": session.query(Product).count(),
                "Inventory": session.query(Inventory).count(),
                "Suppliers": session.query(Supplier).count(),
                "Sales History": session.query(SalesHistory).count(),
                "Orders": session.query(Order).count(),
                "Order Lines": session.query(OrderLine).count(),
                "Delivery Schedules": session.query(DeliverySchedule).count(),
                "Schedule Items": session.query(ScheduleItem).count(),
                "DSS Forecasts": session.query(DSSForecast).count(),
                "DSS Plans": session.query(DSSPlan).count(),
                "Notifications": session.query(Notification).count(),
                "Config": session.query(Config).count(),
            }
            
            print("📊 Số lượng dữ liệu trong MySQL:")
            print("-" * 60)
            for name, count in counts.items():
                status = "✅" if count > 0 else "⚠️"
                print(f"  {status} {name:20s}: {count:5d}")
            print("-" * 60)
            
            # Kiểm tra một số dữ liệu mẫu
            print("\n🔍 Kiểm tra dữ liệu mẫu:")
            print("-" * 60)
            
            # Users
            users = session.query(User).limit(3).all()
            if users:
                print(f"\n👤 Users (hiển thị {len(users)} đầu tiên):")
                for u in users:
                    print(f"  - {u.username} ({u.role})")
            
            # Products
            products = session.query(Product).limit(5).all()
            if products:
                print(f"\n📦 Products (hiển thị {len(products)} đầu tiên):")
                for p in products:
                    inv = session.query(Inventory).filter(Inventory.sku == p.sku).first()
                    qty = inv.quantity if inv else 0
                    print(f"  - {p.sku}: {p.name} (Tồn: {qty})")
            
            # Orders
            orders = session.query(Order).order_by(Order.created_at.desc()).limit(3).all()
            if orders:
                print(f"\n🛒 Orders (hiển thị {len(orders)} mới nhất):")
                for o in orders:
                    lines_count = session.query(OrderLine).filter(OrderLine.order_id == o.order_id).count()
                    print(f"  - {o.order_id}: {o.customer} ({o.status}) - {lines_count} items")
            
            # DSS Forecast
            forecasts = session.query(DSSForecast).limit(3).all()
            if forecasts:
                print(f"\n📈 DSS Forecasts (hiển thị {len(forecasts)} đầu tiên):")
                for f in forecasts:
                    print(f"  - {f.sku}: {f.avg_per_day:.2f}/ngày, demand_next={f.demand_next}")
            
            print("\n" + "=" * 60)
            print("✅ KIỂM TRA HOÀN TẤT")
            print("=" * 60)
            
            # Tổng kết
            total_items = sum(counts.values())
            print(f"\n📊 Tổng số records: {total_items}")
            
            if total_items > 0:
                print("✅ Dữ liệu đã được migrate thành công vào MySQL!")
                return True
            else:
                print("⚠️ Chưa có dữ liệu trong MySQL. Hãy chạy migrate_all_data_to_mysql.py")
                return False
                
        finally:
            session.close()
            
    except Exception as e:
        print(f"\n❌ Lỗi khi kiểm tra: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    try:
        success = verify_data()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n⚠️ Kiểm tra bị hủy bởi người dùng")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

