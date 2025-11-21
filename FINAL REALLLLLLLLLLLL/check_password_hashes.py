"""Check password hashes in MySQL"""
import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from database import db, User
from config import Config as AppConfig

def check_hashes():
    print("=" * 60)
    print("🔍 KIỂM TRA PASSWORD HASHES")
    print("=" * 60)
    
    cfg = AppConfig()
    db.connect()
    session = db.get_session()
    
    try:
        users = session.query(User).all()
        print(f"\n📊 Tìm thấy {len(users)} users\n")
        
        invalid_users = []
        for user in users:
            hash_val = user.password_hash or ""
            hash_len = len(hash_val)
            hash_start = hash_val[:30] if hash_val else "EMPTY"
            
            # Kiểm tra hash hợp lệ
            is_valid = hash_val and len(hash_val) > 10 and (hash_val.startswith("$2b$") or hash_val.startswith("scrypt:"))
            
            status = "✅" if is_valid else "❌"
            print(f"{status} {user.username}: len={hash_len}, start={hash_start}")
            
            if not is_valid:
                invalid_users.append(user)
        
        print("\n" + "=" * 60)
        if invalid_users:
            print(f"⚠️ Tìm thấy {len(invalid_users)} users có password_hash không hợp lệ")
            print("Cần reset password cho các users này")
        else:
            print("✅ Tất cả password hashes đều hợp lệ")
        print("=" * 60)
        
        return invalid_users
    finally:
        session.close()

if __name__ == "__main__":
    check_hashes()

