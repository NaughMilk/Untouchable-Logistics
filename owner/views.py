from flask import render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import check_password_hash
from functools import wraps

from . import owner_bp
from stores.store import DB
from stores.users import USERS, add_user
from datetime import datetime
from werkzeug.security import generate_password_hash
import uuid, datetime as dt
from services.data_sync import sync_orders_into_sales_history
from utils.logging_utils import safe_print
from utils.status_mapper import to_db_status

print = safe_print  # type: ignore


def _get_active_db():
    try:
        from app import DB as AppDB
        return AppDB
    except Exception:
        return DB


def _using_mysql():
    try:
        from database_driver import DBDriver
        return isinstance(_get_active_db(), DBDriver)
    except Exception:
        return False
# ------------------------
# Inject số thông báo chưa đọc cho mọi template OWNER
# ------------------------
@owner_bp.app_context_processor
def inject_owner_notifs():
    try:
        notifs_data = DB.get("NOTIFS", {})
        if isinstance(notifs_data, dict):
            rows = list(notifs_data.get("owner", []))
        else:
            rows = []
        rows.sort(key=lambda x: x.get("created_at", "") or "", reverse=True)
        unread = sum(1 for n in rows if not n.get("read"))
        # 10 thông báo mới nhất cho panel
        return {
            "owner_unread": unread,
            "owner_notifs_recent": rows[:10],
        }
    except Exception as e:
        print(f"[WARN] Error injecting owner notifications: {e}")
        return {
            "owner_unread": 0,
            "owner_notifs_recent": [],
        }


# ------------------------
# Guard: chỉ OWNER mới vào
# ------------------------
def owner_login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = session.get("user")
        if not user or user.get("role") != "owner":
            flash("Bạn cần đăng nhập khu vực Chủ hệ thống.", "error")
            return redirect(url_for("owner.login"))
        return view(*args, **kwargs)
    return wrapped

# ------------------------
# Đăng nhập / Đăng xuất
# ------------------------
@owner_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form.get("username", "").strip().lower()
        p = request.form.get("password", "")
        company_code = request.form.get("company_code", "").strip()
        
        # Kiểm tra mã bảo mật bắt buộc
        if not company_code:
            flash("Vui lòng nhập mã bảo mật!", "error")
            return render_template("owner_login.html")
        
        # Mã bảo mật mặc định (có thể thay đổi)
        VALID_CODE = "ADMIN2025"
        if company_code != VALID_CODE:
            flash("Mã bảo mật không đúng!", "error")
            return render_template("owner_login.html")
        
        # Luôn ưu tiên load từ MySQL nếu MySQL được kết nối
        user = None
        try:
            from database_driver import DBDriver
            from stores.store import DB
            if isinstance(DB, DBDriver):
                from database import db, User
                session_db = db.get_session()
                try:
                    user_obj = session_db.query(User).filter(User.username == u).first()
                    if user_obj and user_obj.password_hash:
                        # Load user từ MySQL
                        user = {
                            "password_hash": user_obj.password_hash,
                            "role": user_obj.role,
                            "email": user_obj.email or "",
                            "created_at": user_obj.created_at.isoformat() if user_obj.created_at else None
                        }
                        USERS[u] = user  # Cache vào USERS dict
                        print(f"[INFO] ✅ Loaded user {u} from MySQL during login (role: {user_obj.role})")
                    else:
                        print(f"[WARN] User {u} not found in MySQL or has no password_hash")
                finally:
                    session_db.close()
            else:
                # Fallback: dùng USERS dict nếu không có MySQL
                user = USERS.get(u)
                if user:
                    print(f"[INFO] Using user {u} from USERS dict (no MySQL)")
        except Exception as e:
            print(f"[WARN] Cannot load user from MySQL: {e}")
            import traceback
            traceback.print_exc()
            # Fallback: dùng USERS dict
            user = USERS.get(u)
        
        if not user:
            flash("Sai tài khoản hoặc không phải OWNER.", "error")
            return render_template("owner_login.html")
        
        # Kiểm tra password_hash hợp lệ
        password_hash = user.get("password_hash", "")
        if not password_hash or len(password_hash.strip()) == 0:
            flash("Tài khoản chưa được cấu hình đúng. Vui lòng liên hệ quản trị viên.", "error")
            return render_template("owner_login.html")
        
        try:
            from stores.users import check_password_hash_compat
            if user["role"] == "owner" and check_password_hash_compat(password_hash, p):
                session["user"] = {"name": u, "role": "owner"}
                return redirect(url_for("owner.dashboard"))
            else:
                # Password sai hoặc role không đúng
                if user["role"] != "owner":
                    flash("Sai tài khoản hoặc không phải OWNER.", "error")
                else:
                    flash("Sai mật khẩu.", "error")
                return render_template("owner_login.html")
        except ValueError as e:
            # Lỗi invalid hash method
            print(f"[ERROR] Invalid password hash for user {u}: {e}")
            flash("Lỗi xác thực. Vui lòng liên hệ quản trị viên.", "error")
            return render_template("owner_login.html")
        except Exception as e:
            print(f"[ERROR] Login error for user {u}: {e}")
            flash("Sai tài khoản hoặc không phải OWNER.", "error")
            return render_template("owner_login.html")
    return render_template("owner_login.html")

@owner_bp.route("/logout")
def logout():
    if session.get("user", {}).get("role") == "owner":
        session.pop("user", None)
    return redirect(url_for("owner.login"))

# ======= Quên mật khẩu / Đặt lại mật khẩu (OWNER) =======
@owner_bp.route("/forgot", methods=["GET", "POST"], endpoint="forgot")
def forgot_password():
    DB.setdefault("RESET_TOKENS", {})
    if request.method == "POST":
        ident = (request.form.get("identifier") or "").strip().lower()
        user = USERS.get(ident)
        if not user or user.get("role") != "owner":
            flash("Không tìm thấy tài khoản OWNER phù hợp.", "danger")
            return render_template("owner_forgot.html")

        token = uuid.uuid4().hex
        DB["RESET_TOKENS"][token] = {
            "username": ident,
            "role": "owner",
            "exp": (dt.datetime.utcnow() + dt.timedelta(minutes=15)).isoformat()
        }
        flash("Đã tạo liên kết đặt lại mật khẩu (hiệu lực 15 phút).", "info")
        flash(f"Link đặt lại (DEMO): {url_for('owner.reset', token=token, _external=True)}", "info")
        return render_template("owner_forgot.html", token=token)

    return render_template("owner_forgot.html")


@owner_bp.route("/reset/<token>", methods=["GET", "POST"], endpoint="reset")
def reset_password(token):
    rec = DB.setdefault("RESET_TOKENS", {}).get(token)
    if not rec:
        flash("Liên kết không hợp lệ hoặc đã được sử dụng.", "danger")
        return redirect(url_for("owner.forgot"))

    try:
        exp = dt.datetime.fromisoformat(rec["exp"])
    except Exception:
        exp = dt.datetime.utcnow() - dt.timedelta(seconds=1)

    if dt.datetime.utcnow() > exp:
        DB["RESET_TOKENS"].pop(token, None)
        flash("Liên kết đã hết hạn.", "danger")
        return redirect(url_for("owner.forgot"))

    if request.method == "POST":
        pw1 = request.form.get("password") or ""
        pw2 = request.form.get("confirm") or ""
        if len(pw1) < 6:
            flash("Mật khẩu phải từ 6 ký tự.", "danger")
            return render_template("owner_reset.html", token=token)
        if pw1 != pw2:
            flash("Mật khẩu nhập lại không khớp.", "danger")
            return render_template("owner_reset.html", token=token)

        uname = rec["username"]
        u = USERS.get(uname)
        if not u or u.get("role") != "owner":
            flash("Tài khoản không hợp lệ.", "danger")
            return redirect(url_for("owner.forgot"))

        u["password_hash"] = generate_password_hash(pw1)
        DB["RESET_TOKENS"].pop(token, None)

        flash("Đổi mật khẩu thành công! Vui lòng đăng nhập lại.", "info")
        return redirect(url_for("owner.login"))

    return render_template("owner_reset.html", token=token)
# ======= Hết phần quên mật khẩu =======

