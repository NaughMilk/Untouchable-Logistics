from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session

# Import database with fallback
# Default to in-memory database
from stores.store import DB
USE_MYSQL = False

def save_to_mysql():
    """Save current data to MySQL if available"""
    try:
        if USE_MYSQL:
            from database_driver import DB as MySQL_DB
            MySQL_DB.commit()
    except Exception as e:
        print(f"[WARN] Cannot save to MySQL: {e}")

from app_init import init_app
from processes import run_process

# Blueprints
from customer.views import customer_bp
from owner.views import owner_bp
import services.scheduler as scheduler


# ------------------ Báo cáo tổng hợp DSS (helper) ------------------
# Thêm mới: gom dữ liệu P2/P4/P6 + tồn kho + bán gần đây để render ra báo cáo
def _build_report_snapshot(current_db=None):
    # Nếu không truyền current_db, lấy từ module app (sau khi init_app đã override)
    if current_db is None:
        # Lấy DB từ app module - đã được override bởi init_app nếu MySQL được kết nối
        current_db = DB
        # Kiểm tra xem DB có phải là DBDriver không (MySQL)
        try:
            from database_driver import DBDriver
            if not isinstance(current_db, DBDriver):
                # Nếu không phải DBDriver, thử lấy từ app module (có thể đã được override)
                import sys
                if 'app' in sys.modules:
                    app_module = sys.modules['app']
                    if hasattr(app_module, 'DB'):
                        current_db = app_module.DB
        except:
            pass
    
    print(f"[DEBUG] Owner report - DB type: {type(current_db)}")
    
    dss = current_db.get("DSS", {}) or {}
    if not isinstance(dss, dict):
        dss = {}

    p2_data = dss.get("P2", {}) if isinstance(dss, dict) else {}
    p4_data = dss.get("P4", {}) if isinstance(dss, dict) else {}
    p6_raw = dss.get("P6", {}) if isinstance(dss, dict) else {}

    # Chuẩn hóa dữ liệu P6
    p6_schedule: list = []
    p6_meta: dict = {}
    p6_source = "P6"

    if isinstance(p6_raw, dict):
        possible_keys = ("delivery_schedule", "schedule", "items")
        for key in possible_keys:
            value = p6_raw.get(key)
            if isinstance(value, list):
                p6_schedule = value
                break
        p6_meta = {k: v for k, v in p6_raw.items() if k not in possible_keys}
    elif isinstance(p6_raw, list):
        p6_schedule = p6_raw
        p6_meta = {}
        p6_source = "P6_list"

    if not isinstance(p6_schedule, list):
        p6_schedule = []

    # Fallback: lấy từ D7 nếu P6 rỗng
    if not p6_schedule:
        d7_data = current_db.get("D7", {}) or {}
        if isinstance(d7_data, dict):
            fallback = d7_data.get("delivery_schedule") or d7_data.get("schedule") or []
            if isinstance(fallback, list) and fallback:
                p6_schedule = fallback
                p6_source = "D7"
                if "last_run" in d7_data and "last_run" not in p6_meta:
                    p6_meta["last_run"] = d7_data.get("last_run")
                if "generated_at" in d7_data and "generated_at" not in p6_meta:
                    p6_meta["generated_at"] = d7_data.get("generated_at")
        elif isinstance(d7_data, list) and d7_data:
            p6_schedule = d7_data
            p6_source = "D7_list"

    plan_rows = p4_data.get("plan_rows", []) if isinstance(p4_data, dict) else []
    
    # Đếm số SKU unique có qty > 0 trong kế hoạch nhập
    plan_skus_needing_import = set()
    for row in plan_rows:
        if isinstance(row, dict):
            qty = row.get('qty', 0)
            # Xử lý qty có thể là int, string, hoặc None
            try:
                qty_int = int(qty) if qty else 0
                if qty_int > 0:
                    sku = row.get('sku', '')
                    if sku:
                        plan_skus_needing_import.add(sku)
            except (ValueError, TypeError):
                pass
    
    # Lấy dữ liệu từ MySQL hoặc in-memory
    cfg_data = current_db.get("CFG", {}) or {}
    d3_data = current_db.get("D3", {}) or {}
    d1_data = current_db.get("D1", {}) or {}
    
    # Lấy sales history (20 dòng gần nhất)
    sales_history = d1_data.get("sales_history", [])
    if isinstance(sales_history, list):
        recent_sales = sales_history[-20:] if len(sales_history) > 20 else sales_history
    else:
        recent_sales = []
    
    # Lấy inventory
    inventory = d3_data.get("inventory_realtime", {}) or {}
    
    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "company": cfg_data.get("company_name", "Untouchable Company"),
        "address": cfg_data.get("company_address", "279 Nguyễn Tri Phương Q10"),
        "p2": p2_data if isinstance(p2_data, dict) else {},
        "p4": p4_data if isinstance(p4_data, dict) else {},
        "p6": {
            "delivery_schedule": p6_schedule,
            **p6_meta,
            "source": p6_source,
        },
        "inventory": inventory,
        "sales": recent_sales,
        "lead_time_days": cfg_data.get("lead_time_days", 2),
        "plan_skus_count": len(plan_skus_needing_import),  # Số SKU cần nhập từ P4
    }


