# processes/p4.py
from __future__ import annotations
from datetime import date, datetime, timedelta
from typing import Dict, Any, List
from math import sqrt

# ----------------- Helpers -----------------
def _current_stock(DB: Dict[str, Any], sku: str) -> int:
    inv = (DB.get("D3", {}) or {}).get("inventory_realtime", {}) or {}
    return int(inv.get(sku, 0))

def _avg_daily_from_sales(history: List[Dict[str, Any]], sku: str, window_days: int = 30) -> float:
    if not history: return 0.0
    hist = history[-window_days:]
    total_qty, day_set = 0, set()
    for r in hist:
        if str(r.get("sku","")).upper() != str(sku).upper(): continue
        total_qty += int(r.get("qty",0) or 0)
        d = r.get("date") or r.get("created_at") or r.get("ts")
        if d: day_set.add(str(d))
    n_days = max(1, len(day_set))
    return float(total_qty) / float(n_days)

def _parse_iso(d):
    if not d: return None
    for f in (lambda x:x, lambda x:x.split("T",1)[0]):
        try: return datetime.fromisoformat(f(str(d))).date()
        except: pass
    return None

def _avg_daily_calendar(history, sku, window_days=30):
    if not history: return 0.0
    end = date.today(); start = end - timedelta(days=window_days-1)
    bucket = {start + timedelta(days=i): 0 for i in range(window_days)}
    for r in history:
        if str(r.get("sku","")).upper() != str(sku).upper(): continue
        d = _parse_iso(r.get("date") or r.get("created_at") or r.get("ts"))
        if d and start <= d <= end:
            bucket[d] += int(r.get("qty",0) or 0)
    return sum(bucket.values()) / float(window_days)

def _std_daily_calendar(history, sku, window_days=30):
    if not history: return 0.0
    end = date.today(); start = end - timedelta(days=window_days-1)
    idx = {start + timedelta(days=i): i for i in range(window_days)}
    vals = [0]*window_days
    for r in history:
        if str(r.get("sku","")).upper() != str(sku).upper(): continue
        d = _parse_iso(r.get("date") or r.get("created_at") or r.get("ts"))
        if d and start <= d <= end:
            vals[idx[d]] += int(r.get("qty",0) or 0)
    mu = sum(vals)/len(vals)
    var = sum((x-mu)**2 for x in vals)/max(1, len(vals)-1)
    return sqrt(var)

def _get_cfg(DB: Dict[str, Any]):
    CFG = DB.get("CFG", {}) or {}
    LT = int(CFG.get("lead_time_days", 2))
    service_z = float(CFG.get("service_z", 1.65))
    SS_CFG = (CFG.get("safety_stock") or {})
    ss_mode = (SS_CFG.get("mode") or "percent").lower()  # 'percent' | 'fixed' | 'z'
    ss_percent = float(SS_CFG.get("percent", 0.3))
    ss_fixed = int(SS_CFG.get("fixed", 0))
    ss_fixed_by_sku = SS_CFG.get("fixed_by_sku") or {}
    # bổ sung cấu hình mới
    forecast_ttl_days = int(CFG.get("forecast_ttl_days", 7))
    mean_mode = (CFG.get("mean_mode") or "calendar").lower()  # 'calendar' | 'sales_day'
    p4_max_skus_from_sales = int(CFG.get("p4_max_skus_from_sales", 50))
    return (
        LT,
        service_z,
        ss_mode,
        ss_percent,
        ss_fixed,
        ss_fixed_by_sku,
        forecast_ttl_days,
        mean_mode,
        p4_max_skus_from_sales,
    )

# --------- persist helper (NEW) ----------
def _persist_plan(DB: Dict[str, Any], result: Dict[str, Any]) -> None:
    """
    Lưu kết quả P4 vào DB["DSS"]["P4"] theo 2 lớp:
      DB["DSS"]["P4"]["plan_rows"] = [ ... ]      # toàn bộ các dòng đề xuất
      DB["DSS"]["P4"]["by_sku"]["<SKU>"] = {...}  # tóm tắt theo SKU (lần chạy này)
      DB["DSS"]["P4"]["last_run"] = {...}         # meta lần chạy gần nhất
    """
    dss = DB.setdefault("DSS", {})
    p4  = dss.setdefault("P4", {})
    by_sku = p4.setdefault("by_sku", {})

    rows = result.get("plan_rows") or []
    p4["plan_rows"] = rows  # ghi đè ảnh chụp lần chạy này

    # tóm tắt theo SKU
    for r in rows:
        s = r["sku"]
        by_sku[s] = {
            "date": r["date"],
            "sku": s,
            "qty_suggest": int(r.get("qty", 0) or 0),
            "avg_per_day": float(r.get("avg_per_day", 0.0) or 0.0),
            "need_cycle": int(r.get("need_cycle", 0) or 0),
            "cycle_days": int(r.get("cycle_days", 0) or 0),
            "rop": int(r.get("rop", 0) or 0),
            "order_up_to": int(r.get("order_up_to", 0) or 0),
            "on_order": int(r.get("on_order", 0) or 0),
            "lead_time_days": int(r.get("lead_time_days", 0) or 0),
            "ss_mode": r.get("ss_mode"),
            "safety_stock": int(r.get("safety_stock", 0) or 0),
            "note": r.get("note", ""),
        }

    p4["last_run"] = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "mode": result.get("mode"),
        "items": result.get("items", []),
        "params": result.get("params", {}),
        "avg_per_day": result.get("avg_per_day", {}),
    }
    
    # Lưu vào MySQL nếu đang dùng MySQL
    try:
        from database_driver import DBDriver
        if isinstance(DB, DBDriver):
            DB.save_dss_plan(rows)
            print(f"[INFO] ✅ Saved P4 plan to MySQL ({len(rows)} rows)")
    except Exception as e:
        print(f"[WARN] Cannot save P4 plan to MySQL: {e}")

