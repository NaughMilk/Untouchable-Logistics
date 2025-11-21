# 🚀 Quick Start - MySQL Setup

## Bước nhanh (5 phút)

### 1. Cài MySQL (nếu chưa có)
```bash
# Windows
choco install mysql

# Linux
sudo apt install mysql-server

# Mac
brew install mysql
brew services start mysql
```

### 2. Tạo database
```bash
# Login MySQL
mysql -u root -p

# Chạy SQL
mysql -u root -p < database.sql
```

### 3. Cài đặt Python packages
```bash
pip install -r requirements.txt
```

### 4. Chạy migration (import dữ liệu mẫu)
```bash
python migrate_data.py
```

### 5. Chạy app
```bash
python app.py
```

✅ **Xong!** Truy cập: http://localhost:5000

## Tài khoản demo
- Admin: `admin` / `admin123`
- Customer: `alice` / `alice123`

## Gặp lỗi?

### Lỗi kết nối database
```bash
# Kiểm tra MySQL đang chạy
# Windows
net start MySQL80

# Linux/Mac
sudo service mysql status
```

### Lỗi import
```bash
# Xóa và import lại
mysql -u root -p
DROP DATABASE untouchable_db;
CREATE DATABASE untouchable_db;
# Chạy lại migrate_data.py
```

## Cấu hình database

Tạo file `.env` (optional):
```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=untouchable_db
```

## Files đã tạo
- `database.sql` - Schema và data mẫu
- `config.py` - Cấu hình database
- `database.py` - SQLAlchemy models
- `database_driver.py` - Compatibility layer
- `migrate_data.py` - Import dữ liệu
- `requirements.txt` - Python packages

## Test database
```bash
# Login MySQL
mysql -u root -p

# Chọn database
USE untouchable_db;

# Xem tables
SHOW TABLES;

# Xem dữ liệu
SELECT * FROM products LIMIT 5;
SELECT * FROM users;
```