app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = "dev-secret-change-in-production"  # đổi khi deploy

# Cấu hình session để persistent hơn
app.config['PERMANENT_SESSION_LIFETIME'] = 60 * 60 * 24 * 30  # 30 ngày
app.config['SESSION_COOKIE_SECURE'] = False  # True cho HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Bảo đảm init_app chỉ chạy một lần, kể cả khi Flask reload
if not app.config.get("APP_INITIALIZED"):
    init_app(app)
    app.config["APP_INITIALIZED"] = True


# Đăng ký blueprint
app.register_blueprint(customer_bp, url_prefix="/customer")
app.register_blueprint(owner_bp, url_prefix="/owner")


# ==== Helpers đưa vào template (tùy chọn, hữu ích cho banner/disable button) ====
@app.context_processor
def inject_helpers():
    def profile_ok(u: dict | None) -> bool:
        if not u:
            return False
        return bool(
            u.get("full_name")
            and u.get("phone")
            and u.get("address_line")
            and u.get("ward")
            and u.get("district")
            and u.get("province")
        )
    # Inject DB vào tất cả templates để có thể truy cập notifications
    return dict(profile_ok=profile_ok, DB=DB)


# ======================
# Trang vào đầu tiên (Landing)
# ======================

# Giới thiệu
@app.route("/gioi-thieu")
@app.route("/gioi-thieu.html")
def about():
    return render_template("gioi-thieu.html", active="about")


@app.route("/bieu-phi")
@app.route("/bieu-phi.html")
def pricing():
    return render_template("bieu-phi.html", active="pricing")


@app.route("/")
def landing():
    user = session.get("user")
    if user and user.get("role") == "owner":
        return redirect(url_for("owner.dashboard"))
    if user and user.get("role") == "customer":
        return redirect(url_for("customer.dashboard"))
    return render_template("landing.html", active="home")