# ------------------------
# Dashboard OWNER
# ------------------------
@owner_bp.route("/dashboard")
@owner_login_required
def dashboard():
    # Lấy DB từ app module để đảm bảo dùng MySQL nếu có
    try:
        from app import DB as AppDB
        current_db = AppDB
    except:
        current_db = DB
    
    print(f"[DEBUG] Owner dashboard - DB type: {type(current_db)}")
    try:
        sync_orders_into_sales_history(current_db)
    except Exception as e:
        print(f"[WARN] sync_orders_into_sales_history failed in dashboard: {e}")
    
    inv       = current_db.get("D3", {}).get("inventory_realtime", {})
    suppliers = current_db.get("D4", {}).get("suppliers", {})
    sched     = current_db.get("D7", {}).get("delivery_schedule", [])
    orders    = current_db.get("D10", {}).get("orders", [])
    
    print(f"[DEBUG] Dashboard - Orders: {len(orders)}, Schedule: {len(sched)}")

    # map sku -> tên hàng từ CATALOG
    sku2name = {}
    for grp in current_db.get("CATALOG", {}).values():
        for it in grp:
            sku2name[it["sku"]] = it["name"]

    # Luôn build danh sách nhà cung cấp cho mọi SKU
    sup_rows = []
    # 1) SKU đã có cấu hình NCC
    for sku, cfg in suppliers.items():
        sup_rows.append({
            "sku":     sku,
            "name":    sku2name.get(sku, sku),
            "stock":   inv.get(sku, 0),
            "primary": cfg.get("primary"),
            "alts":    cfg.get("alts", []),
        })
    # 2) Bổ sung SKU tồn kho nhưng chưa có cấu hình NCC
    for sku in inv.keys():
        if sku not in suppliers:
            sup_rows.append({
                "sku":     sku,
                "name":    sku2name.get(sku, sku),
                "stock":   inv.get(sku, 0),
                "primary": None,
                "alts":    [],
            })

    # Sắp xếp: ưu tiên tồn kho thấp trước, rồi theo SKU
    sup_rows.sort(key=lambda r: (r["stock"], r["sku"]))

    today = datetime.now().date().isoformat()
    waiting_status = {None, "NEW", "PENDING"}
    
    # Lấy lịch giao từ P6 (nếu có) hoặc D7 (fallback)
    dss_data = current_db.get("DSS", {})
    p6_data = dss_data.get("P6", {}) if isinstance(dss_data, dict) else {}
    
    # P6 có thể là list (từ _get_dss_p6) hoặc dict (từ in-memory)
    if isinstance(p6_data, list):
        p6_schedule = p6_data
    elif isinstance(p6_data, dict):
        p6_schedule = p6_data.get("delivery_schedule", [])
    else:
        p6_schedule = []
    
    # Đảm bảo là list
    if not isinstance(p6_schedule, list):
        p6_schedule = []
    if not isinstance(sched, list):
        sched = []
    
    final_schedule = p6_schedule if p6_schedule else sched
    
    # Đảm bảo final_schedule luôn là list
    if not isinstance(final_schedule, list):
        final_schedule = []
    else:
        final_schedule = list(final_schedule)
    
    # Lấy tên sản phẩm từ catalog
    from stores.store import sku_lookup
    sku_map = sku_lookup()

    # Lấy dữ liệu P2 (Dự báo nhu cầu)
    p2_data = current_db.get("DSS", {}).get("P2", {})
    forecast_data = p2_data.get("forecast", {}) if isinstance(p2_data, dict) else {}
    
    # Lấy dữ liệu P4 (Kế hoạch nhập)
    p4_data = current_db.get("DSS", {}).get("P4", {})
    plan_rows = p4_data.get("plan_rows", []) if isinstance(p4_data, dict) else []
    plan_by_sku = p4_data.get("by_sku", {}) if isinstance(p4_data, dict) else {}
    
    # Đếm số SKU unique có qty > 0 trong kế hoạch nhập (đồng bộ với report)
    plan_skus_needing_import = set()
    for row in plan_rows:
        if isinstance(row, dict):
            qty = row.get('qty', 0)
            try:
                qty_int = int(qty) if qty else 0
                if qty_int > 0:
                    sku = row.get('sku', '')
                    if sku:
                        plan_skus_needing_import.add(sku)
            except (ValueError, TypeError):
                pass
    
    # Tính toán danh sách sản phẩm cảnh báo: tồn kho thấp (<30, >0) và hết hàng (==0)
    low_stock_items = []
    n_low_stock = 0
    n_out_of_stock = 0
    for sku, qty in inv.items():
        qty_int = int(qty or 0)
        if qty_int == 0:
            n_out_of_stock += 1
            low_stock_items.append({
                "sku": sku,
                "name": sku2name.get(sku, sku),
                "stock": qty_int,
                "status": "hết hàng",
                "primary_supplier": suppliers.get(sku, {}).get("primary") if isinstance(suppliers.get(sku, {}), dict) else None
            })
        elif qty_int < 30:
            n_low_stock += 1
            low_stock_items.append({
                "sku": sku,
                "name": sku2name.get(sku, sku),
                "stock": qty_int,
                "status": "tồn kho thấp",
                "primary_supplier": suppliers.get(sku, {}).get("primary") if isinstance(suppliers.get(sku, {}), dict) else None
            })
    
    # Sắp xếp: hết hàng trước, sau đó tồn kho thấp, sắp xếp theo số lượng tăng dần
    low_stock_items.sort(key=lambda x: (0 if x["stock"] == 0 else 1, x["stock"]))
    
    # Lấy thông tin thiếu hàng từ P6 nếu có
    p6_data = current_db.get("DSS", {}).get("P6", {})
    p6_shortages = []
    if isinstance(p6_data, dict):
        p6_shortages = p6_data.get("shortages", [])
        if not isinstance(p6_shortages, list):
            p6_shortages = []
    
    # Gom nhóm thiếu hàng từ P6 theo SKU để không trùng lặp với low_stock_items
    p6_shortages_by_sku = {}
    for shortage in p6_shortages:
        if isinstance(shortage, dict) and not shortage.get("ok", False):
            sku = shortage.get("sku", "")
            if sku:
                if sku not in p6_shortages_by_sku:
                    p6_shortages_by_sku[sku] = {
                        "sku": sku,
                        "name": sku2name.get(sku, sku),
                        "deficit": 0,
                        "available": 0,
                        "need": 0
                    }
                p6_shortages_by_sku[sku]["deficit"] += int(shortage.get("deficit", 0) or 0)
                p6_shortages_by_sku[sku]["available"] = max(
                    p6_shortages_by_sku[sku]["available"],
                    int(shortage.get("available", 0) or 0)
                )
                p6_shortages_by_sku[sku]["need"] += int(shortage.get("need", 0) or 0)
    
    # Hợp nhất low_stock_items và p6_shortages_by_sku (ưu tiên P6 vì có thông tin chi tiết hơn)
    all_shortages = {}
    for item in low_stock_items:
        sku = item["sku"]
        all_shortages[sku] = item
    
    # Cập nhật hoặc thêm từ P6 shortages
    for sku, shortage_info in p6_shortages_by_sku.items():
        if sku in all_shortages:
            # Cập nhật thông tin nếu có từ P6
            all_shortages[sku].update({
                "deficit": shortage_info["deficit"],
                "need": shortage_info["need"],
                "available": shortage_info["available"],
                "has_p6_data": True
            })
        else:
            # Thêm mới nếu chưa có trong low_stock_items
            all_shortages[sku] = {
                "sku": sku,
                "name": shortage_info["name"],
                "stock": shortage_info["available"],
                "status": "thiếu hàng",
                "deficit": shortage_info["deficit"],
                "need": shortage_info["need"],
                "available": shortage_info["available"],
                "has_p6_data": True
            }
    
    # Chuyển về list và sắp xếp lại
    shortage_list = list(all_shortages.values())
    shortage_list.sort(key=lambda x: (
        0 if x.get("stock", 0) == 0 else (1 if x.get("stock", 10) <= 10 else 2),
        x.get("deficit", 0),
        x.get("stock", 0)
    ))
    
    # Tạo danh sách đơn chưa lập lịch (status NEW/Đủ khả năng đáp ứng/CONFIRMED nhưng chưa có trong delivery_schedule)
    scheduled_order_ids = {str(s.get("order_id") or s.get("id", "")).replace("SCH-", "") for s in final_schedule}
    orders_pending_schedule = [
        o for o in orders 
        if o.get("status") in {"NEW", "CONFIRMED", "Đủ khả năng đáp ứng", "APPROVED"}
        and str(o.get("id", "")) not in scheduled_order_ids
    ]
    
    # Tạo danh sách kết hợp: đơn đã lập lịch + đơn chưa lập lịch
    combined_schedule = list(final_schedule)
    
    # Đánh dấu các đơn trong schedule dựa trên status của order
    order_status_map = {
        str(o.get("id", "")): {
            "code": to_db_status(o.get("status")),
            "display": o.get("status"),
        }
        for o in orders
    }
    for s in combined_schedule:
        order_id = str(s.get("order_id") or s.get("id", "")).replace("SCH-", "")
        status_info = order_status_map.get(order_id, {})
        order_status = status_info.get("display")
        order_status_code = status_info.get("code")
        if not order_status and s.get("order_status"):
            order_status = s.get("order_status")
        if not order_status_code and order_status:
            order_status_code = to_db_status(order_status)
        
        # Gắn order_status (hiển thị) và code vào schedule entry để template có thể đọc
        if order_status:
            s["order_status"] = order_status
        if order_status_code:
            s["order_status_code"] = order_status_code
        
        if order_status_code in {"NEW", "PENDING"}:
            s["status_processing"] = True  # Đang xử lý
        elif order_status_code in {"APPROVED", "CONFIRMED"}:
            s["status_approved"] = True  # Đã duyệt - đủ khả năng đáp ứng
        elif order_status_code == "REJECTED":
            s["status_rejected"] = True
    
    # Thêm đơn chưa có trong schedule vào danh sách
    for o in orders_pending_schedule:
        order_status_display = o.get("status")
        order_status_code = to_db_status(order_status_display)
        new_entry = {
            "order_id": o.get("id"),
            "customer": o.get("customer", ""),
            "ship_date": None,  # Chưa có ngày giao
            "items": o.get("lines", []),
            "status_pending": True,  # Flag để biết đây là đơn chưa lập lịch
            "order_status": order_status_display,  # Hiển thị chuỗi gốc
            "order_status_code": order_status_code,
        }
        # Đánh dấu nếu đã được duyệt
        if order_status_code in {"APPROVED", "CONFIRMED"}:
            new_entry["status_approved"] = True
        elif order_status_code in {"NEW", "PENDING"}:
            new_entry["status_processing"] = True
        elif order_status_code == "REJECTED":
            new_entry["status_rejected"] = True
        combined_schedule.append(new_entry)

    # Hàm tiện ích: chuẩn hóa ngày tạo đơn về object date
    def _extract_order_date(order_obj):
        raw = order_obj.get("created_at") or order_obj.get("created") or order_obj.get("timestamp")
        if not raw:
            return None
        if isinstance(raw, datetime):
            return raw.date()
        if isinstance(raw, dt.datetime):
            return raw.date()
        if isinstance(raw, dt.date):
            return raw
        if isinstance(raw, (int, float)):
            try:
                return datetime.fromtimestamp(raw).date()
            except (OSError, OverflowError, ValueError):
                return None
        if isinstance(raw, str):
            text = raw.strip()
            if not text:
                return None
            # Xử lý ký tự Z hoặc dấu cách
            if text.endswith("Z"):
                text = text[:-1]
            text = text.replace("T", " ")
            try:
                return datetime.fromisoformat(text).date()
            except ValueError:
                try:
                    return datetime.strptime(text.split(" ")[0], "%Y-%m-%d").date()
                except ValueError:
                    return None
        return None

    # Chuẩn bị dữ liệu cho biểu đồ xu hướng 7 ngày
    last_7_dates = [datetime.now().date() - dt.timedelta(days=delta) for delta in range(6, -1, -1)]
    trend_counts_map = {day: {"total": 0, "confirmed": 0} for day in last_7_dates}
    for order in orders:
        order_date = _extract_order_date(order)
        if not order_date or order_date not in trend_counts_map:
            continue
        trend_counts_map[order_date]["total"] += 1
        if order.get("status") == "CONFIRMED":
            trend_counts_map[order_date]["confirmed"] += 1

    orders_trend = {
        "dates": [day.isoformat() for day in last_7_dates],
        "labels": [day.strftime("%d/%m") for day in last_7_dates],
        "totals": [trend_counts_map[day]["total"] for day in last_7_dates],
        "confirmed": [trend_counts_map[day]["confirmed"] for day in last_7_dates],
    }

    # Sắp xếp schedule theo ngày giao (ship_date) - đơn không có ngày sẽ ở cuối
    combined_schedule.sort(key=lambda s: (
        s.get("ship_date") is None,  # Đơn không có ngày sẽ về sau (True > False)
        s.get("ship_date") or "",    # Sắp xếp theo ship_date (None sẽ được chuyển thành "")
        s.get("order_id") or ""       # Tie-break: theo order_id nếu cùng ngày
    ))

    # Đếm đơn hàng theo từng trạng thái cho biểu đồ
    orders_by_status = {"waiting": 0, "approved": 0, "rejected": 0}
    for o in orders:
        status_code = to_db_status(o.get("status"))
        if status_code == "NEW":
            orders_by_status["waiting"] += 1
        elif status_code in {"PENDING", "APPROVED", "CONFIRMED"}:
            orders_by_status["approved"] += 1
        elif status_code == "REJECTED":
            orders_by_status["rejected"] += 1
    
    snapshot = {
        "forecast": forecast_data,
        "plan_rows": plan_rows,
        "plan_by_sku": plan_by_sku,
        "p2_last_run": p2_data.get("last_run", {}) if isinstance(p2_data, dict) else {},
        "p4_last_run": p4_data.get("last_run", {}) if isinstance(p4_data, dict) else {},
        "schedule": {"delivery_schedule": combined_schedule},  # Dùng combined_schedule

        "orders_waiting":       sum(1 for o in orders if o.get("status") in waiting_status),
        "orders_waiting_list":  [o for o in orders if o.get("status") in waiting_status],

        "deliveries_today":     sum(1 for s in final_schedule if s.get("ship_date") == today),
        "delivery_today":       [s for s in final_schedule if s.get("ship_date") == today],
        # Đếm số đơn hàng có trạng thái "Đang xử lý" (NEW, PENDING, APPROVED)
        "orders_processing":    sum(1 for o in orders if o.get("status") in {"NEW", "PENDING", "APPROVED"}),
        
        # Dữ liệu cho biểu đồ
        "orders_by_status": orders_by_status,
        "orders_trend": orders_trend,

        "low_stock_alerts":     n_low_stock,
        "out_of_stock_alerts":  n_out_of_stock,
        "low_stock_items":      shortage_list,  # Danh sách chi tiết các sản phẩm thiếu
        "avg_leadtime_days":    current_db.get("metrics", {}).get("avg_leadtime_days", 2),
        "plan_skus_count":      len(plan_skus_needing_import),  # Số SKU cần nhập từ P4 (đồng bộ với report)
    }

    return render_template(
        "owner_dashboard.html",
        user=session["user"],
        snapshot=snapshot,
        sup_rows=sup_rows,  # 👈 thêm dòng này để template hiển thị cột P5 + bảng chi tiết
        sku_lookup=sku_map,  # 👈 thêm sku_lookup để hiển thị tên sản phẩm
    )

