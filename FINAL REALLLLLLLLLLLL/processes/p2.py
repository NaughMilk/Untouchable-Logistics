# processes/p2.py
from datetime import datetime, timedelta, date
from statistics import mean
from collections import defaultdict

# ===================== helpers =====================

def _iso_to_date(x):
    if not x:
        return None
    try:
        return datetime.fromisoformat(str(x)).date()
    except Exception:
        # thử cắt phần "T..." nếu có
        try:
            return datetime.fromisoformat(str(x).split("T", 1)[0]).date()
        except Exception:
            return None

def _daily_series_for_sku(sales, sku):
    """
    Trả về dict {date -> qty} chỉ của sku.
    sales: list[{date/ts/created_at, sku, qty}]
    """
    daily = defaultdict(int)
    sku_up = (sku or "").upper()
    for r in sales:
        if sku_up and (str(r.get("sku", "")).upper() != sku_up):
            continue
        d = r.get("date") or r.get("ts") or r.get("created_at")
        d = _iso_to_date(d)
        if not d:
            continue
        q = int(r.get("qty", 0) or 0)
        daily[d] += q
    return dict(daily)

def _window_samples(daily_map, window_days):
    """
    Lấy các ngày mới nhất trong cửa sổ window_days
    (theo số ngày có phát sinh bán).
    Trả về: (samples:list[{date,qty}], avg_per_day:float)
    """
    if not daily_map:
        return [], 0.0
    dates = sorted(daily_map.keys())
    pick = dates[-min(len(dates), window_days):]
    samples = [{"date": d.isoformat(), "qty": daily_map[d]} for d in pick]
    avg = mean(daily_map[d] for d in pick) if pick else 0.0
    return samples, float(avg)

def _calendar_avg(daily_map, calendar_window_days):
    """
    Trung bình theo NGÀY LỊCH: tính trên dãy ngày liên tiếp kết thúc hôm nay
    (bao gồm cả ngày 0 bán). Trả về (avg:float, start:date, end:date)
    """
    if calendar_window_days <= 0:
        return 0.0, None, None
    end = date.today()
    start = end - timedelta(days=calendar_window_days - 1)
    total = 0
    for i in range(calendar_window_days):
        d = start + timedelta(days=i)
        total += int(daily_map.get(d, 0) or 0)
    return float(total) / float(calendar_window_days), start, end

def _naive_forecast(avg_per_day, horizon):
    today = datetime.now().date()
    # giữ avg_per_day dạng float; chỉ lượng theo ngày là số nguyên để dễ dùng
    return [
        {"date": (today + timedelta(days=i)).isoformat(), "qty": int(round(avg_per_day))}
        for i in range(1, horizon + 1)
    ]

def _persist_to_db(DB, payload):
    """
    Ghi kết quả dự báo vào DB["DSS"]["P2"]["forecast"] theo dạng:
      {
        "<SKU>": {
           "avg_per_day": float,
           "window_days": int,
           "horizon_days": int,
           "demand_next": int,
           "method": str,
           "ts": "...ISO..."
        },
        ...
      }
    """
    dss = DB.setdefault("DSS", {})
    p2  = dss.setdefault("P2", {})
    store = p2.setdefault("forecast", {})

    now_iso = datetime.now().isoformat(timespec="seconds")

    if payload.get("mode") == "single":
        sku = payload["sku"]
        store[sku] = {
            # giữ tương thích: avg_per_day là calendar-based (nếu có), fallback sang sales-day
            "avg_per_day": payload.get("avg_per_day_calendar", payload["avg_per_day"]),
            "avg_per_day_calendar": payload.get("avg_per_day_calendar"),
            "avg_per_day_sales_days": payload.get("avg_per_day_sales_days"),
            # window metadata
            "window_days": payload.get("sample_days", payload.get("window_days")),
            "sample_days": payload.get("sample_days"),
            "calendar_window_days": payload.get("calendar_window_days"),
            "horizon_days": payload["horizon_days"],
            "demand_next": payload["demand_next"],
            "method": payload.get("method", "auto"),
            "ts": now_iso,
        }
    elif payload.get("mode") == "multi":
        for it in payload.get("items", []):
            sku = it["sku"]
            store[sku] = {
                "avg_per_day": it.get("avg_per_day_calendar", it["avg_per_day"]),
                "avg_per_day_calendar": it.get("avg_per_day_calendar"),
                "avg_per_day_sales_days": it.get("avg_per_day_sales_days"),
                "window_days": it.get("sample_days", it.get("window_days")),
                "sample_days": it.get("sample_days"),
                "calendar_window_days": it.get("calendar_window_days"),
                "horizon_days": it["horizon_days"],
                "demand_next": it["demand_next"],
                "method": it.get("method", "auto"),
                "ts": now_iso,
            }

    # có thể lưu thêm meta lần chạy gần nhất
    p2["last_run"] = {"ts": now_iso, "horizon_days": payload.get("horizon_days"),
                      "window_days": payload.get("window_days"),
                      "mode": payload.get("mode")}
    
    # Lưu vào MySQL nếu đang dùng MySQL
    try:
        from database_driver import DBDriver
        if isinstance(DB, DBDriver):
            DB.save_dss_forecast(store)
            print(f"[INFO] ✅ Saved P2 forecast to MySQL ({len(store)} SKUs)")
    except Exception as e:
        print(f"[WARN] Cannot save P2 forecast to MySQL: {e}")

