# 🚚 Untouchable Logistics DSS

Hệ thống hỗ trợ ra quyết định cho chuỗi thực phẩm đông lạnh

## ⚡ Quick Start (Không cần MySQL)

```bash
# 1. Cài đặt dependencies
pip install -r requirements.txt

# 2. Chạy app
python app.py
```

**Truy cập:** http://localhost:5000

**Đăng nhập:**
- Admin: `admin` / `admin123`
- Customer: `alice` / `alice123`

## 📦 Database Options

### Option 1: In-Memory Database (Mặc định)
- ✅ Không cần cài gì thêm
- ✅ Chạy ngay được
- ⚠️ Dữ liệu mất khi tắt app

### Option 2: MySQL Database
Nếu muốn dùng MySQL, xem file `SETUP_MYSQL.md`

## 🛠️ Cài đặt MySQL (Optional)

```bash
# Windows
choco install mysql

# Import schema
mysql -u root -p < database.sql

# Import dữ liệu
python migrate_data.py
```

## 📁 Cấu trúc Project

```
final/
├── app.py                 # Main Flask app
├── config.py              # Database config
├── database.py            # SQLAlchemy models
├── database_driver.py     # MySQL compatibility layer
├── app_init.py            # App initialization
├── stores/
│   ├── store.py          # In-memory DB (fallback)
│   └── users.py          # User management
├── customer/              # Customer views
├── owner/                 # Owner views
├── processes/             # DSS processes (P2, P4, P6)
├── services/              # Business logic
└── templates/             # HTML templates
```

## 🔧 Troubleshooting

### Lỗi kết nối MySQL
App tự động fallback về database in-memory. Không cần lo!

### Module not found
```bash
pip install -r requirements.txt
```

## 📚 Tính năng

- ✅ Đăng ký/đăng nhập khách hàng
- ✅ Quản lý đơn hàng
- ✅ DSS P2 (Dự báo nhu cầu)
- ✅ DSS P4 (Kế hoạch nhập)
- ✅ DSS P6 (Lập lịch giao hàng)
- ✅ Quản lý tồn kho
- ✅ Thông báo real-time
- ✅ Dashboard KPI

## 🎯 Tech Stack

- Flask 3.0
- SQLAlchemy 2.0 (optional)
- Bootstrap 5
- Python 3.12+

## 📝 License

MIT