# ------------------------
# Lịch giao đề xuất
# ------------------------
@owner_bp.route("/schedule")
@owner_login_required
def schedule():
    from datetime import date
    
    # Lấy lịch giao từ P6 (nếu có) hoặc D7 (fallback)
    try:
        p6_data = DB.get("DSS", {}).get("P6", {})
        p6_schedule = p6_data.get("delivery_schedule") if isinstance(p6_data, dict) else None
        if not isinstance(p6_schedule, list):
            p6_schedule = []
    except (AttributeError, TypeError):
        p6_schedule = []
    
    try:
        d7_data = DB.get("D7", {})
        d7_schedule = d7_data.get("delivery_schedule") if isinstance(d7_data, dict) else None
        if not isinstance(d7_schedule, list):
            d7_schedule = []
    except (AttributeError, TypeError):
        d7_schedule = []
    
    final_schedule = p6_schedule if p6_schedule else d7_schedule
    
    # Đảm bảo final_schedule luôn là list
    if not isinstance(final_schedule, list):
        final_schedule = []
    else:
        # Tạo một list mới để tránh reference issues
        final_schedule = list(final_schedule)
    
    # Tạo snapshot đầy đủ cho template
    snapshot = {
        "schedule": {
            "delivery_schedule": final_schedule
        }
    }
    
    # Đảm bảo có sku_lookup cho template
    from stores.store import sku_lookup
    sku_map = sku_lookup()
    
    return render_template(
        "owner_schedule.html",
        user=session["user"],
        snapshot=snapshot,
        sku_lookup=sku_map
    )

