"""
Script để thêm các cột avg_per_day_calendar và avg_per_day_sales_days vào bảng dss_forecast
"""
import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from flask import Flask
from app_init import init_app
from database import db

app = Flask(__name__)
init_app(app)

with app.app_context():
    try:
        session = db.get_session()
        try:
            from sqlalchemy import text
            
            # Kiểm tra xem cột đã tồn tại chưa
            result = session.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.COLUMNS 
                WHERE TABLE_SCHEMA = DATABASE() 
                AND TABLE_NAME = 'dss_forecast' 
                AND COLUMN_NAME = 'avg_per_day_calendar'
            """))
            exists_calendar = result.fetchone()[0] > 0
            
            result = session.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.COLUMNS 
                WHERE TABLE_SCHEMA = DATABASE() 
                AND TABLE_NAME = 'dss_forecast' 
                AND COLUMN_NAME = 'avg_per_day_sales_days'
            """))
            exists_sales_days = result.fetchone()[0] > 0
            
            if not exists_calendar:
                # Thêm cột avg_per_day_calendar
                session.execute(text("ALTER TABLE dss_forecast ADD COLUMN avg_per_day_calendar FLOAT"))
                print("[OK] ✅ Đã thêm cột 'avg_per_day_calendar' vào bảng 'dss_forecast'")
            else:
                print("[INFO] Cột 'avg_per_day_calendar' đã tồn tại trong bảng 'dss_forecast'")
            
            if not exists_sales_days:
                # Thêm cột avg_per_day_sales_days
                session.execute(text("ALTER TABLE dss_forecast ADD COLUMN avg_per_day_sales_days FLOAT"))
                print("[OK] ✅ Đã thêm cột 'avg_per_day_sales_days' vào bảng 'dss_forecast'")
            else:
                print("[INFO] Cột 'avg_per_day_sales_days' đã tồn tại trong bảng 'dss_forecast'")
            
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"[ERROR] Lỗi khi thêm cột: {e}")
            import traceback
            traceback.print_exc()
        finally:
            session.close()
    except Exception as e:
        print(f"[ERROR] Lỗi kết nối database: {e}")
        import traceback
        traceback.print_exc()

