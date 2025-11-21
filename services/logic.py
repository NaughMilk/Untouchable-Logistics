# services/logic.py
from datetime import date, datetime, timedelta
from collections import defaultdict
from typing import Dict, Any, Tuple, List
from services.scheduler import plan_delivery_for_all, plan_delivery_for_order
from processes import p4



from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Tuple
# ----- Small helpers for demo key:value strings -----
# "SKU1:100;SKU2:50"  -> {"SKU1": 100, "SKU2": 50}
from typing import Dict

def parse_kv(s: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    if not s:
        return out
    for part in s.split(";"):
        part = part.strip()
        if not part or ":" not in part:
            continue
        k, v = part.split(":", 1)
        k = k.strip()
        v = v.strip()
        try:
            # chấp nhận "10" hoặc "10.0"
            out[k] = int(float(v))
        except Exception:
            # bỏ qua mục lỗi
            continue
    return out

def parse_kv_total(s: str) -> int:
    return sum(parse_kv(s).values())

# --------- FORECAST HELPERS (no external libs) ---------

def _daterange(d0: date, d1: date):
    cur = d0
    while cur <= d1:
        yield cur
        cur += timedelta(days=1)

def build_daily_series(db: Dict[str, Any], window_days: int = 28, sku: str | None = None):
    """
    Gom dữ liệu bán hàng về chuỗi theo ngày, ORDER ASC, độ dài window_days.
    sales_history item: {date:'YYYY-MM-DD', sku:'SKU1', qty:int, ...}
    """
    today = date.today()
    start = today - timedelta(days=window_days - 1)

    # tổng theo ngày (lọc theo sku nếu có)
    daily: Dict[str, int] = {}
    for rec in db.get("D1", {}).get("sales_history", []):
        dstr = rec.get("date") or rec.get("created_at", "")[:10]
        if not dstr:
            continue
        try:
            d = datetime.strptime(dstr, "%Y-%m-%d").date()
        except Exception:
            # created_at 'YYYY-MM-DDTHH:MM:SS' → lấy 10 ký tự đầu
            try:
                d = datetime.strptime(dstr[:10], "%Y-%m-%d").date()
            except Exception:
                continue
        if d < start or d > today:
            continue
        if sku and rec.get("sku") != sku:
            continue
        q = int(rec.get("qty", 0))
        daily[str(d)] = daily.get(str(d), 0) + q

    # điền thiếu ngày = 0
    series = []
    for d in _daterange(start, today):
        ds = d.isoformat()
        series.append({"date": ds, "qty": int(daily.get(ds, 0))})

    return series  # ASC by date, length = window_days


def moving_average(series: List[float], k: int = 3) -> float:
    if not series:
        return 0.0
    k = max(1, min(k, len(series)))
    return sum(series[-k:]) / k


def ses_forecast(series: List[float], alpha: float = 0.3) -> float:
    """Simple Exponential Smoothing → dự báo 1 bước tiếp theo."""
    if not series:
        return 0.0
    s = series[0]
    for x in series[1:]:
        s = alpha * x + (1 - alpha) * s
    return s  # one-step ahead


def holt_winters_additive(series: List[float], season_length: int = 7,
                          alpha: float = 0.3, beta: float = 0.1, gamma: float = 0.3) -> float:
    """
    Holt-Winters additive (mùa vụ cộng). Dự báo 1 bước tiếp theo.
    Cần dữ liệu ≥ 2*season_length để ổn.
    """
    n = len(series)
    if n == 0:
        return 0.0
    if n < 2 * season_length:
        # fallback an toàn
        return ses_forecast(series, alpha=alpha)

    # init level, trend, season
    L = series[0]
    T = (series[season_length] - series[0]) / season_length
    S = [0.0] * season_length
    # khởi tạo mùa vụ theo chênh lệch so với trung bình mùa đầu
    base = sum(series[:season_length]) / season_length
    for i in range(season_length):
        S[i] = series[i] - base

    for t in range(n):
        x = series[t]
        s_idx = t % season_length
        prev_L = L
        L = alpha * (x - S[s_idx]) + (1 - alpha) * (L + T)
        T = beta * (L - prev_L) + (1 - beta) * T
        S[s_idx] = gamma * (x - L) + (1 - gamma) * S[s_idx]

    # forecast next step (m=1)
    m = 1
    s_idx = (n + m - 1) % season_length
    yhat = L + m * T + S[s_idx]
    return yhat


# ===================== Các process =====================

def p1(form: Dict[str, Any], db: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """
    Demo nạp dữ liệu thủ công (tùy chọn):
      sales=SKU1:100;SKU2:50
      inventory=SKU1:20;SKU2:10
      price_index=1.02
    """
    sales = form.get("sales", "")
    inv = form.get("inventory", "")
    price_index = form.get("price_index", "")

    if sales:
        db.setdefault("D1", {}).setdefault("sales_history", []).append(
            {"raw": sales, "ts": datetime.now().isoformat()}
        )
    if inv:
        db.setdefault("D3", {}).setdefault("inventory_realtime", {}).update(parse_kv(inv))
    if price_index:
        db.setdefault("D2", {}).setdefault("market", {})["price_index"] = float(price_index)

    return (
        {"msg": "P1 done", "saved": {"D1": bool(sales), "D3": bool(inv), "D2.price_index": bool(price_index)}},
        ["Đã nạp dữ liệu vào D1/D3/D2"],
    )


def p2(form, db):
    """
    P2 – Forecast (auto model):
      - Nếu đủ dài cho mùa vụ (>= 2*season_length) → Holt-Winters additive
      - Else nếu đủ điểm → SES
      - Else → Moving Average
    Có thể ép mô hình qua form["method"] in {"auto","moving_avg","ses","holt"}.
    """
    sku = (form.get("sku") or "").strip() or None
    horizon_days = int(form.get("horizon_days", form.get("h", "7")))
    window_days  = int(form.get("window_days", form.get("w", "14")))
    method       = (form.get("method") or "auto").lower()
    season_len   = int(form.get("season_len", "7"))

    # 1) build series (ASC)
    series_rec = build_daily_series(db, window_days=window_days, sku=sku)
    y = [r["qty"] for r in series_rec]  # float/int

    # 2) chọn mô hình
    if method == "moving_avg":
        yhat = moving_average(y, k=min(3, len(y)))  # rất ngắn thì k nhỏ
        used = "moving_avg"
    elif method == "ses":
        yhat = ses_forecast(y, alpha=0.35)
        used = "ses"
    elif method == "holt":
        yhat = holt_winters_additive(y, season_length=season_len, alpha=0.3, beta=0.08, gamma=0.3)
        used = "holt"
    else:
        # auto
        if len(y) >= 2 * season_len:
            yhat = holt_winters_additive(y, season_length=season_len, alpha=0.3, beta=0.08, gamma=0.3)
            used = "holt"
        elif len(y) >= 3:
            yhat = ses_forecast(y, alpha=0.35)
            used = "ses"
        else:
            yhat = moving_average(y, k=min(3, len(y)))
            used = "moving_avg"

    demand_next = max(0, int(round(yhat)))
    result = {
        "sku": sku or "ALL",
        "method_used": used,
        "horizon_days": horizon_days,
        "window_days": window_days,
        "season_len": season_len,
        "demand_next": demand_next,
        "avg_per_day": round(sum(y) / len(y), 2) if y else 0.0,
        "samples": series_rec,  # [{date, qty}] ASC
    }

    # 3) ghi vào D5 để các tiến trình sau dùng
    db.setdefault("D5", {})["forecast"] = {
        "sku": result["sku"],
        "method": result["method_used"],
        "horizon_days": result["horizon_days"],
        "window_days": result["window_days"],
        "season_len": result["season_len"],
        "demand_next": result["demand_next"],
        "updated_at": datetime.now().isoformat(timespec="seconds")
    }

    return result, [f"Forecast {result['method_used']} → {result['demand_next']} đơn vị/kỳ tiếp theo."]


def p3(form: Dict[str, Any], db: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    threshold = int(form.get("threshold", "100"))
    inv_total = sum(db.get("D3", {}).get("inventory_realtime", {}).values())
    result = {"inv_total": inv_total, "shortage": inv_total < threshold, "threshold": threshold}
    db.setdefault("D3", {})["analysis"] = result
    return result, [f"Tổng tồn: {inv_total}. Thiếu hụt? {result['shortage']} (ngưỡng {threshold})"]


def p4(form: Dict[str, Any], db: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """
    Kế hoạch nhập đơn giản: max(0, forecast - tồn).
    (Không tự thêm order demo để tránh lẫn với order thật của khách.)
    """
    forecast = db.get("D5", {}).get("forecast", {}).get("demand_next", 0)
    inv_total = sum(db.get("D3", {}).get("inventory_realtime", {}).values())
    plan_qty = max(0, int(forecast) - int(inv_total))
    leadtime = int(form.get("leadtime_days", "7"))
    plan = {"plan_qty": plan_qty, "leadtime_days": leadtime}
    db.setdefault("D6", {})["periodic_plan"] = plan
    return plan, [f"Kế hoạch nhập (demo): {plan_qty} đơn vị, LT {leadtime} ngày"]


def p5(form: Dict[str, Any], db: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    plan_qty = db.get("D6", {}).get("periodic_plan", {}).get("plan_qty", 0)
    sup_cap = int(form.get("supplier_capacity", "1000"))
    alt = form.get("alt_supplier", "SUP-B")
    info = {"need": plan_qty, "cap": sup_cap, "use_alternative": plan_qty > sup_cap, "alt": alt}
    db.setdefault("D4", {})["last_supply_check"] = info
    msg = "Nguồn chính đủ" if not info["use_alternative"] else f"Dùng NCC thay thế: {alt}"
    return info, [msg]


def p6_demo(form: Dict[str, Any], db: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Giữ lại phiên bản demo nếu bạn muốn gọi thủ công (không dùng mặc định)."""
    plan_qty = db.get("D6", {}).get("periodic_plan", {}).get("plan_qty", 0)
    truck_cap = max(1, int(form.get("truck_capacity", "200")))
    trips = -(-plan_qty // truck_cap)  # ceil
    schedule = {"total_qty": plan_qty, "truck_capacity": truck_cap, "trips": int(trips)}
    db.setdefault("D7", {})["delivery_schedule"] = schedule
    return schedule, [f"Lịch giao (demo): {trips} chuyến, tải {truck_cap}/chuyến"]


def p7(form: Dict[str, Any], db: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    delay_pct = float(form.get("delay_pct", "0.1"))
    damage_pct = float(form.get("damage_pct", "0.02"))
    qty = db.get("D6", {}).get("periodic_plan", {}).get("plan_qty", 0)
    effective = int(qty * (1 - delay_pct) * (1 - damage_pct))
    res = {"planned": qty, "effective": effective, "delay_pct": delay_pct, "damage_pct": damage_pct}
    db.setdefault("D9", {})["results"] = res
    return res, [f"KQ mô phỏng: hiệu dụng {effective}/{qty}"]


def p8(form: Dict[str, Any], db: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    r = db.get("D9", {}).get("results", {})
    planned, effective = r.get("planned", 0), r.get("effective", 0)
    add_qty = max(0, planned - effective)
    proposal = {"action": ("OK, giữ lịch" if add_qty == 0 else f"Bổ sung {add_qty} đơn vị"), "add_qty": add_qty}
    db.setdefault("D7", {})["adjustment"] = proposal
    return proposal, [proposal["action"]]


def p9(form: Dict[str, Any], db: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    return (
        {
            "forecast": db.get("D5", {}).get("forecast", {}),
            "plan": db.get("D6", {}).get("periodic_plan", {}),
            "schedule": db.get("D7", {}),
            "risk": db.get("D9", {}).get("results", {}),
            "inventory": db.get("D3", {}).get("inventory_realtime", {}),
        },
        ["Đã kết xuất báo cáo tổng hợp (demo)"],
    )


def p10(form: Dict[str, Any], db: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    packet = {
        "schedule": db.get("D7", {}).get("delivery_schedule"),
        "adjustment": db.get("D7", {}).get("adjustment"),
        "risk": db.get("D9", {}).get("results"),
        "periodic_plan": db.get("D6", {}).get("periodic_plan"),
    }
    return packet, ["Đã chuẩn bị gói kết quả cuối cùng (demo)"]


# Bảng định tuyến mặc định
PROCESS_MAP = {
    "P1": p1,
    "P2": p2,
    "P3": p3,
    "P4": p4,
    "P5": p5,
    # "P6": p6_demo,  # nếu muốn dùng bản demo thay vì bộ lập lịch thật, bật dòng này
    "P7": p7,
    "P8": p8,
    "P9": p9,
    "P10": p10,
}


# ===================== Router chính =====================

# services/logic.py
def run_process(pid, form_data, DB):
    pid = (pid or "").upper()

    if pid == "P2":
        from processes import p2
        return p2.run(form_data, DB)

    elif pid == "P4":
        from processes import p4
        return p4.run(form_data, DB)

    elif pid == "P6":
        cap   = int(form_data.get("daily_cap",  form_data.get("truck_capacity", 50) or 50))
        many  = int(form_data.get("many_qty",   10))
        short = int(form_data.get("short_days", 2))
        ss    = int(form_data.get("safety_stock", 0))  # nếu muốn

        result = plan_delivery_for_all(
            DB,
            daily_cap=cap,
            many_qty=many,
            short_days=short,
            safety_stock=ss,
            include_ok_suppliers=True,  # <- luôn trả bảng NCC
        )

        messages = [f"Đã lập lịch với DAILY_CAP={cap}, MANY_QTY={many}, SHORT_DAYS={short}, SAFETY_STOCK={ss}."]

        # GỘP P5 vào: enrich thêm quyết định “dùng NCC thay thế?”
        shortages = result.get("shortages", [])
        if shortages:
            sup_cap = int(form_data.get("supplier_capacity", "1000"))
            alt = form_data.get("alt_supplier", "SUP-B")

            enriched = []
            for s in shortages:
                need = int(s.get("qty") or s.get("need") or 0)
                use_alt = need > sup_cap
                enriched.append({**s, "cap": sup_cap, "use_alternative": use_alt, "alt": alt})
            result["shortages"] = enriched

            msg = "Nguồn chính đủ" if all(not e["use_alternative"] for e in enriched) else f"Dùng NCC thay thế: {alt}"
            messages.append(msg)

        return result, messages

    return {"error": f"Unknown PID {pid}"}, []