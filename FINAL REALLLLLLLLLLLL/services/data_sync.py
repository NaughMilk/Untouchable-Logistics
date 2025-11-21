from __future__ import annotations

from datetime import datetime, date
from typing import Any, Dict, Iterable, List, Tuple


def _build_sku_lookup(db: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """
    Tạo map SKU -> thông tin cơ bản (price, name...) từ catalog hiện có.
    """
    lookup: Dict[str, Dict[str, Any]] = {}
    catalog = db.get("CATALOG", {}) or {}
    for items in catalog.values():
        for it in items:
            sku = (it.get("sku") or "").upper()
            if not sku:
                continue
            lookup[sku] = {
                "price": it.get("price"),
                "name": it.get("name"),
                "unit": it.get("unit"),
            }
    return lookup


def _normalize_date(value: Any) -> str:
    """
    Chuẩn hóa các kiểu ngày (datetime/date/str/None) về chuỗi YYYY-MM-DD.
    """
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if not value:
        return datetime.now().date().isoformat()
    text = str(value).strip()
    if "T" in text:
        text = text.split("T", 1)[0]
    if len(text) >= 10:
        return text[:10]
    try:
        return datetime.fromisoformat(text).date().isoformat()
    except Exception:
        return datetime.now().date().isoformat()


def _convert_orders_to_sales_entries(
    orders: Iterable[Dict[str, Any]],
    sku_lookup: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Chuyển danh sách đơn hàng về các bản ghi sales_history chuẩn hóa.
    """
    entries: List[Dict[str, Any]] = []
    for order in orders or []:
        order_id = order.get("id") or order.get("order_id")
        if not order_id:
            continue
        sale_date = _normalize_date(order.get("created_at") or order.get("date") or order.get("ts"))
        customer = order.get("customer") or ""

        # Gom qty + price theo SKU
        sku_totals: Dict[str, Dict[str, Any]] = {}
        for line in order.get("lines", []):
            sku = (line.get("sku") or "").upper()
            qty = int(line.get("qty", 0) or 0)
            if not sku or qty <= 0:
                continue
            sku_totals.setdefault(sku, {"qty": 0, "price": line.get("price")})
            sku_totals[sku]["qty"] += qty
            if line.get("price") is not None:
                sku_totals[sku]["price"] = line.get("price")

        for sku, info in sku_totals.items():
            price = info.get("price")
            if price is None:
                price = sku_lookup.get(sku, {}).get("price")
            entries.append(
                {
                    "date": sale_date,
                    "customer": customer,
                    "order_id": order_id,
                    "sku": sku,
                    "qty": int(info.get("qty", 0) or 0),
                    "price": price if isinstance(price, (int, float)) else None,
                }
            )
    return entries


def sync_orders_into_sales_history(
    db: Dict[str, Any],
    orders_subset: Iterable[Dict[str, Any]] | None = None,
    limit: int = 2000,
) -> int:
    """
    Đảm bảo D1.sales_history có đầy đủ bản ghi tương ứng với các đơn hàng D10.
    - Nếu orders_subset được cung cấp: chỉ sync các đơn đó (ví dụ đơn mới tạo).
    - limit dùng cho in-memory DB để tránh tăng kích thước vô hạn.
    Trả về số bản ghi mới được thêm (ước lượng).
    """
    orders = list(orders_subset) if orders_subset is not None else list(
        (db.get("D10", {}) or {}).get("orders", []) or []
    )
    if not orders:
        return 0

    sku_lookup = _build_sku_lookup(db)
    entries = _convert_orders_to_sales_entries(orders, sku_lookup)
    if not entries:
        return 0

    saved = 0
    try:
        from database_driver import DBDriver  # type: ignore
    except Exception:
        DBDriver = None  # type: ignore

    if DBDriver and isinstance(db, DBDriver):
        # DBDriver tự kiểm tra trùng lặp trước khi insert
        db.save_sales_history(entries)
        saved = len(entries)
    else:
        bucket = db.setdefault("D1", {}).setdefault("sales_history", [])
        existing_keys = {
            (
                str(rec.get("order_id") or ""),
                (rec.get("sku") or "").upper(),
            )
            for rec in bucket
            if rec.get("order_id") and rec.get("sku")
        }

        new_entries: List[Dict[str, Any]] = []
        for entry in entries:
            key = (str(entry.get("order_id") or ""), (entry.get("sku") or "").upper())
            if not key[0] or not key[1] or key in existing_keys:
                continue
            new_entries.append(entry)
            existing_keys.add(key)

        if new_entries:
            bucket.extend(new_entries)
            saved = len(new_entries)
            if limit and len(bucket) > limit:
                db["D1"]["sales_history"] = bucket[-limit:]

    return saved

