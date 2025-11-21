from config import Config
from database import db, Base

try:
    cfg = Config()
    print(f"Connecting to: {cfg.DATABASE_URI.replace(cfg.DB_PASSWORD, '***')}")
    
    db.connect()
    print("[OK] Connected to MySQL!")
    
    db.create_tables()
    print("[OK] Tables created/verified")
    
    session = db.get_session()
    print("[OK] Session created successfully")
    session.close()
    
    print("\n✅ MySQL connection test PASSED!")
    
except Exception as e:
    print(f"\n❌ [ERROR] {type(e).__name__}: {e}")
    print("\nHãy kiểm tra:")
    print("1. MySQL service đang chạy (net start MySQL80)")
    print("2. User và password trong config.py đúng chưa")
    print("3. Database 'untouchable_db' đã được tạo chưa")