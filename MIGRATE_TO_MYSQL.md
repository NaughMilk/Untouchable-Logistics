# Hướng dẫn Migration dữ liệu vào MySQL

## Tổng quan

Script `migrate_all_data_to_mysql.py` sẽ chuyển **TẤT CẢ** dữ liệu từ:
- ✅ File JSON trong thư mục `data/`
- ✅ In-memory database (stores/store.py)
- ✅ Vào MySQL database

## Bước 1: Chuẩn bị MySQL

### 1.1. Cài đặt MySQL (nếu chưa có)

**Windows:**
- Tải MySQL từ: https://dev.mysql.com/downloads/installer/
- Hoặc dùng XAMPP (bao gồm MySQL)

**Linux:**
```bash
sudo apt-get install mysql-server
```

### 1.2. Tạo database

```sql
CREATE DATABASE untouchable_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 1.3. Kiểm tra cấu hình

Mở file `config.py` và kiểm tra thông tin kết nối:

```python
DB_HOST = 'localhost'
DB_PORT = 3306
DB_USER = 'untouchable'  # hoặc 'root'
DB_PASSWORD = 'your_password'
DB_NAME = 'untouchable_db'
```

## Bước 2: Chạy Migration

### 2.1. Chạy script migration

```bash
python migrate_all_data_to_mysql.py
```

### 2.2. Script sẽ tự động:

1. ✅ Kết nối MySQL
2. ✅ Tạo tất cả tables (nếu chưa có)
3. ✅ Migrate USERS từ file JSON và in-memory
4. ✅ Migrate CUSTOMERS từ file JSON và in-memory
5. ✅ Migrate PRODUCTS từ CATALOG
6. ✅ Migrate INVENTORY từ file JSON và in-memory
7. ✅ Migrate SUPPLIERS từ in-memory
8. ✅ Migrate SALES HISTORY từ file JSON và in-memory
9. ✅ Migrate ORDERS từ file JSON và in-memory
10. ✅ Migrate DELIVERY SCHEDULE từ file JSON và in-memory
11. ✅ Migrate DSS DATA (P2, P4) từ file JSON và in-memory
12. ✅ Migrate NOTIFICATIONS từ file JSON và in-memory
13. ✅ Migrate CONFIG từ in-memory

### 2.3. Kết quả

Sau khi migration xong, bạn sẽ thấy:

```
✅ MIGRATION HOÀN TẤT!

📊 Tổng kết dữ liệu đã migrate:
  - Users: X
  - Customers: X
  - Products: X
  - Inventory: X
  - Suppliers: X
  - Sales History: X
  - Orders: X
  - Delivery Schedules: X
  - DSS Forecasts: X
  - DSS Plans: X
  - Notifications: X
  - Config: X
```

## Bước 3: Chạy ứng dụng với MySQL

### 3.1. Khởi động app

```bash
python app.py
```

### 3.2. Hệ thống sẽ tự động:

- ✅ Kết nối MySQL (nếu có)
- ✅ Đọc dữ liệu từ MySQL thay vì in-memory
- ✅ Lưu tất cả thay đổi vào MySQL
- ✅ Fallback về in-memory nếu MySQL không kết nối được

### 3.3. Kiểm tra

1. Đăng nhập với tài khoản đã có (admin/admin123, alice/alice123)
2. Kiểm tra:
   - ✅ Đơn hàng hiển thị đúng
   - ✅ Tồn kho hiển thị đúng
   - ✅ Lịch giao hàng hiển thị đúng
   - ✅ DSS data (P2, P4) hiển thị đúng

## Lưu ý quan trọng

### ⚠️ Backup dữ liệu

Trước khi migration, nên backup:
- Thư mục `data/` (chứa file JSON)
- Database MySQL (nếu đã có dữ liệu)

### ⚠️ Trùng lặp dữ liệu

Script sẽ **KHÔNG** tạo trùng lặp:
- Kiểm tra theo ID/username/order_id trước khi insert
- Chỉ insert dữ liệu mới, update dữ liệu cũ nếu cần

### ⚠️ Thứ tự migration

Script migration theo thứ tự:
1. Users (phải có trước)
2. Customers (cần Users)
3. Products (cần có trước Inventory, Orders)
4. Inventory, Suppliers, Sales, Orders, Schedule, DSS, Notifications, Config

### ⚠️ Sau khi migration

- ✅ Dữ liệu vẫn còn trong file JSON (backup)
- ✅ Dữ liệu vẫn còn trong in-memory (không bị xóa)
- ✅ Dữ liệu đã được copy vào MySQL
- ✅ Hệ thống sẽ ưu tiên đọc từ MySQL nếu kết nối được

## Troubleshooting

### Lỗi kết nối MySQL

```
❌ Lỗi kết nối MySQL: ...
```

**Giải pháp:**
1. Kiểm tra MySQL đã chạy chưa
2. Kiểm tra thông tin trong `config.py`
3. Kiểm tra user có quyền truy cập database

### Lỗi duplicate entry

```
❌ Error: Duplicate entry '...' for key '...'
```

**Giải pháp:**
- Script đã xử lý duplicate, nhưng nếu vẫn lỗi, có thể do constraint
- Xóa dữ liệu cũ trong MySQL và chạy lại migration

### Dữ liệu không hiển thị sau migration

**Giải pháp:**
1. Kiểm tra app đã kết nối MySQL chưa (xem log khi start app)
2. Kiểm tra `app_init.py` có override DB chưa
3. Restart app để đảm bảo đọc từ MySQL

## Hỗ trợ

Nếu gặp vấn đề, kiểm tra:
- Log trong console khi chạy migration
- Log trong console khi chạy app
- File `config.py` có đúng thông tin không

