"""
Helper functions to convert order status values between
the canonical values stored in the database (English enums)
and the localized strings used across the UI/templates.
"""

from __future__ import annotations

# Canonical DB values -> Display values
STATUS_DISPLAY_MAP: dict[str, str] = {
    "NEW": "NEW",  # Template hiển thị 'MỚI' bằng badge riêng
    "PENDING": "Đang xử lý",
    "APPROVED": "Đủ khả năng đáp ứng",
    "CONFIRMED": "Đã xác nhận",
    "REJECTED": "Không đủ khả năng đáp ứng",
}

# Build alias map to support các chuỗi tiếng Việt đã lưu trước đây
STATUS_ALIAS_TO_DB: dict[str, str] = {}
for canonical, display in STATUS_DISPLAY_MAP.items():
    STATUS_ALIAS_TO_DB[display] = canonical
    STATUS_ALIAS_TO_DB[display.upper()] = canonical

# Thêm một số biến thể có thể đã xuất hiện trong dữ liệu cũ
STATUS_ALIAS_TO_DB.update(
    {
        "ĐỦ KHẢ NĂNG ĐÁP ỨNG": "APPROVED",
        "ĐỦ KHẢ NĂNG ĐÁP ỨNG": "APPROVED",
        "ĐÃ XÁC NHẬN": "CONFIRMED",
        "KHÔNG ĐỦ KHẢ NĂNG ĐÁP ỨNG": "REJECTED",
        "KHONG DU KHA NANG DAP UNG": "REJECTED",
        "ĐANG XỬ LÝ": "PENDING",
        "DANG XU LY": "PENDING",
    }
)

ALLOWED_DB_STATUSES = set(STATUS_DISPLAY_MAP.keys())


def to_db_status(value: str | None) -> str:
    """Convert bất kỳ trạng thái nào về giá trị ENUM hợp lệ."""
    if not value:
        return "NEW"
    value_str = str(value).strip()
    upper_value = value_str.upper()
    if upper_value in ALLOWED_DB_STATUSES:
        return upper_value
    return STATUS_ALIAS_TO_DB.get(value_str, STATUS_ALIAS_TO_DB.get(upper_value, "NEW"))


def to_display_status(value: str | None) -> str:
    """Convert giá trị lưu trong DB (ENUM) sang chuỗi hiển thị."""
    if not value:
        return "NEW"
    key = str(value).strip().upper()
    return STATUS_DISPLAY_MAP.get(key, value)


def normalize_order_status_column(session) -> int:
    """
    Chuẩn hóa dữ liệu orders.status trong MySQL về ENUM hợp lệ.
    Trả về số bản ghi đã được cập nhật.
    """
    from sqlalchemy import text

    total_updated = 0
    try:
        for alias, canonical in STATUS_ALIAS_TO_DB.items():
            if alias.upper() in ALLOWED_DB_STATUSES:
                continue
            result = session.execute(
                text("UPDATE orders SET status = :canonical WHERE status = :alias"),
                {"canonical": canonical, "alias": alias},
            )
            total_updated += result.rowcount or 0

        if total_updated:
            session.commit()
        else:
            session.rollback()
    except Exception:
        session.rollback()
        raise

    return total_updated

