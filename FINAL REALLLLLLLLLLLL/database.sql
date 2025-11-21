-- ==================================================
-- SCHEMA CHO HỆ THỐNG DSS UNTOUCHABLE LOGISTICS
-- ==================================================

-- Tạo database
CREATE DATABASE IF NOT EXISTS untouchable_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE untouchable_db;

-- ==================================================
-- 1. BẢNG NGƯỜI DÙNG
-- ==================================================
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('owner', 'customer') NOT NULL DEFAULT 'customer',
    email VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_username (username),
    INDEX idx_role (role)
) ENGINE=InnoDB;

-- ==================================================
-- 2. BẢNG KHÁCH HÀNG (Mở rộng thông tin user)
-- ==================================================
CREATE TABLE IF NOT EXISTS customers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    username VARCHAR(50) UNIQUE NOT NULL,
    full_name VARCHAR(200),
    phone VARCHAR(20),
    address_line TEXT,
    ward VARCHAR(100),
    district VARCHAR(100),
    province VARCHAR(100),
    note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_username (username),
    INDEX idx_phone (phone)
) ENGINE=InnoDB;

-- ==================================================
-- 3. BẢNG CATALOG (Sản phẩm)
-- ==================================================
CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    category VARCHAR(100),
    unit VARCHAR(20),
    price DECIMAL(12,2) NOT NULL,
    brand VARCHAR(100),
    image_url VARCHAR(500),
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_sku (sku),
    INDEX idx_category (category)
) ENGINE=InnoDB;

-- ==================================================
-- 4. BẢNG TỒN KHO (D3 - Inventory)
-- ==================================================
CREATE TABLE IF NOT EXISTS inventory (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    quantity INT NOT NULL DEFAULT 0,
    on_order INT DEFAULT 0,
    safety_stock INT DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (sku) REFERENCES products(sku) ON DELETE CASCADE,
    INDEX idx_sku (sku),
    INDEX idx_quantity (quantity)
) ENGINE=InnoDB;

-- ==================================================
-- 5. BẢNG LỊCH SỬ BÁN HÀNG (D1 - Sales History)
-- ==================================================
CREATE TABLE IF NOT EXISTS sales_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    date DATE NOT NULL,
    sku VARCHAR(50) NOT NULL,
    qty INT NOT NULL,
    price DECIMAL(12,2),
    customer VARCHAR(100),
    order_id VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sku) REFERENCES products(sku) ON DELETE CASCADE,
    INDEX idx_date (date),
    INDEX idx_sku (sku),
    INDEX idx_order_id (order_id)
) ENGINE=InnoDB;

-- ==================================================
-- 6. BẢNG NHÀ CUNG CẤP (D4 - Suppliers)
-- ==================================================
CREATE TABLE IF NOT EXISTS suppliers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    supplier_name VARCHAR(255) NOT NULL,
    supplier_role ENUM('primary', 'alt') DEFAULT 'primary',
    cost DECIMAL(12,2),
    leadtime INT,
    reliability DECIMAL(5,3),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (sku) REFERENCES products(sku) ON DELETE CASCADE,
    INDEX idx_sku (sku),
    INDEX idx_role (supplier_role)
) ENGINE=InnoDB;

-- ==================================================
-- 7. BẢNG ĐƠN HÀNG (D10 - Orders)
-- ==================================================
CREATE TABLE IF NOT EXISTS orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(50) UNIQUE NOT NULL,
    customer VARCHAR(100) NOT NULL,
    total DECIMAL(12,2) DEFAULT 0,
    status ENUM('NEW', 'PENDING', 'APPROVED', 'CONFIRMED', 'REJECTED') DEFAULT 'NEW',
    window_min INT DEFAULT 0,
    window_max INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_order_id (order_id),
    INDEX idx_customer (customer),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB;

-- BẢNG CHI TIẾT ĐƠN HÀNG
CREATE TABLE IF NOT EXISTS order_lines (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(50) NOT NULL,
    sku VARCHAR(50) NOT NULL,
    qty INT NOT NULL,
    price DECIMAL(12,2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (sku) REFERENCES products(sku) ON DELETE CASCADE,
    INDEX idx_order_id (order_id),
    INDEX idx_sku (sku)
) ENGINE=InnoDB;

-- ==================================================
-- 8. BẢNG LỊCH GIAO HÀNG (D7 - Delivery Schedule)
-- ==================================================
CREATE TABLE IF NOT EXISTS delivery_schedule (
    id INT AUTO_INCREMENT PRIMARY KEY,
    schedule_id VARCHAR(50) UNIQUE NOT NULL,
    order_id VARCHAR(50) NOT NULL,
    customer VARCHAR(100) NOT NULL,
    ship_date DATE NOT NULL,
    late BOOLEAN DEFAULT FALSE,
    note TEXT,
    stock_ok BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    INDEX idx_order_id (order_id),
    INDEX idx_ship_date (ship_date),
    INDEX idx_customer (customer)
) ENGINE=InnoDB;

-- BẢNG CHI TIẾT LỊCH GIAO (dòng hàng)
CREATE TABLE IF NOT EXISTS schedule_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    schedule_id VARCHAR(50) NOT NULL,
    sku VARCHAR(50) NOT NULL,
    qty INT NOT NULL,
    before_qty INT,
    take_qty INT,
    after_qty INT,
    remain_qty INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (schedule_id) REFERENCES delivery_schedule(schedule_id) ON DELETE CASCADE,
    FOREIGN KEY (sku) REFERENCES products(sku) ON DELETE CASCADE,
    INDEX idx_schedule_id (schedule_id),
    INDEX idx_sku (sku)
) ENGINE=InnoDB;

