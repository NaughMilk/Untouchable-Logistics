# Fix: Lưu dữ liệu vĩnh viễn vào Database

## Vấn đề
Hiện tại dữ liệu bị mất khi restart vì hệ thống đang dùng **in-memory database** (RAM).

## Giải pháp nhanh: Dùng SQLite (Không cần cài MySQL)

### Bước 1: Cài SQLite support
```bash
pip install sqlite3  # Đã có sẵn trong Python
```

### Bước 2: Tạo file `database_sqlite.py`

File mới này sẽ thay thế `database_driver.py`:

```python
import sqlite3
from contextlib import contextmanager

class SQLiteDB:
    def __init__(self, db_path='untouchable.db'):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Tạo tables nếu chưa có"""
        with self._get_conn() as conn:
            conn.executescript('''
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY,
                    customer TEXT,
                    total REAL,
                    status TEXT,
                    window_min INTEGER,
                    window_max INTEGER,
                    created_at TEXT
                );
                
                CREATE TABLE IF NOT EXISTS order_lines (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT,
                    sku TEXT,
                    qty INTEGER,
                    price REAL,
                    FOREIGN KEY (order_id) REFERENCES orders(id)
                );
                
                CREATE TABLE IF NOT EXISTS inventory (
                    sku TEXT PRIMARY KEY,
                    qty INTEGER,
                    updated_at TEXT
                );
                
                CREATE TABLE IF NOT EXISTS dss_data (
                    key TEXT PRIMARY KEY,
                    value TEXT,
                    updated_at TEXT
                );
        ''')
    
    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        yield conn
        conn.commit()
        conn.close()
    
    # Implement các method tương tự DBDriver...
```

### Bước 3: Thay đổi DB provider

Trong `app_init.py`, thay:
```python
# Từ:
from stores.store import DB
USE_MYSQL = False

# Thành:
from database_sqlite import SQLiteDB
DB = SQLiteDB()
USE_MYSQL = True  # Giờ dùng SQLite, flag này vẫn là True
```

## Giải pháp đầy đủ: Dùng MySQL

### Bước 1: Cài MySQL
- Windows: https://dev.mysql.com/downloads/installer/
- Hoặc dùng XAMPP (có sẵn MySQL)

### Bước 2: Tạo database
```sql
CREATE DATABASE untouchable_db;
```

### Bước 3: Cấu hình
Sửa file `config.py`:
```python
DB_PASSWORD = 'your_password_here'
```

### Bước 4: Cài Python package
```bash
pip install pymysql
```

### Bước 5: Khởi động app
```bash
python app.py
```

Sẽ thấy message:
```
[OK] MySQL database connected successfully
```

## Cập nhật auto-save (Đã được implement)

Code đã được thêm vào:

1. **Cart**: Session được lưu trong cookie (30 ngày)
2. **Orders**: Tự động lưu vào DB khi tạo đơn
3. **Inventory**: Tự động lưu khi duyệt đơn
4. **DSS processes**: Tự động lưu khi chạy P2/P4/P6

## Kiểm tra

Sau khi setup và tạo đơn mới:

1. Restart app: `Ctrl+C` rồi chạy lại `python app.py`
2. Xem đơn cũ có còn không
3. Nếu còn → Database đã hoạt động ✅
4. Nếu mất → Xem logs để debug

## Debug

Nếu vẫn mất dữ liệu:

1. Kiểm tra logs khi khởi động:
   ```
   [INFO] Using in-memory database instead
   ```
   → MySQL chưa được setup

2. Kiểm tra file `untouchable.db` (nếu dùng SQLite):
   - File có tồn tại không?
   - Size > 0?

3. Check config trong `config.py`:
   - DB_PASSWORD đúng chưa?
   - DB_NAME đúng chưa?

