# Hướng dẫn thiết lập lưu trữ dữ liệu vĩnh viễn

## Vấn đề

Hiện tại hệ thống đang sử dụng **in-memory database** (lưu trong RAM), nên:
- ❌ Dữ liệu bị mất khi restart server
- ❌ Cart trong session bị mất khi chuyển trang
- ❌ Đơn hàng không được lưu lâu dài

## Giải pháp

Có **2 cách** để lưu dữ liệu vĩnh viễn:

### Cách 1: Dùng MySQL (Khuyến nghị) - Đã được tích hợp

#### Bước 1: Cài đặt MySQL

```bash
# Windows - Tải và cài MySQL từ: https://dev.mysql.com/downloads/installer/
# Hoặc dùng XAMPP (bao gồm MySQL)
```

#### Bước 2: Tạo database

```sql
CREATE DATABASE untouchable_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

#### Bước 3: Cấu hình kết nối

Sửa file `config.py`:

```python
DB_HOST = 'localhost'
DB_PORT = 3306
DB_USER = 'root'
DB_PASSWORD = 'your_password'
DB_NAME = 'untouchable_db'
```

#### Bước 4: Khởi động lại app

```bash
python app.py
```

Hệ thống sẽ tự động:
- ✅ Kết nối MySQL
- ✅ Tạo bảng nếu chưa có
- ✅ Migrate dữ liệu từ in-memory sang MySQL
- ✅ Lưu tất cả dữ liệu vĩnh viễn

### Cách 2: Dùng SQLite (Đơn giản hơn)

SQLite không cần server riêng, lưu trữ trong file.

#### Bước 1: Sửa config

Thêm vào `config.py`:

```python
USE_SQLITE = True
SQLITE_FILE = 'data.db'
```

#### Bước 2: Sửa database driver

Thêm class `DBDriver` để support SQLite trong `database_driver.py`.

## Các loại dữ liệu được lưu

Khi dùng MySQL, hệ thống lưu tự động:

1. **Đơn hàng (Orders)**
   - Lưu vào `orders` table
   - Chi tiết đơn vào `order_lines` table
   - Đồng bộ khi duyệt/từ chối

2. **Tồn kho (Inventory)**
   - Lưu vào `inventory` table
   - Tự động trừ khi duyệt đơn

3. **DSS Processes**
   - P2 forecast → `dss_forecasts` table
   - P4 plan → `dss_plans` table
   - P6 schedule → `delivery_schedule` table

4. **Customer data**
   - Thông tin khách hàng
   - Lịch sử mua hàng

## Kiểm tra MySQL đang hoạt động

Trong log khi khởi động, bạn sẽ thấy:

```
[OK] MySQL database connected successfully
[OK] Database tables created/verified
```

Nếu thấy:
```
[INFO] Using in-memory database instead
```

→ MySQL chưa được cài đặt hoặc cấu hình sai.

## Troubleshooting

### Lỗi: "Cannot connect to MySQL"
- Kiểm tra MySQL server đang chạy
- Kiểm tra username/password trong config.py
- Kiểm tra database đã tạo chưa

### Lỗi: "Module 'pymysql' not found"
```bash
pip install pymysql
```

### Cart vẫn bị mất
- Session trong Flask sử dụng cookies
- Cần cài đặt `SECRET_KEY` trong config
- Bật `session.permanent = True` đã được thêm vào code

## Migrate dữ liệu hiện có

Nếu đã có dữ liệu trong in-memory DB:

1. Export dữ liệu:
```python
import json
from stores.store import DB
with open('backup.json', 'w') as f:
    json.dump(DB, f, default=str)
```

2. Sau khi setup MySQL, import lại:
```python
import json
with open('backup.json', 'r') as f:
    data = json.load(f)
    # Import vào MySQL (viết script riêng)
```

