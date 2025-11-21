-- Script để tạo user và cấp quyền cho MySQL
-- Chạy script này bằng: mysql -u root -p < create_user.sql

-- Tạo database nếu chưa có
CREATE DATABASE IF NOT EXISTS untouchable_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Xóa user cũ nếu có (để tạo lại)
DROP USER IF EXISTS 'untouchable'@'localhost';

-- Tạo user mới với password
CREATE USER 'untouchable'@'localhost' IDENTIFIED BY 'huynhoanghuy150806@@';

-- Cấp quyền cho user
GRANT ALL PRIVILEGES ON untouchable_db.* TO 'untouchable'@'localhost';

-- Áp dụng thay đổi
FLUSH PRIVILEGES;

-- Kiểm tra
SELECT user, host FROM mysql.user WHERE user='untouchable';
SHOW GRANTS FOR 'untouchable'@'localhost';

