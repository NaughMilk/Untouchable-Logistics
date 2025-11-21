# processes/p6.py
from typing import Dict, Any, Tuple, List
from services.scheduler import plan_delivery_for_all
from services.inventory import check_lines_stock, consume_lines   # <<< giữ nguyên (bạn đã thêm)


def _to_int_or_none(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except Exception:
        return None


def run(DB: Dict[str, Any], form: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """
    Handler cho tiến trình P6.
    Đọc ngưỡng từ form (nếu có) rồi gọi scheduler để lập lịch.
    Nếu form['commit_inventory'] == "1" => duyệt & TRỪ KHO.
    """
    daily_cap  = _to_int_or_none(form.get("daily_cap"))
    many_qty   = _to_int_or_none(form.get("many_qty"))
    short_days = _to_int_or_none(form.get("short_days"))

    # P6 CHỈ MÔ PHỎNG - KHÔNG TRỪ KHO
    # Tồn kho chỉ được trừ khi owner DUYỆT đơn ở trang orders

    # 1) Lập lịch (chỉ mô phỏng, không trừ kho)
    #    - include_ok_suppliers: luôn trả NCC gợi ý (kể cả đủ kho)
    #    - commit: False (luôn chỉ mô phỏng)
    result = plan_delivery_for_all(
        DB,
        daily_cap=daily_cap,
        many_qty=many_qty,
        short_days=short_days,
        include_ok_suppliers=True,
        commit=False  # Luôn False - chỉ mô phỏng, không trừ kho
    )

    # Các thông báo mô phỏng chỉ giữ lại để debug (không trả về UI)
    _debug_msgs = [
        f"Đã lập lịch {len(result.get('delivery_schedule', []))} đơn.",
        f"Daily cap={result['config']['DAILY_CAP']}, nhiều≥{result['config']['MANY_QTY']}, ngắn≤{result['config']['SHORT_DAYS']} ngày."
    ]

    # 2) Gắn thông tin tồn kho / thiếu hàng cho từng đơn để XEM TRƯỚC
    ds = result.get("delivery_schedule") or []
    for od in ds:
        lines = od.get("items") or od.get("lines") or []

        # nếu scheduler chưa đưa 'stock_check' thì tự tính (không ghi đè nếu đã có)
        if not od.get("stock_check"):                                    # <<< thêm
            od["stock_check"] = check_lines_stock(DB, lines)             # <<< giữ nguyên ý bạn
        # tính flag đủ/thiếu
        od["can_fulfill_all"] = all(x.get("remain", 0) <= 0 for x in od["stock_check"])  # <<< giữ nguyên ý bạn

    # 3) P6 CHỈ MÔ PHỎNG - KHÔNG TRỪ KHO
    #    Tồn kho chỉ được trừ khi owner DUYỆT đơn ở trang orders (owner/views.py)
    #    Bỏ qua tham số commit_inventory - luôn chỉ mô phỏng
    _debug_msgs.append("Mô phỏng lịch giao: chỉ kiểm tra tồn kho và gợi ý NCC. Tồn kho chỉ được trừ khi bạn DUYỆT đơn ở trang Quản lý đơn hàng.")

    # (Optional) nếu scheduler trả shortages + suppliers, UI P6 có thể lấy ở result['shortages']
    # để hiện danh sách nhà cung cấp thay thế.

    # Không trả thông báo cho UI để tránh làm rối giao diện
    return result, []
