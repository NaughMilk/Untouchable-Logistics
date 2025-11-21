# services/inventory.py
from __future__ import annotations
from typing import Dict, Any, List

def get_stock_map(DB: Dict[str, Any]) -> Dict[str, int]:
    return (DB.get("D3", {}) or {}).get("inventory_realtime", {}) or {}

def get_on_order_map(DB: Dict[str, Any]) -> Dict[str, int]:
    return (DB.get("D3", {}) or {}).get("on_order", {}) or {}

def check_lines_stock(DB: Dict[str, Any], lines: List[Dict[str, Any]]):
    """
    Trả về list [{sku, need, have, take, remain}] (chỉ SIMULATE, không trừ kho)
    - need: số lượng cần
    - have: tồn hiện có (không tính đang về)
    - take: số có thể cấp ngay (<= have)
    - remain: còn thiếu sau khi cấp
    """
    inv = get_stock_map(DB)
    out = []
    for ln in (lines or []):
        sku = ln.get("sku")
        need = int(ln.get("qty", 0) or 0)
        have = int(inv.get(sku, 0) or 0)
        take = min(need, have)
        out.append({
            "sku": sku,
            "need": need,
            "have": have,
            "take": take,
            "remain": need - take
        })
    return out

def consume_lines(DB: Dict[str, Any], lines: List[Dict[str, Any]]):
    """
    THỰC SỰ trừ kho theo nhu cầu từng dòng.
    Trả về list kết quả giống check_lines_stock nhưng đã commit.
    """
    inv = get_stock_map(DB)
    # đảm bảo map là object có thể ghi
    DB.setdefault("D3", {}).setdefault("inventory_realtime", inv)

    out = []
    for ln in (lines or []):
        sku = ln.get("sku")
        need = int(ln.get("qty", 0) or 0)
        have = int(inv.get(sku, 0) or 0)
        take = min(need, have)
        inv[sku] = have - take
        out.append({
            "sku": sku,
            "need": need,
            "have": have,
            "take": take,
            "remain": need - take
        })
    return out