# ========== TRANG CẬP NHẬT THÔNG TIN KHÁCH HÀNG ==========
# *Giữ nguyên theo yêu cầu: route này nằm ở app.py, endpoint = customer_profile*
@app.route("/customer/profile", methods=["GET", "POST"])
def customer_profile():
    if not session.get("user"):
        return redirect(url_for("customer.login"))

    if request.method == "POST":
        # Lấy dữ liệu từ form
        full_name    = request.form.get("full_name", "").strip()
        phone        = request.form.get("phone", "").strip()
        address_line = request.form.get("address_line", "").strip()
        ward         = request.form.get("ward", "").strip()
        district     = request.form.get("district", "").strip()
        province     = request.form.get("province", "").strip()
        note         = request.form.get("note", "").strip()

        user = session.get("user", {})
        user_id = user.get("id")

        # Lưu vào in-memory DB (dict-based)
        customer_updated = False
        try:
            DB.setdefault("customers", {})
            if user_id not in DB["customers"]:
                # Tạo customer mới nếu chưa có
                DB["customers"][user_id] = {
                    "id": user_id,
                    "username": user.get("name") or user.get("username", ""),
                    "full_name": "",
                    "phone": "",
                    "address_line": "",
                    "ward": "",
                    "district": "",
                    "province": "",
                    "note": "",
                    "created_at": datetime.now().isoformat(timespec="seconds")
                }
            
            DB["customers"][user_id].update({
                "full_name": full_name,
                "phone": phone,
                "address_line": address_line,
                "ward": ward,
                "district": district,
                "province": province,
                "note": note
            })
            customer_updated = True
        except Exception as e:
            print(f"[WARN] Error updating in-memory DB: {e}")

        # Lưu vào MySQL database nếu có kết nối
        try:
            from database import db, Customer
            session_db = db.get_session()
            try:
                # Đảm bảo user_id là integer
                user_id_int = int(user_id) if user_id else None
                if not user_id_int:
                    print("[WARN] Invalid user_id for MySQL update")
                else:
                    # Tìm customer theo id hoặc username
                    username = user.get("name") or user.get("username", "")
                    customer = session_db.query(Customer).filter(
                        (Customer.id == user_id_int) | (Customer.username == username)
                    ).first()
                    
                    if customer:
                        # Update existing customer
                        customer.full_name = full_name
                        customer.phone = phone
                        customer.address_line = address_line
                        customer.ward = ward
                        customer.district = district
                        customer.province = province
                        customer.note = note
                        customer.updated_at = datetime.now()
                        # Đảm bảo id và username đồng bộ
                        if customer.id != user_id_int:
                            customer.id = user_id_int
                        if customer.username != username:
                            customer.username = username
                        session_db.commit()
                        print(f"[INFO] Customer {user_id_int} profile updated in MySQL")
                    else:
                        # Tạo mới customer (không truyền id để MySQL tự động AUTO_INCREMENT nếu cần)
                        # Nhưng nếu muốn giữ id từ in-memory DB, vẫn có thể truyền
                        new_customer = Customer(
                            id=user_id_int,
                            username=username,
                            full_name=full_name,
                            phone=phone,
                            address_line=address_line,
                            ward=ward,
                            district=district,
                            province=province,
                            note=note,
                            created_at=datetime.now(),
                            updated_at=datetime.now()
                        )
                        session_db.add(new_customer)
                        session_db.commit()
                        print(f"[INFO] Customer {user_id_int} profile created in MySQL")
            except Exception as e:
                session_db.rollback()
                print(f"[WARN] Error updating MySQL: {e}")
            finally:
                session_db.close()
        except ImportError:
            # MySQL không được cài đặt hoặc chưa được bật
            pass
        except Exception as e:
            print(f"[WARN] MySQL connection error: {e}")

        # Đồng bộ session
        session_user = session.get("user", {})
        session_user.update({
            "full_name": full_name,
            "phone": phone,
            "address_line": address_line,
            "ward": ward,
            "district": district,
            "province": province,
            "note": note
        })
        session["user"] = session_user

        # Force save customers vào file ngay lập tức
        if customer_updated:
            try:
                from database_driver import DBDriver
                if not isinstance(DB, DBDriver):
                    from utils.save_data import save_customers
                    save_customers(DB.get("customers", {}))
                    print(f"[INFO] Customer {user_id} profile saved to file")
            except Exception as e:
                print(f"[WARN] Cannot save customer to file: {e}")

        flash("Cập nhật thông tin thành công", "info")
        return redirect(url_for("customer.dashboard"))

    # GET
    return render_template("customer_profile.html", user=session.get("user", {}))


# Lối tắt: ai gõ /owner hoặc /customer sẽ điều hướng hợp lý
@app.route("/owner")
def owner_root():
    user = session.get("user")
    if user and user.get("role") == "owner":
        return redirect(url_for("owner.dashboard"))
    return redirect(url_for("owner.login"))


@app.route("/customer")
def customer_root():
    user = session.get("user")
    if user and user.get("role") == "customer":
        return redirect(url_for("customer.dashboard"))
    return redirect(url_for("customer.login"))


