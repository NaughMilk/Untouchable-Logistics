"""Script để thêm column cart vào bảng customers"""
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
        # Thêm column cart nếu chưa có
        session = db.get_session()
        try:
            from sqlalchemy import text
            # Kiểm tra xem column đã tồn tại chưa
            result = session.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.COLUMNS 
                WHERE TABLE_SCHEMA = DATABASE() 
                AND TABLE_NAME = 'customers' 
                AND COLUMN_NAME = 'cart'
            """))
            exists = result.fetchone()[0] > 0
            
            if not exists:
                # Thêm column cart
                session.execute(text("ALTER TABLE customers ADD COLUMN cart TEXT"))
                session.commit()
                print("[OK] ✅ Đã thêm column 'cart' vào bảng 'customers'")
            else:
                print("[INFO] Column 'cart' đã tồn tại trong bảng 'customers'")
        except Exception as e:
            session.rollback()
            print(f"[ERROR] Lỗi khi thêm column: {e}")
            import traceback
            traceback.print_exc()
        finally:
            session.close()
    except Exception as e:
        print(f"[ERROR] Lỗi kết nối database: {e}")
        import traceback
        traceback.print_exc()

