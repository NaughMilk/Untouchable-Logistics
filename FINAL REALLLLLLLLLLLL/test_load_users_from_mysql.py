"""
Test script để verify users được load từ MySQL
"""
import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from flask import Flask
from app_init import init_app
from stores.users import USERS

def test_users_loading():
    """Test xem users có được load từ MySQL không"""
    print("=" * 60)
    print("🔍 TEST LOAD USERS TỪ MYSQL")
    print("=" * 60)
    
    app = Flask(__name__)
    init_app(app)
    
    print(f"\n📊 Số lượng users trong USERS dict: {len(USERS)}")
    print("\n👤 Danh sách users:")
    for username, user_data in USERS.items():
        role = user_data.get("role", "unknown")
        email = user_data.get("email", "")
        print(f"  - {username} ({role})" + (f" - {email}" if email else ""))
    
    print("\n" + "=" * 60)
    if len(USERS) >= 8:
        print("✅ Users đã được load từ MySQL thành công!")
    else:
        print(f"⚠️ Chỉ có {len(USERS)} users, có thể chưa load đầy đủ từ MySQL")
    print("=" * 60)

if __name__ == "__main__":
    test_users_loading()