-- ==================================================
-- 9. BẢNG THÔNG BÁO
-- ==================================================
CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    notification_id VARCHAR(50) UNIQUE NOT NULL,
    recipient VARCHAR(50),
    recipient_role ENUM('owner', 'customer') DEFAULT 'owner',
    type VARCHAR(50),
    title VARCHAR(255),
    message TEXT,
    order_id VARCHAR(50),
    customer VARCHAR(100),
    `read` BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_recipient (recipient),
    INDEX idx_role (recipient_role),
    INDEX idx_read (`read`),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB;

-- ==================================================
-- 10. BẢNG DSS FORECAST (P2)
-- ==================================================
CREATE TABLE IF NOT EXISTS dss_forecast (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    avg_per_day DECIMAL(10,2),
    window_days INT,
    horizon_days INT,
    demand_next INT,
    method VARCHAR(50),
    last_run_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sku) REFERENCES products(sku) ON DELETE CASCADE,
    INDEX idx_sku (sku)
) ENGINE=InnoDB;

-- ==================================================
-- 11. BẢNG DSS PLAN (P4)
-- ==================================================
CREATE TABLE IF NOT EXISTS dss_plan (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    date DATE NOT NULL,
    qty_suggest INT DEFAULT 0,
    avg_per_day DECIMAL(10,2),
    need_cycle INT,
    cycle_days INT,
    rop INT,
    order_up_to INT,
    on_order INT,
    lead_time_days INT,
    safety_stock INT,
    note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sku) REFERENCES products(sku) ON DELETE CASCADE,
    INDEX idx_sku (sku),
    INDEX idx_date (date)
) ENGINE=InnoDB;

-- ==================================================
-- 12. BẢNG CẤU HÌNH (CFG)
-- ==================================================
CREATE TABLE IF NOT EXISTS config (
    id INT AUTO_INCREMENT PRIMARY KEY,
    config_key VARCHAR(100) UNIQUE NOT NULL,
    config_value TEXT,
    category VARCHAR(50),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_key (config_key),
    INDEX idx_category (category)
) ENGINE=InnoDB;

-- ==================================================
-- 13. BẢNG THIẾU HÀNG & NCC THAY THẾ
-- ==================================================
CREATE TABLE IF NOT EXISTS stock_shortages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(50) NOT NULL,
    sku VARCHAR(50) NOT NULL,
    need_qty INT,
    available_qty INT,
    deficit_qty INT,
    supplier_recommended VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (sku) REFERENCES products(sku) ON DELETE CASCADE,
    INDEX idx_order_id (order_id),
    INDEX idx_sku (sku)
) ENGINE=InnoDB;

-- ==================================================
-- 14. BẢNG RESET TOKENS
-- ==================================================
CREATE TABLE IF NOT EXISTS reset_tokens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    token VARCHAR(255) UNIQUE NOT NULL,
    username VARCHAR(50) NOT NULL,
    role ENUM('owner', 'customer') NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_token (token),
    INDEX idx_username (username)
) ENGINE=InnoDB;

-- ==================================================
-- INSERT DỮ LIỆU MẪU
-- ==================================================

-- 1. Tài khoản mẫu
INSERT INTO users (username, password_hash, role) VALUES
('admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYz4XrK9kmq', 'owner'), -- admin123
('alice', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYz4XrK9kmq', 'customer') -- alice123
ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash);

-- 2. Khách hàng mẫu
INSERT INTO customers (user_id, username, full_name, phone, address_line, ward, district, province) VALUES
(2, 'alice', 'Alice Nguyen', '0901234567', '123 Đường Nguyễn Văn A', 'Phường 1', 'Quận 1', 'TP.HCM')
ON DUPLICATE KEY UPDATE full_name=VALUES(full_name);

