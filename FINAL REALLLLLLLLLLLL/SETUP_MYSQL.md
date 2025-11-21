# Hướng dẫn setup MySQL cho Untouchable Logistics DSS

## Bước 1: Cài đặt MySQL

### Windows:
```bash
# Download MySQL từ https://dev.mysql.com/downloads/mysql/
# Hoặc dùng chocolatey
choco install mysql
```

### Linux (Ubuntu/Debian):
```bash
sudo apt update
sudo apt install mysql-server
sudo mysql_secure_installation
```

### MacOS:
```bash
brew install mysql
brew services start mysql
```

## Bước 2: Tạo database và user

Mở terminal và chạy MySQL client:

```bash
mysql -u root -p
```

Sau đó chạy các lệnh sau:

```sql
-- Tạo user (thay 'your_password' bằng mật khẩu bạn muốn)
CREATE USER IF NOT EXISTS 'untouchable'@'localhost' IDENTIFIED BY 'your_password';

-- Cấp quyền
GRANT ALL PRIVILEGES ON untouchable_db.* TO 'untouchable'@'localhost';

-- Flush privileges
FLUSH PRIVILEGES;
```

## Bước 3: Import schema

Từ terminal, chạy:

```bash
# Windows
mysql -u root -p < database.sql

# Linux/MacOS
mysql -u root -p < database.sql
```

Hoặc vào MySQL client và copy-paste nội dung file `database.sql`

## Bước 4: Cấu hình kết nối

Tạo file `.env` trong thư mục project (hoặc đặt biến môi trường):

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=untouchable
DB_PASSWORD=your_password
DB_NAME=untouchable_db
SECRET_KEY=your-secret-key-here-change-this
FLASK_DEBUG=True
```

## Bước 5: Cài đặt Python dependencies

```bash
pip install -r requirements.txt
```

## Bước 6: Chạy ứng dụng

```bash
python app.py
```

Ứng dụng sẽ tự động:
- Kết nối MySQL
- Tạo tables nếu chưa có
- Import dữ liệu mẫu

## Kiểm tra

Truy cập: http://localhost:5000

**Tài khoản mặc định:**
- Admin: `admin` / `admin123`
- Customer: `alice` / `alice123`

## Troubleshooting

### Lỗi kết nối database:

1. Kiểm tra MySQL đang chạy:
```bash
# Windows
net start MySQL80

# Linux/MacOS
sudo systemctl status mysql
# hoặc
sudo service mysql status
```

2. Kiểm tra user và password trong file `.env`

3. Kiểm tra firewall/port 3306

### Lỗi import dữ liệu:

```bash
# Xóa database và tạo lại
mysql -u root -p
DROP DATABASE IF EXISTS untouchable_db;
SOURCE database.sql;
```

## Cấu trúc tables

Sau khi chạy thành công, bạn sẽ có các tables:

- `users` - Tài khoản
- `customers` - Thông tin khách hàng
- `products` - Sản phẩm
- `inventory` - Tồn kho
- `sales_history` - Lịch sử bán hàng
- `suppliers` - Nhà cung cấp
- `orders` - Đơn hàng
- `order_lines` - Chi tiết đơn hàng
- `delivery_schedule` - Lịch giao hàng
- `dss_forecast` - DSS dự báo
- `dss_plan` - DSS kế hoạch
- `notifications` - Thông báo

## Backup và Restore

### Backup:
```bash
mysqldump -u root -p untouchable_db > backup.sql
```

### Restore:
```bash
mysql -u root -p untouchable_db < backup.sql
```