# ------------------------
# Export lịch giao
# ------------------------
@owner_bp.route("/export/schedule/<format>")
@owner_login_required
def export_schedule(format):
    from datetime import datetime
    from flask import Response
    
    # Lấy lịch giao từ P6 hoặc D7
    p6_schedule = DB.get("DSS", {}).get("P6", {}).get("delivery_schedule", [])
    d7_schedule = DB.get("D7", {}).get("delivery_schedule", [])
    
    # Đảm bảo là list
    if not isinstance(p6_schedule, list):
        p6_schedule = []
    if not isinstance(d7_schedule, list):
        d7_schedule = []
    
    final_schedule = p6_schedule if p6_schedule else d7_schedule
    
    # Đảm bảo final_schedule luôn là list
    if not isinstance(final_schedule, list):
        final_schedule = []
    else:
        final_schedule = list(final_schedule)
    
    if not final_schedule:
        flash("Không có dữ liệu để xuất", "warning")
        return redirect(url_for('owner.schedule'))
    
    # Generate filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    if format == 'excel':
        # Export to Excel
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, PatternFill
        except ImportError:
            flash("Thư viện openpyxl chưa được cài đặt", "error")
            return redirect(url_for('owner.schedule'))
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Lịch giao hàng"
        
        # Headers
        headers = ['Ngày giao', 'Đơn hàng', 'Khách hàng', 'Số lượng', 'Trạng thái', 'Ghi chú']
        ws.append(headers)
        
        # Style headers
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="667eea", end_color="667eea", fill_type="solid")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        
        # Data rows
        for s in final_schedule:
            ws.append([
                s.get('ship_date', ''),
                s.get('order_id', ''),
                s.get('customer', ''),
                len(s.get('items', [])),
                'TRỄ' if s.get('late') else 'ĐÚNG',
                s.get('note', 'auto-planned')
            ])
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 12
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 20
        
        # Save to buffer
        from io import BytesIO
        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        
        filename = f"lich_giao_{timestamp}.xlsx"
        return Response(
            buffer.getvalue(),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    elif format == 'csv':
        # Export to CSV
        import csv
        from io import StringIO
        
        buffer = StringIO()
        writer = csv.writer(buffer)
        
        # Headers
        writer.writerow(['Ngày giao', 'Đơn hàng', 'Khách hàng', 'Số lượng', 'Trạng thái', 'Ghi chú'])
        
        # Data rows
        for s in final_schedule:
            writer.writerow([
                s.get('ship_date', ''),
                s.get('order_id', ''),
                s.get('customer', ''),
                len(s.get('items', [])),
                'TRỄ' if s.get('late') else 'ĐÚNG',
                s.get('note', 'auto-planned')
            ])
        
        buffer.seek(0)
        filename = f"lich_giao_{timestamp}.csv"
        return Response(
            buffer.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    
    else:
        flash("Định dạng không hợp lệ", "error")
        return redirect(url_for('owner.schedule'))

# ------------------------
# Quản lý người dùng
# ------------------------
@owner_bp.route("/users", methods=["GET"])
@owner_login_required
def list_users():
    # Luôn ưu tiên lấy dữ liệu từ MySQL nếu available
    rows = []
    current_db = DB
    try:
        from app import DB as AppDB
        current_db = AppDB
    except Exception:
        pass

    try:
        from database_driver import DBDriver
        if isinstance(current_db, DBDriver):
            from database import db, User
            session_db = db.get_session()
            try:
                users = session_db.query(User).order_by(User.role.asc(), User.username.asc()).all()
                for user in users:
                    rows.append({
                        "username": user.username,
                        "role": user.role,
                        "created_at": user.created_at.isoformat(timespec="seconds") if user.created_at else ""
                    })
                    # Đồng bộ vào USERS dict để login sử dụng ngay
                    USERS[user.username] = {
                        "password_hash": user.password_hash,
                        "role": user.role,
                        "email": user.email or "",
                        "created_at": user.created_at.isoformat(timespec="seconds") if user.created_at else ""
                    }
            finally:
                session_db.close()
        else:
            # Fallback in-memory
            for username, user_data in USERS.items():
                rows.append({
                    "username": username,
                    "role": user_data.get("role", "customer"),
                    "created_at": user_data.get("created_at", "")
                })
    except Exception as e:
        print(f"[WARN] Cannot list users from database: {e}")
        # Fallback nếu query DB lỗi
        rows = [
            {
                "username": username,
                "role": user_data.get("role", "customer"),
                "created_at": user_data.get("created_at", "")
            }
            for username, user_data in USERS.items()
        ]

    # Sắp xếp: owner trước, sau đó customer, và theo username
    rows.sort(key=lambda x: (0 if x["role"] == "owner" else 1, x["username"]))
    return render_template("owner_users_list.html", users=rows)

@owner_bp.route("/users/new", methods=["GET", "POST"])
@owner_login_required
def create_user():
    if request.method == "POST":
        u = request.form.get("username", "").strip().lower()
        p = request.form.get("password", "")
        role = request.form.get("role", "customer")
        if not u or not p:
            flash("Thiếu username hoặc password.", "error")
            return render_template("owner_user_new.html")
        if role not in {"customer", "owner"}:
            flash("Role không hợp lệ.", "error")
            return render_template("owner_user_new.html")

        current_db = DB
        try:
            from app import DB as AppDB
            current_db = AppDB
        except Exception:
            pass

        from database_driver import DBDriver
        if isinstance(current_db, DBDriver):
            from database import db, User
            session_db = db.get_session()
            try:
                existing = session_db.query(User).filter(User.username == u).first()
                if existing:
                    flash("Tên đăng nhập đã tồn tại trong hệ thống.", "error")
                    return render_template("owner_user_new.html")
                password_hash = generate_password_hash(p)
                new_user = User(username=u, password_hash=password_hash, role=role)
                session_db.add(new_user)
                session_db.commit()
                USERS[u] = {
                    "password_hash": password_hash,
                    "role": role,
                    "email": "",
                    "created_at": datetime.now().isoformat(timespec="seconds")
                }
                if not _using_mysql():
                    try:
                        from utils.save_data import save_users
                        save_users(USERS)
                    except Exception as e:
                        print(f"[WARN] Cannot save users to file: {e}")
                flash("Tạo tài khoản thành công.", "info")
                return redirect(url_for("owner.list_users"))
            except Exception as e:
                session_db.rollback()
                print(f"[ERROR] Cannot create user in MySQL: {e}")
                flash("Không thể tạo tài khoản trên cơ sở dữ liệu.", "error")
            finally:
                session_db.close()
        else:
            ok, msg = add_user(u, p, role=role)
            flash(msg, "info" if ok else "error")
            if ok:
                try:
                    from utils.save_data import save_users
                    save_users(USERS)
                    print(f"[INFO] User {u} saved to file")
                except Exception as e:
                    print(f"[WARN] Cannot save users to file: {e}")
                return redirect(url_for("owner.list_users"))
    return render_template("owner_user_new.html")

@owner_bp.route("/users/delete", methods=["POST"])
@owner_login_required
def delete_user():
    from flask import jsonify
    from utils.save_data import save_users, save_customers

    username = request.form.get("username", "").strip().lower()
    current_user = session.get("user", {}).get("name", "")
    
    # Validation
    if not username:
        return jsonify({"success": False, "error": "Tên đăng nhập không hợp lệ"}), 400
    
    # Không cho phép xóa chính mình
    if username == current_user:
        return jsonify({"success": False, "error": "Bạn không thể xóa tài khoản của chính mình"}), 400
    
    current_db = DB
    try:
        from app import DB as AppDB
        current_db = AppDB
    except Exception:
        pass

    from database_driver import DBDriver
    user_role = None

    if isinstance(current_db, DBDriver):
        from database import db, User
        session_db = db.get_session()
        try:
            user_obj = session_db.query(User).filter(User.username == username).first()
            if not user_obj:
                return jsonify({"success": False, "error": "Tài khoản không tồn tại"}), 404
            user_role = user_obj.role
            session_db.delete(user_obj)
            session_db.commit()
            print(f"[INFO] Deleted user {username} from MySQL")
        except Exception as e:
            session_db.rollback()
            print(f"[ERROR] Cannot delete user from MySQL: {e}")
            return jsonify({"success": False, "error": "Không thể xóa tài khoản khỏi cơ sở dữ liệu"}), 500
        finally:
            session_db.close()
    else:
        if username not in USERS:
            return jsonify({"success": False, "error": "Tài khoản không tồn tại"}), 404
        user_role = USERS[username].get("role", "customer")
        del USERS[username]
        if user_role == "customer":
            customers_to_delete = []
            for cid, customer in DB.get("customers", {}).items():
                if customer.get("username") == username:
                    customers_to_delete.append(cid)
            for cid in customers_to_delete:
                del DB["customers"][cid]
                print(f"[INFO] Deleted customer {cid} (username: {username})")
            if customers_to_delete:
                try:
                    save_customers(DB.get("customers", {}))
                except Exception as e:
                    print(f"[WARN] Cannot save customers after delete: {e}")

    # Đồng bộ USERS dict khi dùng MySQL
    if username in USERS:
        del USERS[username]
    
    if not _using_mysql():
        try:
            save_users(USERS)
            print(f"[INFO] User {username} deleted successfully")
        except Exception as e:
            print(f"[WARN] Cannot save users after delete: {e}")
            return jsonify({"success": False, "error": "Không thể lưu thay đổi"}), 500
    
    return jsonify({"success": True, "message": f"Đã xóa tài khoản {username}"})

# =====================================================
# ĐƠN HÀNG: Xem & duyệt / từ chối đơn khách gửi lên
# =====================================================
@owner_bp.route("/orders")
@owner_login_required
def orders():
    current_db = _get_active_db()
    orders_source = current_db.get("D10", {})
    orders_list = []
    if isinstance(orders_source, dict):
        orders_list = list(orders_source.get("orders", []))
    elif isinstance(orders_source, list):
        orders_list = list(orders_source)

    # Chuẩn hóa trạng thái sang tiếng Việt cho template
    status_map = {
        "NEW": "NEW",
        "PENDING": "Đang xử lý",
        "APPROVED": "Đủ khả năng đáp ứng",
        "CONFIRMED": "Đã xác nhận",
        "REJECTED": "Không đủ khả năng đáp ứng",
        None: "Không rõ"
    }

    for o in orders_list:
        status_raw = o.get("status")
        if status_raw in status_map:
            o["status"] = status_map[status_raw]
 
    orders_list.sort(key=lambda x: x.get("created_at", ""), reverse=True)

    # Lấy tên sản phẩm từ catalog
    from stores.store import sku_lookup
    sku_map = sku_lookup()

    return render_template("owner_orders.html", orders=orders_list, user=session["user"], sku_lookup=sku_map)

@owner_bp.route("/orders/<oid>/<action>", methods=["POST"])
@owner_login_required
def orders_update(oid, action):
    insufficient_stock = []  # Khởi tạo biến để dùng sau
    for o in DB["D10"]["orders"]:
        if o.get("id") == oid:
            if action == "confirm":
                o["status"] = "Đủ khả năng đáp ứng"
                
                # TRỪ TỒN KHO khi duyệt đơn
                inv = DB.get("D3", {}).get("inventory_realtime", {})
                lines = o.get("lines", [])
                
                insufficient_stock = []
                for line in lines:
                    sku = line.get("sku")
                    qty = line.get("qty", 0)
                    current_stock = inv.get(sku, 0)
                    
                    if current_stock >= qty:
                        # Trừ tồn kho
                        inv[sku] = current_stock - qty
                    else:
                        insufficient_stock.append(f"{sku}: cần {qty}, còn {current_stock}")
                
                if insufficient_stock:
                    flash(f"Cảnh báo: Thiếu tồn kho cho một số mặt hàng! {', '.join(insufficient_stock)}", "warning")
                
                # Cập nhật lại D3
                DB.setdefault("D3", {})["inventory_realtime"] = inv
                
                # Lưu inventory vào MySQL nếu đang dùng MySQL
                try:
                    # Kiểm tra xem DB có phải là DBDriver (MySQL) không
                    from database_driver import DBDriver
                    if isinstance(DB, DBDriver):
                        DB.save_inventory(inv)
                        DB.save_order(o)  # Cập nhật order status
                        print(f"[INFO] ✅ Inventory and order {oid} saved to MySQL")
                    else:
                        print(f"[INFO] Using in-memory DB, data not saved to MySQL")
                except Exception as e:
                    import traceback
                    print(f"[ERROR] Cannot save to MySQL: {e}")
                    traceback.print_exc()
                
                # Tự động tạo lịch giao cho đơn hàng vừa duyệt
                try:
                    from services.scheduler import plan_delivery_for_order
                    from utils.save_data import save_delivery_schedule
                    from datetime import date
                    
                    # Kiểm tra xem đơn đã có trong lịch giao chưa (tránh duplicate)
                    d7_schedule = DB.get("D7", {}).get("delivery_schedule", [])
                    existing_schedule = [s for s in d7_schedule if str(s.get("order_id", "")) == str(oid)]
                    
                    if not existing_schedule:
                        # Tạo lịch giao mới
                        ship_date, late = plan_delivery_for_order(o)
                        print(f"[INFO] Đã tạo lịch giao cho đơn #{oid}: {ship_date}, late={late}")
                        
                        # Đảm bảo schedule entry có đầy đủ thông tin (items từ lines và order_status)
                        d7_schedule = DB.get("D7", {}).get("delivery_schedule", [])
                        for s in d7_schedule:
                            if str(s.get("order_id", "")) == str(oid):
                                # Đảm bảo có items từ order lines
                                if not s.get("items") and o.get("lines"):
                                    s["items"] = o.get("lines", [])
                                # Đảm bảo có customer
                                if not s.get("customer"):
                                    s["customer"] = o.get("customer", "")
                                # Cập nhật order_status từ order để template hiển thị đúng
                                s["order_status"] = o.get("status", "")
                                s["status_approved"] = True  # Đánh dấu đã duyệt
                                break
                    else:
                        # Đơn đã có trong schedule, cập nhật order_status
                        print(f"[INFO] Đơn #{oid} đã có trong lịch giao, cập nhật trạng thái")
                        for s in d7_schedule:
                            if str(s.get("order_id", "")) == str(oid):
                                s["order_status"] = o.get("status", "")
                                s["status_approved"] = True  # Đánh dấu đã duyệt
                                break
                    
                    # Lưu delivery schedule ngay sau khi tạo
                    d7_data = DB.get("D7", {})
                    if "delivery_schedule" in d7_data:
                        try:
                            if not _using_mysql():
                                from utils.save_data import save_delivery_schedule
                                save_delivery_schedule(d7_data)
                            print(f"[INFO] Đã lưu delivery schedule vào file")
                        except Exception as save_err:
                            print(f"[WARN] Không thể lưu delivery schedule: {save_err}")
                except Exception as e:
                    print(f"[WARN] Không thể tạo lịch giao cho đơn #{oid}: {e}")
                    import traceback
                    traceback.print_exc()
                
                # Tạo thông báo cho customer
                from stores.store import add_notification_to_customer
                customer_name = o.get("customer", "")
                add_notification_to_customer(
                    customer_username=customer_name,
                    title=f"Đơn hàng #{oid} đã được duyệt",
                    body=f"Đơn hàng #{oid} của bạn đã được duyệt và sẽ được giao hàng sớm nhất.",
                    order_id=oid,
                    notif_type="order_approved"
                )
                
                flash(f"Đã duyệt đơn #{oid}. Tồn kho đã được cập nhật. Đơn đã được thêm vào lịch giao.", "success")
                
                # Lưu orders vào file để đảm bảo persist
                if not _using_mysql():
                    try:
                        from utils.save_data import save_orders
                        save_orders(DB.get("D10", {}).get("orders", []))
                    except Exception as e:
                        print(f"[WARN] Không thể lưu orders: {e}")
                
            elif action == "reject":
                o["status"] = "Không đủ khả năng đáp ứng"
                
                # Lưu order vào MySQL nếu đang dùng MySQL
                try:
                    # Kiểm tra xem DB có phải là DBDriver (MySQL) không
                    from database_driver import DBDriver
                    if isinstance(DB, DBDriver):
                        DB.save_order(o)  # Cập nhật order status
                        print(f"[INFO] ✅ Order {oid} rejected and saved to MySQL")
                    else:
                        print(f"[INFO] Using in-memory DB, order not saved to MySQL")
                except Exception as e:
                    import traceback
                    print(f"[ERROR] Cannot save order to MySQL: {e}")
                    traceback.print_exc()
                
                # Lấy lý do từ chối
                reject_reason = request.form.get("reject_reason", "")
                if reject_reason == "OTHER":
                    # Lấy lý do tùy chỉnh
                    custom_reason = request.form.get("custom_reason", "")
                    if custom_reason.strip():
                        o["reject_reason"] = custom_reason.strip()
                    else:
                        o["reject_reason"] = "Lý do khác"
                else:
                    o["reject_reason"] = reject_reason
                
                # Thêm hoặc cập nhật đơn vào delivery_schedule với trạng thái "bị từ chối"
                try:
                    from datetime import date
                    from utils.save_data import save_delivery_schedule
                    
                    d7_schedule = DB.get("D7", {}).get("delivery_schedule", [])
                    if not isinstance(d7_schedule, list):
                        d7_schedule = []
                    
                    # Kiểm tra xem đơn đã có trong schedule chưa
                    schedule_entry = None
                    schedule_index = -1
                    for idx, s in enumerate(d7_schedule):
                        order_id_in_sched = str(s.get("order_id", "") or s.get("id", "")).replace("SCH-", "")
                        if order_id_in_sched == str(oid):
                            schedule_entry = s
                            schedule_index = idx
                            break
                    
                    if schedule_entry:
                        # Cập nhật entry hiện có: đánh dấu là bị từ chối nhưng giữ nguyên ship_date
                        schedule_entry["rejected"] = True
                        schedule_entry["status"] = "rejected"
                        schedule_entry["reject_reason"] = o.get("reject_reason", "Không xác định")
                        schedule_entry["note"] = f"Đơn bị từ chối: {o.get('reject_reason', 'Không xác định')}"
                        # Giữ nguyên ship_date (không xóa)
                        # Nếu chưa có ship_date, tạo một ngày giao dự kiến dựa trên window của order
                        if not schedule_entry.get("ship_date"):
                            from datetime import timedelta
                            today = date.today()
                            window = o.get("window", {})
                            wmin = int(window.get("min", 0)) if window else 0
                            ship_date = (today + timedelta(days=wmin)).isoformat() if wmin > 0 else today.isoformat()
                            schedule_entry["ship_date"] = ship_date
                    else:
                        # Thêm entry mới với trạng thái bị từ chối nhưng vẫn có ngày giao
                        from datetime import timedelta
                        today = date.today()
                        # Tạo ngày giao dựa trên window của order
                        window = o.get("window", {})
                        wmin = int(window.get("min", 0)) if window else 0
                        ship_date = (today + timedelta(days=wmin)).isoformat() if wmin > 0 else today.isoformat()
                        
                        new_entry = {
                            "id": f"SCH-{oid}",
                            "order_id": oid,
                            "customer": o.get("customer", ""),
                            "ship_date": ship_date,  # Vẫn có ngày giao
                            "items": o.get("lines", []),
                            "note": f"Đơn bị từ chối: {o.get('reject_reason', 'Không xác định')}",
                            "late": False,
                            "rejected": True,
                            "status": "rejected",
                            "reject_reason": o.get("reject_reason", "Không xác định")
                        }
                        d7_schedule.append(new_entry)
                    
                    DB.setdefault("D7", {})["delivery_schedule"] = d7_schedule
                    
                    # Cũng cập nhật trong DSS.P6 nếu có
                    p6_data = DB.get("DSS", {}).get("P6", {})
                    if isinstance(p6_data, dict):
                        p6_schedule = p6_data.get("delivery_schedule", [])
                        if isinstance(p6_schedule, list):
                            # Cập nhật hoặc thêm vào P6 schedule
                            p6_found = False
                            for idx, s in enumerate(p6_schedule):
                                order_id_in_p6 = str(s.get("order_id", "") or s.get("id", "")).replace("SCH-", "")
                                if order_id_in_p6 == str(oid):
                                    s["rejected"] = True
                                    s["status"] = "rejected"
                                    s["reject_reason"] = o.get("reject_reason", "Không xác định")
                                    # Giữ nguyên ship_date, chỉ tạo mới nếu chưa có
                                    if not s.get("ship_date"):
                                        from datetime import timedelta
                                        window = o.get("window", {})
                                        wmin = int(window.get("min", 0)) if window else 0
                                        today = date.today()
                                        s["ship_date"] = (today + timedelta(days=wmin)).isoformat() if wmin > 0 else today.isoformat()
                                    p6_found = True
                                    break
                            
                            if not p6_found and d7_schedule:
                                # Tìm entry trong D7 và thêm vào P6
                                for s in d7_schedule:
                                    if str(s.get("order_id", "")) == str(oid):
                                        p6_schedule.append(dict(s))
                                        break
                            
                            DB["DSS"]["P6"]["delivery_schedule"] = p6_schedule
                    
                    # Lưu delivery schedule
                    if not _using_mysql():
                        from utils.save_data import save_delivery_schedule
                        save_delivery_schedule(DB.get("D7", {}))
                    print(f"[INFO] Đã thêm đơn #{oid} vào lịch giao với trạng thái 'Bị từ chối'")
                except Exception as e:
                    print(f"[WARN] Không thể thêm đơn vào lịch giao: {e}")
                    import traceback
                    traceback.print_exc()
                
                # Tạo thông báo cho customer
                from stores.store import add_notification_to_customer
                customer_name = o.get("customer", "")
                reject_reason_msg = o.get("reject_reason", "Không xác định")
                add_notification_to_customer(
                    customer_username=customer_name,
                    title=f"Đơn hàng #{oid} đã bị từ chối",
                    body=f"Đơn hàng #{oid} của bạn đã bị từ chối. Lý do: {reject_reason_msg}",
                    order_id=oid,
                    notif_type="order_rejected"
                )
                
                flash(f"Đã từ chối đơn #{oid}. Đơn đã được thêm vào lịch giao với trạng thái 'Bị từ chối'. Lý do: {o.get('reject_reason', 'Không xác định')}", "warning")
                
                # Lưu orders và delivery schedule sau khi từ chối
                if not _using_mysql():
                    try:
                        from utils.save_data import save_orders, save_delivery_schedule
                        save_orders(DB.get("D10", {}).get("orders", []))
                        save_delivery_schedule(DB.get("D7", {}))
                    except Exception as e:
                        print(f"[WARN] Không thể lưu dữ liệu sau khi từ chối: {e}")
            
            break
    
    # Kiểm tra nếu là AJAX request thì trả về JSON
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
        from flask import jsonify
        # Tìm lại đơn hàng đã cập nhật
        updated_order = None
        for o in DB["D10"]["orders"]:
            if o.get("id") == oid:
                updated_order = o
                break
        
        if updated_order:
            if action == "confirm":
                message = f"Đã duyệt đơn #{oid}. Tồn kho đã được cập nhật. Đơn đã được thêm vào lịch giao."
                if insufficient_stock:
                    message = f"Đã duyệt đơn #{oid}. Cảnh báo: Thiếu tồn kho cho một số mặt hàng! {', '.join(insufficient_stock)}"
                return jsonify({
                    "success": True,
                    "message": message,
                    "order_id": oid,
                    "status": updated_order.get("status"),
                    "type": "success"
                })
            else:  # reject
                return jsonify({
                    "success": True,
                    "message": f"Đã từ chối đơn #{oid}. Đơn đã được thêm vào lịch giao với trạng thái 'Bị từ chối'. Lý do: {updated_order.get('reject_reason', 'Không xác định')}",
                    "order_id": oid,
                    "status": updated_order.get("status"),
                    "reject_reason": updated_order.get("reject_reason", ""),
                    "type": "warning"
                })
        else:
            return jsonify({
                "success": False,
                "message": "Không tìm thấy đơn hàng",
                "type": "error"
            }), 404
    
    # Nếu không phải AJAX, redirect như cũ
    return redirect(url_for("owner.orders"))


# =====================================================
# 🔔 THÔNG BÁO: Danh sách & đánh dấu đã đọc
# =====================================================
@owner_bp.route("/notifications")
@owner_login_required
def notifications():
    try:
        notifs_data = DB.get("NOTIFS", {})
        if isinstance(notifs_data, dict):
            notifs = list(notifs_data.get("owner", []))
        else:
            notifs = []
    except Exception as e:
        print(f"[ERROR] Cannot load notifications: {e}")
        import traceback
        traceback.print_exc()
        notifs = []
    
    notifs.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return render_template("owner_notifications.html", notifs=notifs, user=session["user"])

@owner_bp.route("/notifications/<nid>/read", methods=["POST"])
@owner_login_required
def notifications_read(nid):
    try:
        notifs_data = DB.get("NOTIFS", {})
        owner_notifs = notifs_data.get("owner", []) if isinstance(notifs_data, dict) else []
        
        # Cập nhật trong memory
        for n in owner_notifs:
            if n.get("id") == nid:
                n["read"] = True
                break
        
        # Nếu dùng MySQL, cập nhật trong database
        if _using_mysql():
            try:
                from database import db, Notification
                session_db = db.get_session()
                try:
                    notif = session_db.query(Notification).filter(
                        Notification.notification_id == nid
                    ).first()
                    if notif:
                        notif.read = True
                        session_db.commit()
                        print(f"[INFO] Marked notification {nid} as read in MySQL")
                finally:
                    session_db.close()
            except Exception as e:
                print(f"[WARN] Cannot update notification in MySQL: {e}")
        else:
            # Lưu notifications vào file
            from utils.save_data import save_notifications
            save_notifications(DB.get("NOTIFS", {}))
    except Exception as e:
        print(f"[ERROR] Cannot mark notification as read: {e}")
        import traceback
        traceback.print_exc()
    
    # Kiểm tra nếu là AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
        return jsonify({"success": True, "message": "Đã đánh dấu thông báo là đã đọc"})
    
    return redirect(url_for("owner.notifications"))

# 👉 THÊM HÀM NÀY NGAY BÊN DƯỚI
@owner_bp.route("/notifications/read_all", methods=["POST"])
@owner_login_required
def notifications_read_all():
    count = 0
    try:
        notifs_data = DB.get("NOTIFS", {})
        owner_notifs = notifs_data.get("owner", []) if isinstance(notifs_data, dict) else []
        
        # Cập nhật trong memory
        for n in owner_notifs:
            if not n.get("read"):
                n["read"] = True
                count += 1
        
        # Nếu dùng MySQL, cập nhật trong database
        if _using_mysql():
            try:
                from database import db, Notification
                session_db = db.get_session()
                try:
                    updated = session_db.query(Notification).filter(
                        Notification.recipient_role == "owner",
                        Notification.read == False
                    ).update({"read": True})
                    session_db.commit()
                    count = updated if updated > count else count
                    print(f"[INFO] Marked {count} notifications as read in MySQL")
                finally:
                    session_db.close()
            except Exception as e:
                print(f"[WARN] Cannot update notifications in MySQL: {e}")
        else:
            # Lưu notifications vào file
            from utils.save_data import save_notifications
            save_notifications(DB.get("NOTIFS", {}))
    except Exception as e:
        print(f"[ERROR] Cannot mark all notifications as read: {e}")
        import traceback
        traceback.print_exc()
    
    # Kiểm tra nếu là AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
        return jsonify({"success": True, "message": f"Đã đánh dấu {count} thông báo là đã đọc", "count": count})
    
    # quay về trang trước (offcanvas trên dashboard) nếu có,
    # không thì về trang danh sách thông báo
    return redirect(request.referrer or url_for("owner.notifications"))

# =====================================================
# 👥 KHÁCH HÀNG: Danh sách & chi tiết
# =====================================================
@owner_bp.route("/customers")
@owner_login_required
def customers():
    # Tìm kiếm theo id / username / họ tên / SĐT
    q = (request.args.get("q") or "").strip().lower()
    current_db = _get_active_db()
    customers_dict = current_db.get("customers", {})

    rows = []
    if isinstance(customers_dict, dict):
        rows = list(customers_dict.values())
    elif isinstance(customers_dict, list):
        rows = list(customers_dict)

    if q:
        rows = [
            c for c in rows
            if q in str(c.get("id", "")).lower()
            or q in (c.get("username", "").lower())
            or q in (c.get("full_name", "").lower())
            or q in (c.get("phone", "").lower())
        ]
    # Sắp xếp theo id tăng dần
    rows.sort(key=lambda x: int(x.get("id", 0)) if str(x.get("id", 0)).isdigit() else 0)

    return render_template("owner_customers.html", rows=rows, q=q, user=session.get("user"))

@owner_bp.route("/customers/<int:cid>")
@owner_login_required
def customer_detail(cid: int):
    current_db = _get_active_db()
    customers_dict = current_db.get("customers", {})
    c = None
    if isinstance(customers_dict, dict):
        c = customers_dict.get(cid)
    elif isinstance(customers_dict, list):
        for item in customers_dict:
            if isinstance(item, dict) and int(item.get("id", 0)) == cid:
                c = item
                break
    if not c:
        return render_template(
            "owner_customer_detail.html",
            c=None, orders=[], approved_orders=[], purchased_items=[]
        )

    uname = c.get("username")

    # Lấy tất cả đơn của KH từ D10
    orders_source = current_db.get("D10", {})
    orders_dict = orders_source.get("orders", []) if isinstance(orders_source, dict) else (orders_source or [])
    all_orders = [o for o in orders_dict if o.get("customer") == uname]
    all_orders.sort(key=lambda x: x.get("created_at", ""), reverse=True)

    # Chỉ những đơn đã phê duyệt (hỗ trợ cả status cũ và mới)
    approved_orders = [o for o in all_orders if o.get("status") in {"CONFIRMED", "Đủ khả năng đáp ứng"}]

    # Map SKU -> thông tin CATALOG (tên, đơn vị, giá)
    sku_info = {}
    for group in current_db.get("CATALOG", {}).values():
        for it in group:
            sku_info[it["sku"]] = {
                "name": it.get("name", it["sku"]),
                "unit": it.get("unit", ""),
                "price": it.get("price", 0),
            }

    # Tổng hợp hàng đã mua từ các đơn CONFIRMED
    agg = {}  # sku -> summary
    for o in approved_orders:
        created = o.get("created_at", "")
        for ln in o.get("lines", []) or []:
            sku = ln.get("sku")
            qty = int(ln.get("qty") or 0)
            if not sku or qty <= 0:
                continue
            price = ln.get("price") or sku_info.get(sku, {}).get("price", 0)

            if sku not in agg:
                agg[sku] = {
                    "sku": sku,
                    "name": sku_info.get(sku, {}).get("name", sku),
                    "unit": sku_info.get(sku, {}).get("unit", ""),
                    "qty": 0,
                    "spent": 0,
                    "orders_count": 0,
                    "last_date": created,
                }
            a = agg[sku]
            a["qty"] += qty
            a["spent"] += (price or 0) * qty
            a["orders_count"] += 1
            if created and (not a["last_date"] or created > a["last_date"]):
                a["last_date"] = created

    purchased_items = sorted(agg.values(), key=lambda x: (-x["qty"], x["sku"]))

    return render_template(
        "owner_customer_detail.html",
        c=c,
        orders=all_orders,
        approved_orders=approved_orders,
        purchased_items=purchased_items,
    )

# =====================================================
# 📦 TỒN KHO: Xem & quản lý tồn kho hiện tại
# =====================================================
@owner_bp.route("/stock-alerts")
@owner_login_required
def stock_alerts():
    inv       = DB.get("D3", {}).get("inventory_realtime", {})
    suppliers = DB.get("D4", {}).get("suppliers", {})
    
    # map sku -> tên hàng từ CATALOG
    sku2name = {}
    for grp in DB.get("CATALOG", {}).values():
        for it in grp:
            sku2name[it["sku"]] = it["name"]
    
    # Tính toán danh sách sản phẩm cảnh báo: tồn kho thấp (<30, >0) và hết hàng (==0)
    low_stock_items = []
    n_low_stock = 0
    n_out_of_stock = 0
    for sku, qty in inv.items():
        qty_int = int(qty or 0)
        if qty_int == 0:
            n_out_of_stock += 1
            low_stock_items.append({
                "sku": sku,
                "name": sku2name.get(sku, sku),
                "stock": qty_int,
                "status": "hết hàng",
                "primary_supplier": suppliers.get(sku, {}).get("primary") if isinstance(suppliers.get(sku, {}), dict) else None
            })
        elif qty_int < 30:
            n_low_stock += 1
            low_stock_items.append({
                "sku": sku,
                "name": sku2name.get(sku, sku),
                "stock": qty_int,
                "status": "tồn kho thấp",
                "primary_supplier": suppliers.get(sku, {}).get("primary") if isinstance(suppliers.get(sku, {}), dict) else None
            })
    
    # Lấy thông tin thiếu hàng từ P6 nếu có
    p6_data = DB.get("DSS", {}).get("P6", {})
    p6_shortages = []
    if isinstance(p6_data, dict):
        p6_shortages = p6_data.get("shortages", [])
        if not isinstance(p6_shortages, list):
            p6_shortages = []
    
    # Gom nhóm thiếu hàng từ P6 theo SKU để không trùng lặp với low_stock_items
    p6_shortages_by_sku = {}
    for shortage in p6_shortages:
        if isinstance(shortage, dict) and not shortage.get("ok", False):
            sku = shortage.get("sku", "")
            if sku:
                if sku not in p6_shortages_by_sku:
                    p6_shortages_by_sku[sku] = {
                        "sku": sku,
                        "name": sku2name.get(sku, sku),
                        "deficit": 0,
                        "available": 0,
                        "need": 0
                    }
                p6_shortages_by_sku[sku]["deficit"] += int(shortage.get("deficit", 0) or 0)
                p6_shortages_by_sku[sku]["available"] = max(
                    p6_shortages_by_sku[sku]["available"],
                    int(shortage.get("available", 0) or 0)
                )
                p6_shortages_by_sku[sku]["need"] += int(shortage.get("need", 0) or 0)
    
    # Hợp nhất low_stock_items và p6_shortages_by_sku (ưu tiên P6 vì có thông tin chi tiết hơn)
    all_shortages = {}
    for item in low_stock_items:
        sku = item["sku"]
        all_shortages[sku] = item
    
    # Cập nhật hoặc thêm từ P6 shortages
    for sku, shortage_info in p6_shortages_by_sku.items():
        if sku in all_shortages:
            # Cập nhật thông tin nếu có từ P6
            all_shortages[sku].update({
                "deficit": shortage_info["deficit"],
                "need": shortage_info["need"],
                "available": shortage_info["available"],
                "has_p6_data": True
            })
        else:
            # Thêm mới nếu chưa có trong low_stock_items
            all_shortages[sku] = {
                "sku": sku,
                "name": shortage_info["name"],
                "stock": shortage_info["available"],
                "status": "thiếu hàng",
                "deficit": shortage_info["deficit"],
                "need": shortage_info["need"],
                "available": shortage_info["available"],
                "has_p6_data": True
            }
    
    # Chuyển về list và sắp xếp lại
    shortage_list = list(all_shortages.values())
    shortage_list.sort(key=lambda x: (
        0 if x.get("stock", 0) == 0 else (1 if x.get("stock", 10) <= 10 else 2),
        x.get("deficit", 0),
        x.get("stock", 0)
    ))
    
    # Lấy tên sản phẩm từ catalog
    from stores.store import sku_lookup
    sku_map = sku_lookup()
    
    return render_template(
        "owner_stock_alerts.html",
        user=session["user"],
        shortages=shortage_list,
        total_shortages=len(shortage_list),
        sku_lookup=sku_map
    )

@owner_bp.route("/inventory")
@owner_login_required
def inventory():
    # Lấy DB từ app module để đảm bảo dùng MySQL nếu có
    try:
        from app import DB as AppDB
        current_db = AppDB
    except:
        current_db = DB
    
    print(f"[DEBUG] Owner inventory page - DB type: {type(current_db)}")
    
    inv = current_db.get("D3", {}).get("inventory_realtime", {})
    print(f"[DEBUG] Inventory data: {len(inv)} items")
    
    # Lấy tên sản phẩm từ catalog
    from stores.store import sku_lookup
    sku_map = sku_lookup()
    
    # Lấy tất cả products từ catalog để đảm bảo hiển thị đầy đủ
    catalog = current_db.get("CATALOG", {})
    all_skus = set()
    for category, products in catalog.items():
        for product in products:
            sku = product.get("sku")
            if sku:
                all_skus.add(sku)
    
    # Chuyển đổi thành list để dễ hiển thị - bao gồm TẤT CẢ products từ catalog
    inventory_list = []
    for sku in all_skus:
        # Lấy số lượng tồn kho (mặc định 0 nếu chưa có)
        qty = inv.get(sku, 0)
        
        # Lấy tên sản phẩm từ catalog
        product_info = sku_map.get(sku, {})
        if isinstance(product_info, dict):
            product_name = product_info.get("name", sku)
        else:
            product_name = str(sku)
        
        inventory_list.append({
            "sku": sku,
            "name": product_name,
            "qty": qty,
        })
    
    # Sắp xếp theo số lượng tồn kho (tăng dần)
    inventory_list.sort(key=lambda x: x["qty"])
    
    return render_template("owner_inventory.html", inventory=inventory_list, sku_lookup=sku_map)


@owner_bp.route("/inventory/rebalance", methods=["POST"])
@owner_login_required
def inventory_rebalance():
    """Cân bằng tồn kho theo tỉ lệ: 10% hết hàng, 30% thấp (<20), 60% bình thường (20..200)."""
    from utils.save_data import save_inventory
    import random

    # Lấy inventory từ DB (từ MySQL nếu đang dùng MySQL)
    d3 = DB.get("D3", {})
    inv = d3.get("inventory_realtime", {})
    
    # Nếu không có inventory, lấy từ catalog
    if not inv:
        from stores.store import sku_lookup
        sku_map = sku_lookup()
        inv = {sku: 0 for sku in sku_map.keys()}
    
    skus = list(inv.keys())
    if not skus:
        flash("Chưa có SKU để cân bằng tồn kho.", "warning")
        return redirect(url_for("owner.inventory"))

    random.shuffle(skus)
    n = len(skus)
    n_zero = max(0, int(round(n * 0.10)))
    n_low  = max(0, int(round(n * 0.30)))
    if n_zero + n_low > n:
        n_low = max(0, n - n_zero)

    zeros   = skus[:n_zero]
    lows    = skus[n_zero:n_zero + n_low]
    normals = skus[n_zero + n_low:]

    for s in zeros:
        inv[s] = 0
    for s in lows:
        inv[s] = random.randint(1, 19)
    for s in normals:
        inv[s] = random.randint(20, 200)

    # Lưu vào MySQL nếu đang dùng MySQL
    try:
        from database_driver import DBDriver
        if isinstance(DB, DBDriver):
            DB.save_inventory(inv)
            print(f"[INFO] ✅ Inventory rebalanced and saved to MySQL")
        else:
            save_inventory(inv)
    except Exception as e:
        import traceback
        print(f"[ERROR] Cannot save inventory: {e}")
        traceback.print_exc()
        if not _using_mysql():
            save_inventory(inv)  # Fallback to JSON

    flash(f"Đã cân bằng tồn kho cho {n} SKU (10% hết hàng, 30% thấp, 60% bình thường).", "success")
    return redirect(url_for("owner.inventory"))