# ----------------- Main (tolerant signature) -----------------
def run(*args, **kwargs):
    """Chịu cả hai kiểu gọi:
       - run(DB, form)   (router kiểu P2)
       - run(form, DB)   (file P4 cũ)
    """
    # --- bóc tham số ---
    DB = form_data = None
    # ưu tiên positional
    if len(args) >= 2:
        a0, a1 = args[0], args[1]
        # Kiểm tra xem a0 có phải là DBDriver hoặc dict có key 'D1'/'D3'/'CFG' không
        from database_driver import DBDriver
        is_db = isinstance(a0, DBDriver) or (isinstance(a0, dict) and ("D1" in a0 or "D3" in a0 or "CFG" in a0))
        if is_db:
            DB, form_data = a0, a1
        else:
            # a0 là form_data, a1 là DB
            form_data, DB = a0, a1
    else:
        # hoặc kwargs
        DB = kwargs.get("DB") or kwargs.get("db")
        form_data = kwargs.get("form") or kwargs.get("form_data")
    if DB is None or form_data is None:
        # fail safe
        return {"mode":"empty","plan_rows":[], "items":[]}, ["Thiếu tham số DB/form."]

    # --- đọc form ---
    sku = (form_data.get("sku") or "").strip().upper()
    try:
        cycle_days    = int(form_data.get("cycle_days", 7))
        reorder_point = int(form_data.get("reorder_point", 0))  # 0 => auto theo SS+LT
        order_up_to   = int(form_data.get("order_up_to", 50))
    except Exception:
        cycle_days, reorder_point, order_up_to = 7, 0, 50

    # --- cấu hình & dữ liệu ---
    (
        LT,
        service_z,
        ss_mode,
        ss_percent,
        ss_fixed,
        ss_fixed_by_sku,
        forecast_ttl_days,
        cfg_mean_mode,
        p4_max_skus_from_sales,
    ) = _get_cfg(DB)
    sales_history = (DB.get("D1", {}) or {}).get("sales_history", []) or []
    # Lấy DSS data - đảm bảo đọc từ MySQL nếu có
    print(f"[DEBUG P4] DB type: {type(DB)}")
    dss_data = DB.get("DSS", {})
    print(f"[DEBUG P4] DSS type: {type(dss_data)}, DSS keys: {list(dss_data.keys()) if isinstance(dss_data, dict) else 'NOT A DICT'}")
    if not isinstance(dss_data, dict):
        dss_data = {}
    p2_data = dss_data.get("P2", {})
    print(f"[DEBUG P4] P2 type: {type(p2_data)}, P2 keys: {list(p2_data.keys()) if isinstance(p2_data, dict) else 'NOT A DICT'}")
    if not isinstance(p2_data, dict):
        p2_data = {}
    P2_FC = p2_data.get("forecast", {})
    print(f"[DEBUG P4] P2_FC count: {len(P2_FC)}")
    if not isinstance(P2_FC, dict):
        P2_FC = {}
    if P2_FC:
        sample_sku = list(P2_FC.keys())[0]
        print(f"[DEBUG P4] Sample P2 forecast for {sample_sku}: {P2_FC.get(sample_sku, {})}")
    else:
        print(f"[DEBUG P4] P2_FC is empty!")
    on_order_map = (DB.get("D3", {}).get("on_order", {}) or {})

    # --- danh sách SKU ---
    if not sku:
        # Ưu tiên lấy tất cả SKU từ các đơn đặt hàng (orders)
        seen, sku_candidates = set(), []
        sku_order_count = {}  # Đếm số đơn chứa SKU
        
        # 1) Lấy SKU từ orders trước - lấy tất cả đơn hiện tại
        orders = DB.get("D10", {}).get("orders", [])
        for o in orders:
            status = o.get("status")
            # Xử lý tất cả đơn hiện tại - bỏ qua chỉ các đơn đã hủy hoặc hoàn thành
            if status in {"CANCELLED", "REJECTED", "COMPLETED"}:
                continue
                
            for line in o.get("lines", []):
                s = str(line.get("sku", "")).upper()
                if s and s not in seen:
                    seen.add(s)
                    sku_candidates.append(s)
                    sku_order_count[s] = 1
                elif s in seen:
                    sku_order_count[s] = sku_order_count.get(s, 0) + 1
        
        # 2) Thêm SKU từ inventory
        inv_skus = set((DB.get("D3", {}).get("inventory_realtime", {}) or {}).keys())
        for s in inv_skus:
            s_up = str(s).upper()
            if s_up and s_up not in seen:
                seen.add(s_up)
                sku_candidates.append(s_up)
        
        # 3) Thêm SKU từ sales history
        for r in reversed(sales_history):
            s = str(r.get("sku","")).upper()
            if s and s not in seen:
                seen.add(s)
                sku_candidates.append(s)
                if len(sku_candidates) >= max(1, p4_max_skus_from_sales): break
        
        # Sắp xếp theo số đơn: SKU có nhiều đơn nhất đứng trước
        sku_candidates.sort(key=lambda s: (-sku_order_count.get(s, 0), s))
        
        items, mode = sku_candidates, "multi"
    else:
        items, mode = [sku], "single"

    plan_rows: List[Dict[str, Any]] = []
    avg_per_day_map: Dict[str, float] = {}
    today_str = date.today().isoformat()

    # chọn mean_mode từ form (ưu tiên) hoặc CFG
    mean_mode = (form_data.get("mean_mode") or cfg_mean_mode or "calendar").lower()

    # --- vòng lặp SKU ---
    for s in items:
        # 1) Avg/ngày: ưu tiên forecast P2 (hợp lệ TTL) theo mean_mode
        fc = P2_FC.get(s)
        avg_daily = 0.0
        if fc:
            print(f"[DEBUG P4] Found P2 forecast for {s}: avg_per_day_calendar={fc.get('avg_per_day_calendar')}, avg_per_day={fc.get('avg_per_day')}")
            ts = fc.get("ts")
            ts_ok = True
            if ts:
                try:
                    ts_dt = datetime.fromisoformat(str(ts))
                    age_days = (datetime.now() - ts_dt).days
                    ts_ok = age_days <= max(0, forecast_ttl_days)
                except Exception:
                    ts_ok = True
            if ts_ok:
                if mean_mode == "calendar":
                    avg_daily = float(fc.get("avg_per_day_calendar", fc.get("avg_per_day", 0.0)) or 0.0)
                else:
                    avg_daily = float(fc.get("avg_per_day_sales_days", fc.get("avg_per_day", 0.0)) or 0.0)
        if avg_daily == 0.0:
            if mean_mode == "calendar":
                avg_daily = _avg_daily_calendar(sales_history, s, window_days=30)
            else:
                avg_daily = _avg_daily_from_sales(sales_history, s, window_days=30)
        avg_per_day_map[s] = round(avg_daily, 2)

        # 2) Safety Stock & ROP
        dLT = avg_daily * max(1, LT)
        if ss_mode == "percent":
            SS = int(round(ss_percent * dLT))
        elif ss_mode == "fixed":
            SS = int(ss_fixed_by_sku.get(s, ss_fixed))
        elif ss_mode == "z":
            std = _std_daily_calendar(sales_history, s, window_days=30)
            SS = int(round(service_z * std * (LT ** 0.5)))
        else:
            SS = 0
        ROP_auto = int(round(dLT + SS))
        ROP_eff = reorder_point if reorder_point > 0 else ROP_auto

        # 3) On-hand & On-order
        stock = _current_stock(DB, s)
        on_order = int(on_order_map.get(s, 0) or 0)

        # 4) Đề xuất
        need_this_cycle = int(round(avg_daily * max(1, cycle_days)))
        if stock + on_order < ROP_eff:
            qty_suggest = max(0, order_up_to - (stock + on_order))
            note = (
                f"Tồn {stock} + Đang về {on_order} < ROP {ROP_eff} "
                f"(d̄·LT {int(round(dLT))} + SS {SS}) → nhập tới {order_up_to}"
            )
        else:
            qty_suggest = 0
            note = f"Tồn {stock} + Đang về {on_order} ≥ ROP {ROP_eff} → chưa cần nhập"

        plan_rows.append({
            "date": today_str,
            "sku": s,
            "qty": qty_suggest,
            "note": note,
            "avg_per_day": round(avg_daily, 2),
            "need_cycle": need_this_cycle,
            "cycle_days": cycle_days,
            "rop": ROP_eff,
            "order_up_to": order_up_to,
            "on_order": on_order,
            "stock": stock,  # Thêm tồn kho hiện tại
            "lead_time_days": LT,
            "ss_mode": ss_mode,
            "safety_stock": SS,
        })

    result = {
        "mode": mode,
        "items": items,
        "plan_rows": plan_rows,
        "avg_per_day": avg_per_day_map,
        "params": {
            "cycle_days": cycle_days,
            "reorder_point": reorder_point,
            "order_up_to": order_up_to,
            "lead_time_days": LT,
            "ss_mode": ss_mode,
        },
    }

    # ======= LƯU KẾT QUẢ (NEW) =======
    _persist_plan(DB, result)

    messages = [f"Đã tạo & lưu kế hoạch cho {len(items)} SKU (ưu tiên dùng forecast từ P2 nếu có)."]
    return result, messages
