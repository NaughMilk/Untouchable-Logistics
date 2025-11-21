# services/scheduler.py
from datetime import date, timedelta
from typing import Dict, Any, List, Tuple

# --- Ngưỡng mặc định ---
MANY_QTY   = 10
SHORT_DAYS = 2
DAILY_CAP  = 50

# ---------------- Helpers (đơn hàng) ----------------
def _safe_lines(o: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Đảm bảo luôn trả về list dòng hàng."""
    lines = o.get("lines")
    if not isinstance(lines, list):
        return []
    return lines

def _order_stats(o: Dict[str, Any]) -> Tuple[int, int, str]:
    """
    Tổng SL, độ dài cửa sổ (ngày), thời điểm tạo.
    - Nếu không có window.max -> mặc định wmax = wmin + 2.
    """
    total_qty = sum(int((l.get("qty") or 0)) for l in _safe_lines(o))
    w = (o.get("window") or {})
    wmin = int(w.get("min", 0))
    wmax = int(w.get("max", wmin + 2))
    span = max(0, wmax - wmin)
    created = str(o.get("created_at", ""))
    return total_qty, span, created

def order_priority(
    o: Dict[str, Any],
    many_qty: int = MANY_QTY,
    short_days: int = SHORT_DAYS
) -> Tuple[int, int, int, str]:
    """
    4 nhóm ưu tiên:
      0: ít & ngắn, 1: nhiều & ngắn, 2: nhiều & dài, 3: ít & dài
    Tie-break: span ↑ → qty (nhiều trước) → created ↑
    """
    qty, span, created = _order_stats(o)
    is_many  = qty >= many_qty
    is_short = span <= short_days

    if (not is_many) and is_short:       rank = 0
    elif is_many and is_short:           rank = 1
    elif is_many and (not is_short):     rank = 2
    else:                                rank = 3

    # dùng -qty để khi sort tăng vẫn ưu tiên đơn nhiều trước
    return (rank, span, -qty, created)

# ---------------- Helpers (nhà cung cấp) ----------------
def _get_suppliers(DB: Dict[str, Any]) -> Dict[str, Any]:
    # CHUẨN: DB["D4"]["suppliers"]
    return (DB.get("D4", {}) or {}).get("suppliers", {}) or {}

def _rank_suppliers_for_sku(DB: Dict[str, Any], sku: str) -> List[Dict[str, Any]]:
    m = _get_suppliers(DB).get(sku) or {}
    all_sup = []
    if m.get("primary"):
        p = dict(m["primary"]); p["_role"] = "primary"; all_sup.append(p)
    for a in (m.get("alts") or []):
        aa = dict(a); aa["_role"] = "alt"; all_sup.append(aa)
    # Xếp hạng: reliability ↓, cost ↑, leadtime ↑
    return sorted(all_sup, key=lambda s: (-(s.get("reliability") or 0),
                                          (s.get("cost") or 10**9),
                                          (s.get("leadtime") or 10**9)))

# ---------------- Helpers tồn kho (mới) ----------------
def _stock_check_with(inv_map: Dict[str, int], items: List[Dict[str, Any]], safety_stock: int = 0):
    """
    Kiểm tra một list dòng hàng với snapshot tồn kho inv_map.
    Trả về: (ok: bool, deficit: list[{sku, need, have, lack}])
    - Xét tồn khả dụng: have - safety_stock (không âm)
    - Gộp nhu cầu theo SKU trước khi so sánh.
    """
    need_by_sku: Dict[str, int] = {}
    for ln in (items or []):
        sku  = str(ln.get("sku") or "").upper()
        qty  = int(ln.get("qty") or 0)
        if not sku or qty <= 0: 
            continue
        need_by_sku[sku] = need_by_sku.get(sku, 0) + qty

    ok = True
    deficit_list: List[Dict[str, Any]] = []
    for sku, need in need_by_sku.items():
        have = int(inv_map.get(sku, 0))
        eff_have = max(0, have - max(0, int(safety_stock or 0)))
        if eff_have < need:
            ok = False
            deficit_list.append({
                "sku": sku, "need": need, "have": have, "lack": need - eff_have
            })
    return ok, deficit_list

# ---------------- Lập lịch CHO 1 ĐƠN (giữ tương thích import cũ) ----------------
def plan_delivery_for_order(
    order: Dict[str, Any],
    daily_cap: int | None = None
) -> Tuple[str, bool]:
    """
    Gán ngày giao cho 1 đơn, tôn trọng DAILY_CAP và khoảng yêu cầu.
    Trả về (ship_date_str, late: bool) và **ghi** vào DB['D7']['delivery_schedule'].
    """
    from stores.store import DB  # import cục bộ tránh vòng lặp

    cap = int(daily_cap) if daily_cap is not None else DAILY_CAP
    today = date.today()

    qty = sum(int((l.get("qty") or 0)) for l in _safe_lines(order))
    w = (order.get("window") or {})
    wmin = int(w.get("min", 0))
    wmax = int(w.get("max", wmin + 2))

    sched = DB.setdefault("D7", {}).setdefault("delivery_schedule", [])

    # Sức chứa đã dùng theo ngày (từ lịch đã có)
    used_by_day: Dict[str, int] = {}
    for s in sched:
        d = s.get("ship_date")
        used_by_day[d] = used_by_day.get(d, 0) + \
            sum(int((x.get("qty") or 0)) for x in (s.get("items") or []))

    # Tìm ngày phù hợp
    offset = wmin
    late = False
    hard_cap_more_days = 30
    while True:
        ship_dt = today + timedelta(days=offset)
        ship_str = ship_dt.isoformat()
        used = used_by_day.get(ship_str, 0)

        if used + qty <= cap:
            used_by_day[ship_str] = used + qty
            ship_date = ship_str
            break

        offset += 1
        if offset > wmax:
            late = True
        if offset > wmax + hard_cap_more_days:
            ship_date = (today + timedelta(days=wmax + hard_cap_more_days)).isoformat()
            break

    sched.append({
        "id":        f"SCH-{order['id']}",
        "order_id":  order["id"],
        "customer":  order.get("customer"),
        "ship_date": ship_date,
        "items":     _safe_lines(order),
        "note":      "auto-planned",
        "late":      late,
    })

    return ship_date, late

# ---------------- Lập lịch TOÀN BỘ (P6) + Thiếu hàng & NCC thay thế + dòng chảy tồn kho + commit idempotent ----------------
def plan_delivery_for_all(
    DB: Dict[str, Any],
    daily_cap: int | None = None,
    many_qty: int | None = None,
    short_days: int | None = None,
    safety_stock: int | None = None,             # OPTIONAL: tồn an toàn mỗi SKU (áp cho check)
    include_ok_suppliers: bool = True,           # LUÔN trả NCC kể cả khi không thiếu
    commit: bool = False                         # MỚI: cho phép commit idempotent (bấm lại không trừ tiếp)
) -> Dict[str, Any]:

    cfg_cap   = int(daily_cap)  if daily_cap  is not None else DAILY_CAP
    cfg_many  = int(many_qty)   if many_qty   is not None else MANY_QTY
    cfg_short = int(short_days) if short_days is not None else SHORT_DAYS
    ss        = max(0, int(safety_stock or 0))

    today = date.today()
    # Chỉ lấy đơn mới (NEW) chưa có trong lịch giao - bổ sung vào lịch hiện có
    existing_schedule = (DB.get("D7", {}).get("delivery_schedule", []) or [])
    scheduled_order_ids = {str(s.get("order_id") or s.get("id", "")) for s in existing_schedule}

    waiting = [
        o for o in DB.get("D10", {}).get("orders", [])
        if o.get("status") == "NEW" and str(o.get("id", "")) not in scheduled_order_ids
    ]
    waiting_sorted = sorted(waiting, key=lambda o: order_priority(o, cfg_many, cfg_short))

    # Snapshot tồn kho ban đầu (để đánh giá ok/thiếu không phụ thuộc hiệu ứng trừ kho)
    inv_snapshot: Dict[str, int] = (DB.get("D3", {}) or {}).get("inventory_realtime", {}) or {}
    inv_snapshot = {k: int(v or 0) for k, v in inv_snapshot.items()}

    # Bản inventory "chạy" để mô phỏng trừ kho theo thứ tự sắp lịch
    # Tính toán từ lịch hiện có trước, sau đó trừ thêm cho đơn mới
    inv_run: Dict[str, int] = dict(inv_snapshot)
    # Trừ kho từ lịch giao hiện có (đã được lập lịch trước đó)
    for existing in existing_schedule:
        for line in _safe_lines(existing):
            sku = (line.get("sku") or "").upper()
            qty = int(line.get("qty") or 0)
            if sku and qty > 0:
                inv_run[sku] = max(0, inv_run.get(sku, 0) - qty)

    # MỚI: bản tồn kho thật và allocations cho commit idempotent
    inv_actual: Dict[str, int] = {k: int(v or 0) for k, v in inv_snapshot.items()}
    d7 = DB.setdefault("D7", {})
    allocations: Dict[str, Dict[str, int]] = d7.setdefault("allocations", {})   # {order_id: {sku: qty_allocated}}

    # Tính capacity_used từ lịch giao hiện có (để không vượt quá daily_cap)
    capacity_used: Dict[str, int] = {}
    for existing in existing_schedule:
        ship_date = existing.get("ship_date")
        if ship_date:
            qty = sum(int((l.get("qty") or 0)) for l in _safe_lines(existing))
            capacity_used[ship_date] = capacity_used.get(ship_date, 0) + qty
    out_schedule: List[Dict[str, Any]] = []
    shortages: List[Dict[str, Any]] = []  # gồm cả ok=True

    hard_cap_more_days = 30

    # Lập lịch + dựng shortages
    for o in waiting_sorted:
        stock_flow_per_order: List[Dict[str, Any]] = []  # MỚI: dòng chảy tồn kho cho UI

        # 1) Kiểm tra từng dòng & lấy NCC (đồng thời TRỪ kho mô phỏng theo run-inv)
        for line in _safe_lines(o):
            sku  = (line.get("sku") or "").upper()
            need = int(line.get("qty") or 0)
            if not sku or need <= 0:
                continue

            have0 = inv_run.get(sku, 0)
            eff_have = max(0, have0 - ss)
            deficit = max(0, need - eff_have)
            ok = (deficit == 0)

            # Ghi dòng chảy tồn kho
            take_sim = min(eff_have, need)
            after_sim = max(0, have0 - take_sim)
            remain_sim = max(0, need - take_sim)
            stock_flow_per_order.append({
                "sku": sku, "before": have0, "take": take_sim, "after": after_sim, "remain": remain_sim
            })

            # trừ tồn run-time (không trừ phần safety_stock)
            if have0 >= need:
                inv_run[sku] = have0 - need
            else:
                inv_run[sku] = 0

            suppliers = _rank_suppliers_for_sku(DB, sku)

            if include_ok_suppliers or not ok:
                shortages.append({
                    "order_id":  o.get("id"),
                    "customer":  o.get("customer"),
                    "sku":       sku,
                    "need":      need,
                    "available": eff_have,
                    "deficit":   deficit,
                    "ok":        ok,
                    "suppliers": suppliers[:5],
                    "qty":       need,
                })

        # 2) Ấn định ngày giao theo DAILY_CAP (giữ nguyên)
        qty, _, _ = _order_stats(o)
        if qty <= 0:
            continue

        w = (o.get("window") or {})
        wmin = int(w.get("min", 0))
        wmax = int(w.get("max", wmin + 2))
        offset = wmin
        late = False

        while True:
            ship_dt = today + timedelta(days=offset)
            ship_str = ship_dt.isoformat()
            used = capacity_used.get(ship_str, 0)

            if used + qty <= cfg_cap:
                capacity_used[ship_str] = used + qty
                ship_date = ship_str
                break

            offset += 1
            if offset > wmax:
                late = True
            if offset > wmax + hard_cap_more_days:
                ship_date = (today + timedelta(days=wmax + hard_cap_more_days)).isoformat()
                break

        # Gắn thêm thông tin dòng chảy và tồn kho cho UI
        out_schedule.append({
            "id":        f"SCH-{o['id']}",
            "order_id":  o["id"],
            "customer":  o.get("customer"),
            "ship_date": ship_date,
            "items":     _safe_lines(o),
            "note":      "auto-planned",
            "late":      late,
            "stock_flow": stock_flow_per_order,
            "stock_check": [
                {
                    "sku": f["sku"],
                    "need": next(l.get("qty", 0) for l in _safe_lines(o) if (l.get("sku") or "").upper() == f["sku"]),
                    "have": f["before"],
                    "take": f["take"],
                    "remain": f["remain"]
                }
                for f in stock_flow_per_order
            ],
            "stock_deficit": [
                {
                    "sku": f["sku"],
                    "need": next(l.get("qty", 0) for l in _safe_lines(o) if (l.get("sku") or "").upper() == f["sku"]),
                    "have": f["before"],
                    "lack": f["remain"]
                }
                for f in stock_flow_per_order if f["remain"] > 0
            ],
            "consumed": [],  # sẽ ghi khi commit
        })

    # ---- Tổng hợp kết quả (priority_board) ----
    def _window_norm(w: Dict[str, Any] | None) -> Dict[str, int]:
        w = w or {}
        wmin = int(w.get("min", 0))
        wmax = int(w.get("max", wmin + 2))
        return {"min": wmin, "max": wmax}

    # Map ID -> order gốc để đọc lại lines khi gắn cờ (chỉ đơn mới)
    order_by_id = {o["id"]: o for o in waiting_sorted}
    
    # Map cho tất cả đơn (bao gồm cả đơn cũ đã có trong schedule)
    all_orders = {o["id"]: o for o in DB.get("D10", {}).get("orders", [])}

    # 1) priority_board (chỉ đơn mới chưa được lập lịch)
    pb = []
    for o in waiting_sorted:
        items = _safe_lines(o)
        ok, deficit = _stock_check_with(inv_snapshot, items, ss)
        pb.append({
            "id": o["id"],
            "customer": o.get("customer"),
            "qty": sum(int((l.get("qty") or 0)) for l in items),
            "window": _window_norm(o.get("window")),
            "status": o.get("status", "NEW"),
            "stock_ok": ok,
            "stock_deficit": deficit,
        })

    # Sort: đủ kho trước, sau đó theo thứ tự ưu tiên cũ
    def _pb_key(row):
        o = order_by_id.get(row["id"], {})
        pri = order_priority(o, cfg_many, cfg_short)
        return (not row.get("stock_ok", True), pri)

    pb.sort(key=_pb_key)

    # 2) delivery_schedule: gắn stock flag cho các đơn mới
    for s in out_schedule:
        o = order_by_id.get(s["order_id"], {})
        items = _safe_lines(o)
        ok, deficit = _stock_check_with(inv_snapshot, items, ss)
        s["stock_ok"] = ok
        s["stock_deficit"] = deficit
    
    # Gắn stock flag cho các đơn cũ (nếu chưa có)
    for s in existing_schedule:
        if "stock_ok" not in s:
            o = all_orders.get(s.get("order_id") or s.get("id"))
            if o:
                items = _safe_lines(o)
                ok, deficit = _stock_check_with(inv_snapshot, items, ss)
                s["stock_ok"] = ok
                s["stock_deficit"] = deficit

    out_schedule.sort(key=lambda s: (not s.get("stock_ok", True), s.get("ship_date", "")))

    # BỔ SUNG lịch mới vào lịch hiện có (không ghi đè)
    # Kết hợp lịch cũ và lịch mới, sắp xếp lại
    combined_schedule = existing_schedule + out_schedule
    # Loại bỏ trùng lặp theo order_id (nếu có)
    seen_order_ids = set()
    final_schedule = []
    for s in combined_schedule:
        oid = str(s.get("order_id") or s.get("id", ""))
        if oid and oid not in seen_order_ids:
            seen_order_ids.add(oid)
            final_schedule.append(s)
        elif not oid:
            final_schedule.append(s)
    
    # Sắp xếp lại theo ngày giao và stock_ok
    final_schedule.sort(key=lambda s: (not s.get("stock_ok", True), s.get("ship_date", "")))
    
    # Lưu lịch kết hợp vào DB
    DB.setdefault("D7", {})["delivery_schedule"] = final_schedule

    # --- Commit idempotent: chỉ trừ phần tăng thêm, không trừ lặp ---
    if commit:
        for s in out_schedule:
            oid = s.get("order_id")
            alloc_for_order = allocations.setdefault(oid, {})
            consumed_rows: List[Dict[str, Any]] = []

            for ln in (s.get("items") or []):
                sku = (ln.get("sku") or "").upper()
                need = int(ln.get("qty") or 0)
                if not sku or need <= 0:
                    continue

                already = int(alloc_for_order.get(sku, 0) or 0)
                remain_need = max(0, need - already)
                if remain_need <= 0:
                    continue

                can_take = min(int(inv_actual.get(sku, 0)), remain_need)
                if can_take <= 0:
                    continue

                inv_actual[sku] = int(inv_actual.get(sku, 0)) - can_take
                alloc_for_order[sku] = already + can_take
                consumed_rows.append({"sku": sku, "take": can_take})

            if consumed_rows:
                s["consumed"] = consumed_rows

        # cập nhật tồn kho thật & allocations (đảm bảo bấm lại không trừ lặp)
        DB.setdefault("D3", {}).setdefault("inventory_realtime", {}).update(inv_actual)
        DB["D7"]["allocations"] = allocations

    return {
        "priority_board": pb,
        "delivery_schedule": final_schedule,  # Trả về lịch đã kết hợp (cũ + mới)
        "shortages": shortages,  # gồm cả 'ok'=True (đủ) và thiếu
        "config": {
            "MANY_QTY": cfg_many,
            "SHORT_DAYS": cfg_short,
            "DAILY_CAP": cfg_cap,
            "SAFETY_STOCK": ss
        },
    }