# ======================
# Hệ thống DSS (P1..P10)
# ======================
@app.route("/process/<pid>", methods=["GET", "POST"])
def process(pid):
    pid = pid.upper()
    result = None

    if request.method == "POST":
        form_data = request.form.to_dict(flat=True)
        # Lấy DB từ app module để đảm bảo dùng MySQL nếu có
        try:
            from app import DB as AppDB
            current_db = AppDB
        except:
            current_db = DB
        print(f"[DEBUG] Process {pid} - DB type: {type(current_db)}")
        # Luôn trả (result, messages)
        result, messages = run_process(pid, form_data, current_db)

        # --- LƯU FORECAST P2 vào DB và flash thông báo ---
        if pid == "P2" and isinstance(result, dict):
            fc = {}
            mode = result.get("mode")
            if mode == "multi":
                for it in result.get("items", []) or []:
                    sku = it.get("sku")
                    if sku:
                        fc[sku] = {
                            "avg_per_day": float(it.get("avg_per_day") or 0.0),
                            "horizon_days": int(result.get("horizon_days") or 0),
                            "window_days": int(result.get("window_days") or 0),
                            "method": it.get("method") or "auto",
                        }
            elif mode == "single":
                sku = result.get("sku")
                if sku:
                    fc[sku] = {
                        "avg_per_day": float(result.get("avg_per_day") or 0.0),
                        "horizon_days": int(result.get("horizon_days") or 0),
                        "window_days": int(result.get("window_days") or 0),
                        "method": result.get("method") or "auto",
                    }

            if fc:
                current_db.setdefault("DSS", {}).setdefault("P2", {})["forecast"] = fc
                flash(f"Đã lưu forecast P2 cho {len(fc)} SKU.", "info")

        # Flash các message trả về từ process
        for m in (messages or []):
            flash(m, "info")
    
    # --- LƯU & COMMIT tồn kho cho P6 (nếu có) ---
    if pid == "P6" and isinstance(result, dict):
        # Lấy DB từ app module để đảm bảo dùng MySQL nếu có
        try:
            from app import DB as AppDB
            current_db = AppDB
        except:
            current_db = DB
        
        # Lưu lịch vào D7 + DSS.P6 (giữ nguyên)
        current_db.setdefault("D7", {})["delivery_schedule"] = result.get("delivery_schedule", [])
        dss_p6 = current_db.setdefault("DSS", {}).setdefault("P6", {})
        dss_p6["delivery_schedule"] = result.get("delivery_schedule", [])  # Lưu vào P6 để customer có thể đọc
        dss_p6["generated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        dss_p6["config"] = result.get("config", {})
        dss_p6["priority_board"] = result.get("priority_board", [])
 
        # Nếu đang dùng MySQL, lưu lịch giao vào database
        try:
            from database_driver import DBDriver
            if isinstance(current_db, DBDriver):
                schedule_list = result.get("delivery_schedule", []) or []
                if schedule_list:
                    current_db.save_delivery_schedule(schedule_list)
        except Exception as e:
            print(f"[WARN] Không thể lưu delivery schedule vào MySQL: {e}")

        # Lưu delivery schedule vào file (backup when not using MySQL)
        try:
            from database_driver import DBDriver
            if not isinstance(current_db, DBDriver):
                from utils.save_data import save_delivery_schedule
                save_delivery_schedule(current_db.get("D7", {}))
        except Exception as e:
            print(f"[WARN] Không thể lưu delivery schedule sau P6: {e}")

        # P6 CHỈ MÔ PHỎNG - KHÔNG TRỪ KHO
        # Tồn kho chỉ được trừ khi owner DUYỆT đơn ở trang orders
        
        # 1) Lấy snapshot tồn kho đầu kỳ để tạo "running stock" (chỉ để mô phỏng)
        real_inv = current_db.setdefault("D3", {}).setdefault("inventory_realtime", {})
        # inv_run dùng để mô phỏng dòng-chảy - KHÔNG trừ kho thật
        inv_run = {k: int(v or 0) for k, v in real_inv.items()}

        shortages = []

        for s in result.get("delivery_schedule", []):
            stock_ok   = True
            stock_flow = []   # mỗi phần tử: {sku,before,need,take,after,remain}
            # LƯU Ý: Không có consumed ở đây vì chưa trừ kho

            for ln in (s.get("items") or []):
                sku  = (ln.get("sku") or "").upper()
                need = int(ln.get("qty") or 0)
                if not sku or need <= 0:
                    continue

                before = int(inv_run.get(sku, 0) or 0)
                take   = min(need, before)
                after  = before - take
                remain = need - take

                # cập nhật "dòng-chảy" (mô phỏng) - KHÔNG trừ kho thật
                inv_run[sku] = after

                stock_flow.append({
                    "sku": sku,
                    "before": before,
                    "need": need,
                    "take": take,
                    "after": after,
                    "remain": remain,
                })

                if remain > 0:
                    stock_ok = False
                    # NCC thay thế khi không đủ
                    from services.scheduler import _rank_suppliers_for_sku
                    sup = _rank_suppliers_for_sku(current_db, sku)
                    shortages.append({
                        "order_id":  s.get("order_id"),
                        "customer":  s.get("customer"),
                        "sku":       sku,
                        "need":      need,
                        "available": before,
                        "deficit":   remain,
                        "suppliers": sup[:5],
                    })

            # Gắn thông tin để UI hiển thị
            s["stock_ok"]   = stock_ok
            s["stock_flow"] = stock_flow   # <-- DÒNG-CHẢY cho từng SKU (chỉ mô phỏng)
            # LƯU Ý: Không có consumed vì chưa trừ kho

        # Lưu thiếu hàng và lịch giao vào DSS.P6
        dss_p6["shortages"] = shortages
        result["shortages"] = shortages
        # QUAN TRỌNG: Lưu delivery_schedule vào DSS.P6 để dashboard hiển thị
        dss_p6["delivery_schedule"] = result.get("delivery_schedule", [])

        # Không flash thông báo để giao diện P6 gọn hơn


    # Prefill P6 - Tự động tính priority_board từ đơn NEW chưa được lập lịch
    if pid == "P6" and not result:
        # Lấy DB từ app module để đảm bảo dùng MySQL nếu có
        try:
            from app import DB as AppDB
            current_db = AppDB
        except:
            current_db = DB
        
        cfg = {
            "MANY_QTY":   scheduler.MANY_QTY,
            "SHORT_DAYS": scheduler.SHORT_DAYS,
            "DAILY_CAP":  scheduler.DAILY_CAP,
        }
        
        # Lấy priority_board từ DSS.P6 nếu đã có (sau khi chạy P6 trước đó)
        dss_p6 = current_db.get("DSS", {}).get("P6", {})
        saved_pb = dss_p6.get("priority_board", [])
        saved_ds = dss_p6.get("delivery_schedule", [])
        
        # Nếu chưa có priority_board, tự động tính từ đơn NEW chưa được lập lịch
        if not saved_pb:
            from services.scheduler import order_priority, _safe_lines, _stock_check_with
            
            # Helper để normalize window
            def _window_norm(w):
                w = w or {}
                wmin = int(w.get("min", 0))
                wmax = int(w.get("max", wmin + 2))
                return {"min": wmin, "max": wmax}
            
            # Lấy danh sách đơn NEW chưa có trong schedule
            existing_schedule = current_db.get("D7", {}).get("delivery_schedule", []) or saved_ds
            scheduled_order_ids = {str(s.get("order_id", "") or s.get("id", "")).replace("SCH-", "") 
                                   for s in existing_schedule}
            
            waiting_orders = [
                o for o in current_db.get("D10", {}).get("orders", [])
                if o.get("status") == "NEW" and str(o.get("id", "")) not in scheduled_order_ids
            ]
            
            # Sort theo priority
            waiting_sorted = sorted(waiting_orders, key=lambda o: order_priority(o, cfg["MANY_QTY"], cfg["SHORT_DAYS"]))
            
            # Tạo priority_board
            inv_snapshot = (current_db.get("D3", {}) or {}).get("inventory_realtime", {}) or {}
            inv_snapshot = {k: int(v or 0) for k, v in inv_snapshot.items()}
            
            pb = []
            for o in waiting_sorted:
                items = _safe_lines(o)
                ok, deficit = _stock_check_with(inv_snapshot, items, 0)
                pb.append({
                    "id": o["id"],
                    "customer": o.get("customer", ""),
                    "qty": sum(int((l.get("qty") or 0)) for l in items),
                    "window": _window_norm(o.get("window")),
                    "status": o.get("status", "NEW"),
                    "stock_ok": ok,
                    "stock_deficit": deficit,
                    "items": items,  # Thêm items để template có thể hiển thị
                })
            
            # Sort: đủ kho trước, sau đó theo thứ tự ưu tiên
            def _pb_key(row):
                o = next((ord for ord in waiting_orders if ord["id"] == row["id"]), {})
                pri = order_priority(o, cfg["MANY_QTY"], cfg["SHORT_DAYS"])
                return (not row.get("stock_ok", True), pri)
            
            pb.sort(key=_pb_key)
            saved_pb = pb
        
        result = {
            "priority_board": saved_pb,
            "delivery_schedule": saved_ds,
            "config": cfg
        }

    # Lấy DB từ app module để đảm bảo dùng MySQL nếu có (cho template)
    # Nhưng không truyền DBDriver vào template vì không thể serialize JSON
    # Tạo một dict thông thường với dữ liệu cần thiết từ MySQL
    try:
        from app import DB as AppDB
        from database_driver import DBDriver
        if isinstance(AppDB, DBDriver):
            # Nếu là DBDriver, tạo một dict thông thường với dữ liệu từ MySQL
            # Template sẽ dùng db.get('D1', {}).get('sales_history', [])
            template_db = {
                "D1": AppDB.get("D1", {}),
                "D3": AppDB.get("D3", {}),
                "D10": AppDB.get("D10", {}),
                "DSS": AppDB.get("DSS", {}),
                "CFG": AppDB.get("CFG", {}),
                "CATALOG": AppDB.get("CATALOG", {}),
            }
        else:
            template_db = AppDB
    except:
        template_db = DB
    
    return render_template(
        "process.html",
        pid=pid,
        result=result,
        db=template_db,
        today_str=datetime.now().strftime("%Y-%m-%d"),
    )


# ======================
# Các trang khác
# ======================
@app.route("/datastore")
def datastore():
    return render_template("datastore.html", db=DB)


@app.route("/report")
def report():
    snapshot = {
        "forecast": DB["D5"],
        "plan": DB["D6"],
        "schedule": DB["D7"],
        "risk_results": DB["D9"],
        "inventory": DB["D3"],
    }
    return render_template("report.html", snapshot=snapshot)


@app.route("/health")
def health():
    return render_template("landing.html")


# ------------------ Báo cáo dành cho Owner ------------------
# Thêm mới: route /owner/report để in báo cáo P2/P4/P6
@app.route("/owner/report")
def owner_report():
    # Lấy DB từ app module để đảm bảo dùng MySQL nếu có
    # init_app() đã override DB trong module app nếu MySQL được kết nối
    import sys
    from database_driver import DBDriver
    
    app_module = sys.modules[__name__]  # Lấy module app (chính file này)
    
    # Kiểm tra trực tiếp xem MySQL có được kết nối không
    mysql_connected = False
    try:
        from database import db
        # Kiểm tra xem db.engine có tồn tại không (MySQL đã được kết nối)
        if hasattr(db, 'engine') and db.engine is not None:
            mysql_connected = True
    except:
        pass
    
    # Nếu MySQL được kết nối, dùng DBDriver
    if mysql_connected:
        try:
            from database_driver import DB as MySQL_DB
            current_db = MySQL_DB
        except Exception as e:
            print(f"[WARN] Cannot import MySQL DB: {e}, falling back to in-memory")
            current_db = DB
    else:
        # Nếu không dùng MySQL, lấy từ module app (có thể đã được override)
        current_db = getattr(app_module, 'DB', None)
        if current_db is None or not isinstance(current_db, DBDriver):
            # Nếu không phải DBDriver, dùng DB từ stores.store
            current_db = DB
    
    print(f"[DEBUG] Owner report - MySQL connected: {mysql_connected}, DB type: {type(current_db)}, is DBDriver: {isinstance(current_db, DBDriver)}")
    
    s = _build_report_snapshot(current_db=current_db)
    return render_template("owner_report.html", s=s)




# Luôn đặt app.run CUỐI FILE để mọi route ở trên được đăng ký
if __name__ == "__main__":
    app.run(debug=True)
