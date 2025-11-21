"""
Script để fix order status từ tiếng Việt sang enum values
Chạy script này để update các orders có status không hợp lệ
"""
import sys
import io
# Fix encoding cho Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from database import db, Order
from config import Config as AppConfig
from sqlalchemy import text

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

def fix_order_statuses():
    """Fix tất cả order status trong database"""
    print("=" * 60)
    print("🔧 FIX ORDER STATUS TRONG MYSQL")
    print("=" * 60)
    
    try:
        cfg = AppConfig()
        db.connect()
        print(f"✅ Đã kết nối: {cfg.DB_NAME}@{cfg.DB_HOST}\n")
        
        session = db.get_session()
        
        try:
            # Lấy tất cả orders bằng raw SQL để tránh lỗi enum
            result = session.execute(text("SELECT order_id, status FROM orders"))
            orders = result.fetchall()
            
            print(f"📊 Tìm thấy {len(orders)} orders\n")
            
            fixed_count = 0
            skipped_count = 0
            
            for order_id, status in orders:
                # Kiểm tra xem status có hợp lệ không
                if status.upper() in ['NEW', 'PENDING', 'APPROVED', 'CONFIRMED', 'REJECTED']:
                    skipped_count += 1
                    continue
                
                # Map status
                new_status = map_order_status(status)
                
                if new_status != status:
                    # Update bằng raw SQL
                    session.execute(
                        text("UPDATE orders SET status = :new_status WHERE order_id = :order_id"),
                        {"new_status": new_status, "order_id": order_id}
                    )
                    print(f"  ✅ {order_id}: '{status}' → '{new_status}'")
                    fixed_count += 1
                else:
                    skipped_count += 1
            
            session.commit()
            
            print("\n" + "=" * 60)
            print(f"✅ Đã fix {fixed_count} orders")
            print(f"⏭️  Bỏ qua {skipped_count} orders (đã hợp lệ)")
            print("=" * 60)
            
            return True
            
        finally:
            session.close()
            
    except Exception as e:
        print(f"\n❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    try:
        success = fix_order_statuses()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n⚠️ Bị hủy bởi người dùng")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