-- 3. Sản phẩm mẫu
INSERT INTO products (sku, name, category, unit, price, brand, image_url) VALUES
-- Thực phẩm đông lạnh
('FF01', 'Còi Sò Nhật Bản 1kg', 'Thực phẩm đông lạnh', 'kg', 189000, 'Nissi', 'https://bizweb.dktcdn.net/thumb/1024x1024/100/486/758/products/coi-so-diep-hotate-japanu-7.jpg'),
('FF02', 'Bò Tuyết Úc Aukobe 500g', 'Thực phẩm đông lạnh', 'g', 179000, 'Aukobe', 'https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQ_raY206kUEKGHT1u-z4x-3LK3VeNU9SqbaA'),
('FF03', 'Ba Rọi Một Nắng', 'Thực phẩm đông lạnh', 'kg', 79000, 'Mekong Pork', 'https://quangnamfood.com/wp-content/uploads/2022/12/ba-chi-mot-nang_003.jpg'),
('FF04', 'Phi Lê Nai 1kg', 'Thực phẩm đông lạnh', 'kg', 130000, 'Ty Nai', '/static/img/frozen/phile_nai.jpg'),
('FF05', 'Cá Hồi Nauy Hun Khói 0.5kg', 'Thực phẩm đông lạnh', 'g', 129000, 'Nordic', '/static/img/frozen/ca_hoi_hun_khoi.jpg'),
('FF06', 'Tôm Tít 0.5kg', 'Thực phẩm đông lạnh', 'g', 129000, 'Bến Tre', '/static/img/frozen/tom_tit.jpg'),
('FF07', 'Mực Một Nắng 1kg', 'Thực phẩm đông lạnh', 'kg', 129000, 'Phú Quốc', '/static/img/frozen/muc_mot_nang.jpg'),
('FF08', 'Ba Chỉ Bò Úc 450g', 'Thực phẩm đông lạnh', 'g', 119000, 'AussieBeef', '/static/img/frozen/ba_chi_uc.jpg'),
-- Thủy sản
('SF01', 'Cá Basa Phi Lê 1kg', 'Thủy sản đông lạnh', 'kg', 85000, 'Vinh Hoàn', '/static/img/frozen/ca_basa.jpg'),
('SF02', 'Cá Ngừ Cắt Lát 1kg', 'Thủy sản đông lạnh', 'kg', 169000, 'Bình Định', '/static/img/frozen/ca_ngu.jpg'),
('SF03', 'Tôm Sú Đông Lạnh 1kg', 'Thủy sản đông lạnh', 'kg', 220000, 'Minh Phú', '/static/img/frozen/tom_su.jpg'),
-- Thịt đông lạnh
('MF01', 'Thịt Bò Mỹ Cắt Lát 500g', 'Thịt đông lạnh', 'g', 180000, 'USMeat', '/static/img/frozen/bo_my_cat_lat.jpg'),
('MF02', 'Thịt Heo Xay 500g', 'Thịt đông lạnh', 'g', 75000, 'CP', '/static/img/frozen/heo_xay.jpg'),
('MF03', 'Cánh Gà Đông Lạnh 1kg', 'Thịt đông lạnh', 'kg', 95000, 'Anova', '/static/img/frozen/canh_ga.jpg')
ON DUPLICATE KEY UPDATE name=VALUES(name);

-- 4. Tồn kho mẫu
INSERT INTO inventory (sku, quantity) VALUES
('FF01', 40), ('FF02', 35), ('FF03', 50), ('FF04', 20), ('FF05', 25), ('FF06', 30), ('FF07', 18), ('FF08', 22),
('SF01', 40), ('SF02', 15), ('SF03', 28),
('MF01', 30), ('MF02', 45), ('MF03', 36)
ON DUPLICATE KEY UPDATE quantity=VALUES(quantity);

-- 5. Nhà cung cấp mẫu
INSERT INTO suppliers (sku, supplier_name, supplier_role, cost, leadtime, reliability) VALUES
('FF01', 'SeaDelight VN', 'primary', 150000, 2, 0.93),
('FF01', 'OceanFresh Co', 'alt', 146000, 3, 0.90),
('FF02', 'AussieBeef Imports', 'primary', 140000, 4, 0.92),
('FF02', 'BeefHouse Co', 'alt', 136000, 5, 0.89),
('FF03', 'Mekong Pork', 'primary', 60000, 2, 0.91),
('FF03', 'CP Foods', 'alt', 62000, 2, 0.94),
('SF01', 'VinhHoan Corp', 'primary', 70000, 2, 0.95),
('SF02', 'BinhDinh Tuna', 'primary', 135000, 3, 0.90),
('SF03', 'MinhPhu Seafood', 'primary', 185000, 3, 0.94),
('MF01', 'USMeat VN', 'primary', 150000, 5, 0.91),
('MF02', 'CP Foods', 'primary', 60000, 2, 0.95),
('MF03', 'Anova Poultry', 'primary', 76000, 3, 0.90)
ON DUPLICATE KEY UPDATE supplier_name=VALUES(supplier_name);

-- 6. Cấu hình mẫu
INSERT INTO config (config_key, config_value, category) VALUES
('company_name', 'Untouchable Logistics', 'general'),
('lead_time_days', '2', 'dss'),
('daily_capacity', '50', 'delivery'),
('many_qty_threshold', '10', 'priority'),
('short_days_threshold', '2', 'priority')
ON DUPLICATE KEY UPDATE config_value=VALUES(config_value);

-- ==================================================
-- HOÀN TẤT
-- ==================================================
SELECT 'Database schema created successfully!' AS message;

