from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from flask import current_app
from werkzeug.security import generate_password_hash

# Try to import bcrypt for bcrypt hash support
try:
    import bcrypt
    BCRYPT_AVAILABLE = True
except ImportError:
    BCRYPT_AVAILABLE = False
    bcrypt = None

# USERS hiện có, ví dụ:
# USERS = {"admin": {"role": "owner", "password_hash": "...", "email": "you@company.com"}}

def _serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="reset-password")

def make_reset_token(username: str) -> str:
    s = _serializer()
    return s.dumps({"u": username})

def load_reset_token(token: str, max_age=3600) -> str | None:
    s = _serializer()
    try:
        data = s.loads(token, max_age=max_age)  # 3600s = 1 giờ
        return data.get("u")
    except (BadSignature, SignatureExpired):
        return None

def set_new_password(username: str, new_password: str) -> bool:
    user = USERS.get(username)
    if not user:
        return False
    user["password_hash"] = generate_password_hash(new_password)
    return True


USERS = {
    "admin": {"password_hash": generate_password_hash("admin123"), "role": "owner"},
    "alice": {"password_hash": generate_password_hash("alice123"), "role": "customer"},
    "bob": {"password_hash": generate_password_hash("bob123"), "role": "customer"},
}

def add_user(username: str, password: str, role: str = "customer"):
    from datetime import datetime
    username = username.strip().lower()
    if not username or not password:
        return False, "Thiếu username hoặc password."
    if username in USERS:
        return False, "Tên đăng nhập đã tồn tại."
    if role not in {"customer", "owner"}:
        return False, "Role không hợp lệ."
    USERS[username] = {
        "password_hash": generate_password_hash(password), 
        "role": role,
        "created_at": datetime.now().isoformat(timespec="seconds")
    }
    return True, "Tạo tài khoản thành công."

def check_password_hash_compat(password_hash: str, password: str) -> bool:
    """
    Check password hash with support for both werkzeug and bcrypt formats.
    
    Args:
        password_hash: The hashed password (werkzeug or bcrypt format)
        password: The plain password to check
        
    Returns:
        True if password matches, False otherwise
    """
    if not password_hash or not password:
        return False
    
    # Check if it's a bcrypt hash ($2a$, $2b$, $2y$)
    if password_hash.startswith(('$2a$', '$2b$', '$2y$')):
        if BCRYPT_AVAILABLE:
            try:
                # bcrypt expects bytes
                password_bytes = password.encode('utf-8')
                hash_bytes = password_hash.encode('utf-8')
                return bcrypt.checkpw(password_bytes, hash_bytes)
            except Exception as e:
                print(f"[WARN] Bcrypt verification failed: {e}")
                return False
        else:
            print("[WARN] Bcrypt hash detected but bcrypt library not available. Install with: pip install bcrypt")
            return False
    
    # Otherwise, use werkzeug's check_password_hash (supports pbkdf2, sha256, md5, scrypt)
    try:
        return check_password_hash(password_hash, password)
    except ValueError as e:
        print(f"[WARN] Password hash verification failed: {e}")
        return False

def verify_user(username: str, password: str, role: str | None = None):
    u = USERS.get(username.strip().lower())
    if not u:
        return False
    if role and u["role"] != role:
        return False
    return check_password_hash_compat(u["password_hash"], password)