# ===================== main =====================

def run(DB: dict, form: dict):
    """
    Nếu form['sku'] có giá trị -> mode 'single'
    Nếu rỗng -> mode 'multi' cho tất cả SKU
    Phương pháp mặc định: 'auto' (hiện dùng trung bình đơn giản)
    Đồng thời LƯU forecast vào DB["DSS"]["P2"]["forecast"] cho P4 đọc.
    """
    sales = DB.get("D1", {}).get("sales_history", [])
    if not sales:
        return (
            {"mode": "empty", "msg": "Chưa có dữ liệu bán hàng (D1.sales_history)."},
            ["Không có dữ liệu bán hàng để dự báo."]
        )

    sku = (form.get("sku") or "").strip().upper()
    horizon = int(form.get("horizon_days") or 7)
    window = int(form.get("window_days") or 14)
    method = (form.get("method") or "auto").lower()

    # ==== SINGLE SKU ====
    if sku:
        daily = _daily_series_for_sku(sales, sku)
        samples, avg_sales_days = _window_samples(daily, window)
        avg_calendar, cal_start, cal_end = _calendar_avg(daily, window)
        # mặc định đồng bộ với P4: dùng calendar mean làm avg chính
        forecast = _naive_forecast(avg_calendar, horizon)
        payload = {
            "mode": "single",
            "sku": sku,
            "samples": samples,
            # giữ avg float, không làm tròn sớm
            "avg_per_day": avg_calendar,
            "avg_per_day_calendar": avg_calendar,
            "avg_per_day_sales_days": avg_sales_days,
            "sample_days": len(samples),
            "calendar_window_days": window,
            "horizon_days": horizon,
            "demand_next": sum(x["qty"] for x in forecast),
            "method": method,
            "forecast": forecast,
        }
        # LƯU vào DB để P4 đọc
        _persist_to_db(DB, payload)

        msgs = [
            f"Đã lưu forecast P2 cho 1 SKU.",
            f"Dự báo {horizon} ngày tới cho {sku} bằng {method}."
        ]
        return payload, msgs

    # ==== MULTI SKU ====
    # Ưu tiên lấy SKU từ các đơn đặt hàng (orders), sau đó từ inventory và sales
    seen = set()
    all_skus = []
    sku_order_map = {}  # Map SKU -> {total_qty, order_count} từ orders
    
    # 1) Lấy SKU từ các đơn đặt hàng (orders) - lấy tất cả đơn hiện tại
    orders = DB.get("D10", {}).get("orders", [])
    for o in orders:
        status = o.get("status")
        # Xử lý tất cả đơn hiện tại (NEW, CONFIRMED, APPROVED, etc.)
        # Bỏ qua chỉ các đơn đã hủy hoặc hoàn thành
        if status in {"CANCELLED", "REJECTED", "COMPLETED"}:
            continue
            
        for line in o.get("lines", []):
            s = str(line.get("sku", "")).upper()
            if not s:
                continue
                
            if s not in seen:
                seen.add(s)
                all_skus.append(s)
                sku_order_map[s] = {"total_qty": 0, "order_count": 0}
            
            # Tổng hợp số lượng từ đơn
            qty = int(line.get("qty", 0) or 0)
            if s in sku_order_map:
                sku_order_map[s]["total_qty"] += qty
                sku_order_map[s]["order_count"] += 1
    
    # 2) Thêm SKU từ inventory
    inv_skus = set((DB.get("D3", {}).get("inventory_realtime", {}) or {}).keys())
    for s in inv_skus:
        s_up = str(s).upper()
        if s_up and s_up not in seen:
            seen.add(s_up)
            all_skus.append(s_up)
    
    # 3) Thêm SKU từ sales history
    for r in sales:
        s = (r.get("sku") or "").upper()
        if s and s not in seen:
            seen.add(s)
            all_skus.append(s)

    items = []
    for s in sorted(all_skus):
        daily = _daily_series_for_sku(sales, s)
        samples, avg_sales_days = _window_samples(daily, window)
        avg_calendar, cal_start, cal_end = _calendar_avg(daily, window)
        forecast = _naive_forecast(avg_calendar, horizon)
        items.append({
            "sku": s,
            "avg_per_day": avg_calendar,
            "avg_per_day_calendar": avg_calendar,
            "avg_per_day_sales_days": avg_sales_days,
            "sample_days": len(samples),
            "calendar_window_days": window,
            "horizon_days": horizon,
            "demand_next": sum(x["qty"] for x in forecast),
            "method": method,
            "samples": samples,
            "forecast": forecast,
        })

    payload = {
        "mode": "multi",
        "items": items,
        "horizon_days": horizon,
        "window_days": window,
        "method": method,
    }

    # LƯU vào DB để P4 đọc
    _persist_to_db(DB, payload)

    msgs = [
        f"Đã dự báo {horizon} ngày tới cho {len(items)} SKU (phương pháp {method}).",
        "Đã lưu vào DB.DSS.P2.forecast để P4 đọc."
    ]
    return payload, msgs
