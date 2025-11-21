from flask import render_template, request, redirect, url_for, session, flash, current_app, jsonify
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps
from . import customer_bp
import json

# Tài khoản nền tảng & helpers bạn đã có
from stores.users import USERS, add_user  # add_user để đăng ký tài khoản nền (role-based)
from stores.store import DB, next_customer_id, find_customer_id_by_username
from datetime import datetime
import uuid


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

# Bộ lập lịch giao hàng bạn đã dùng
from services.scheduler import plan_delivery_for_order
from services.data_sync import sync_orders_into_sales_history

# =========================================================
# Decorator bắt buộc đăng nhập KHÁCH HÀNG
# =========================================================
def customer_login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = session.get("user")
        if not user or user.get("role") != "customer":
            flash("Bạn cần đăng nhập khu vực Khách hàng.", "error")
            return redirect(url_for("customer.login"))
        return view(*args, **kwargs)
    return wrapped


# =========================================================
# ĐĂNG NHẬP
# =========================================================
@customer_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form.get("username", "").strip().lower()
        p = request.form.get("password", "")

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
            flash("Sai tên đăng nhập hoặc mật khẩu.", "error")
            return render_template("customer_login.html")
        
        # Kiểm tra password_hash hợp lệ
        password_hash = user.get("password_hash", "")
        if not password_hash or len(password_hash.strip()) == 0:
            flash("Tài khoản chưa được cấu hình đúng. Vui lòng liên hệ quản trị viên.", "error")
            return render_template("customer_login.html")
        
        try:
            from stores.users import check_password_hash_compat
            if user.get("role") == "customer" and check_password_hash_compat(password_hash, p):
                # Tìm customer id theo username
                cust_id = find_customer_id_by_username(u)
                
                # Nếu không tìm thấy và đang dùng MySQL, thử load từ MySQL trước
                if not cust_id:
                    try:
                        from database_driver import DBDriver
                        if isinstance(DB, DBDriver):
                            from database import db, Customer
                            session_db = db.get_session()
                            try:
                                customer_obj = session_db.query(Customer).filter(
                                    Customer.username == u
                                ).first()
                                if customer_obj:
                                    cust_id = customer_obj.id
                                    print(f"[INFO] Found customer {u} in MySQL with ID {cust_id}")
                            finally:
                                session_db.close()
                    except Exception as e:
                        print(f"[WARN] Cannot check customer in MySQL: {e}")
                
                # Nếu vẫn không tìm thấy, tạo customer mới (chỉ khi không dùng MySQL hoặc customer thực sự chưa tồn tại)
                if not cust_id:
                    cust_id = next_customer_id()
                    # Chỉ tạo trong in-memory DB nếu không dùng MySQL
                    try:
                        from database_driver import DBDriver
                        if not isinstance(DB, DBDriver):
                            DB.setdefault("customers", {})[cust_id] = {
                                "id": cust_id,
                                "username": u,
                                "role": "customer",
                                "created_at": datetime.now().isoformat(timespec="seconds"),
                                "full_name": "",
                                "phone": "",
                                "address_line": "",
                                "ward": "",
                                "district": "",
                                "province": "",
                                "note": "",
                            }
                    except:
                        pass

                # Lấy thông tin đầy đủ từ DB - đảm bảo đọc từ MySQL nếu có
                customers_dict = DB.get("customers", {})
                customer_data = customers_dict.get(cust_id, {})
                
                # Nếu không tìm thấy bằng cust_id, thử tìm bằng username
                if not customer_data:
                    username_lower = u.strip().lower()
                    for cid, cust in customers_dict.items():
                        if isinstance(cust, dict):
                            cust_username = (cust.get("username") or "").strip().lower()
                            if cust_username == username_lower:
                                customer_data = cust
                                cust_id = cid  # Cập nhật cust_id nếu tìm thấy
                                break
                
                # Nếu vẫn không tìm thấy, thử load trực tiếp từ MySQL
                if not customer_data:
                    try:
                        from database_driver import DBDriver
                        if isinstance(DB, DBDriver):
                            from database import db, Customer
                            session_db = db.get_session()
                            try:
                                customer_obj = session_db.query(Customer).filter(
                                    (Customer.username == u) | (Customer.id == cust_id)
                                ).first()
                                if customer_obj:
                                    customer_data = {
                                        "id": customer_obj.id,
                                        "username": customer_obj.username or u,
                                        "full_name": customer_obj.full_name or "",
                                        "phone": customer_obj.phone or "",
                                        "address_line": customer_obj.address_line or "",
                                        "ward": customer_obj.ward or "",
                                        "district": customer_obj.district or "",
                                        "province": customer_obj.province or "",
                                        "note": customer_obj.note or "",
                                    }
                                    cust_id = customer_obj.id  # Cập nhật cust_id từ MySQL
                            finally:
                                session_db.close()
                    except Exception as e:
                        print(f"[WARN] Cannot load customer from MySQL: {e}")
                
                # Tạo session với thông tin customer (đảm bảo có đầy đủ thông tin)
                session["user"] = {
                    "id": cust_id,
                    "name": u,
                    "role": "customer",
                    "username": customer_data.get("username", u) if customer_data else u,
                    "full_name": customer_data.get("full_name", "") if customer_data else "",
                    "phone": customer_data.get("phone", "") if customer_data else "",
                    "address_line": customer_data.get("address_line", "") if customer_data else "",
                    "ward": customer_data.get("ward", "") if customer_data else "",
                    "district": customer_data.get("district", "") if customer_data else "",
                    "province": customer_data.get("province", "") if customer_data else "",
                    "note": customer_data.get("note", "") if customer_data else "",
                }
                
                # Load giỏ hàng từ MySQL vào session
                try:
                    from database_driver import DBDriver
                    if isinstance(DB, DBDriver):
                        from database import db, Customer
                        session_db = db.get_session()
                        try:
                            customer_obj = session_db.query(Customer).filter(
                                (Customer.username == u) | (Customer.id == cust_id)
                            ).first()
                            if customer_obj and customer_obj.cart:
                                cart = json.loads(customer_obj.cart)
                                session["cart"] = cart
                            else:
                                session["cart"] = {}
                        finally:
                            session_db.close()
                except Exception as e:
                    print(f"[WARN] Cannot load cart from MySQL on login: {e}")
                    session["cart"] = {}
                
                return redirect(url_for("customer.dashboard"))
            else:
                # Password sai hoặc role không đúng
                if user.get("role") != "customer":
                    flash("Sai tài khoản hoặc không phải CUSTOMER.", "error")
                else:
                    flash("Sai mật khẩu.", "error")
                return render_template("customer_login.html")
        except ValueError as e:
            # Lỗi invalid hash method
            print(f"[ERROR] Invalid password hash for user {u}: {e}")
            flash("Lỗi xác thực. Vui lòng liên hệ quản trị viên.", "error")
            return render_template("customer_login.html")
        except Exception as e:
            print(f"[ERROR] Login error for user {u}: {e}")
            flash("Sai tên đăng nhập hoặc mật khẩu.", "error")
            return render_template("customer_login.html")

    return render_template("customer_login.html")


# =========================================================
# ĐĂNG KÝ
# =========================================================
@customer_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        u = request.form.get("username", "").strip().lower()
        p = request.form.get("password", "")
        c = request.form.get("confirm", "")

        if not u or not p:
            flash("Vui lòng nhập đủ tên đăng nhập và mật khẩu.", "error")
            return render_template("customer_register.html")

        if p != c:
            flash("Mật khẩu nhập lại không khớp.", "error")
            return render_template("customer_register.html")

        current_db = DB
        try:
            from app import DB as AppDB
            current_db = AppDB
        except Exception:
            pass

        try:
            from database_driver import DBDriver
            if isinstance(current_db, DBDriver):
                from database import db, User, Customer
                session_db = db.get_session()
                customer_id = None
                password_hash = generate_password_hash(p)
                try:
                    existing = session_db.query(User).filter(User.username == u).first()
                    if existing:
                        flash("Tên đăng nhập đã tồn tại.", "error")
                        return render_template("customer_register.html")

                    new_user = User(username=u, password_hash=password_hash, role="customer")
                    session_db.add(new_user)
                    session_db.flush()

                    new_customer = Customer(
                        user_id=new_user.id,
                        username=u,
                        full_name="",
                        phone="",
                        address_line="",
                        ward="",
                        district="",
                        province="",
                        note=""
                    )
                    session_db.add(new_customer)
                    session_db.flush()
                    customer_id = new_customer.id

                    session_db.commit()
                except Exception as e:
                    session_db.rollback()
                    print(f"[ERROR] Cannot register customer in MySQL: {e}")
                    flash("Không thể đăng ký tài khoản. Vui lòng thử lại sau.", "error")
                    return render_template("customer_register.html")
                finally:
                    session_db.close()

                USERS[u] = {
                    "password_hash": password_hash,
                    "role": "customer",
                    "email": "",
                    "created_at": datetime.now().isoformat(timespec="seconds")
                }

                if not _using_mysql():
                    try:
                        from utils.save_data import save_users
                        save_users(USERS)
                    except Exception as e:
                        print(f"[WARN] Cannot save users to file: {e}")

                session["user"] = {
                    "id": customer_id,
                    "name": u,
                    "role": "customer",
                    "username": u,
                    "full_name": "",
                    "phone": "",
                    "address_line": "",
                    "ward": "",
                    "district": "",
                    "province": "",
                    "note": "",
                }

                flash("Đăng ký thành công. Bạn đã được đăng nhập.", "info")
                return redirect(url_for("customer.dashboard"))
        except Exception as e:
            print(f"[WARN] MySQL registration fallback due to error: {e}")

        # Fallback: in-memory
        ok, msg = add_user(u, p, role="customer")
        if not ok:
            flash(msg, "error")
            return render_template("customer_register.html")

        try:
            from stores.users import USERS
            if not _using_mysql():
                from utils.save_data import save_users
                save_users(USERS)
                print(f"[INFO] User {u} saved to file")
        except Exception as e:
            print(f"[WARN] Cannot save users to file: {e}")

        cid = next_customer_id()
        DB.setdefault("customers", {})[cid] = {
            "id": cid,
            "username": u,
            "role": "customer",
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "full_name": "",
            "phone": "",
            "address_line": "",
            "ward": "",
            "district": "",
            "province": "",
            "note": "",
        }

        try:
            if not _using_mysql():
                from utils.save_data import save_customers
                save_customers(DB.get("customers", {}))
                print(f"[INFO] Customer {cid} saved to file")
        except Exception as e:
            print(f"[WARN] Cannot save customers: {e}")

        customer_data = DB.setdefault("customers", {}).get(cid, {})
        session["user"] = {
            "id": cid,
            "name": u,
            "role": "customer",
            "username": customer_data.get("username", u),
            "full_name": customer_data.get("full_name", ""),
            "phone": customer_data.get("phone", ""),
            "address_line": customer_data.get("address_line", ""),
            "ward": customer_data.get("ward", ""),
            "district": customer_data.get("district", ""),
            "province": customer_data.get("province", ""),
            "note": customer_data.get("note", ""),
        }
        flash("Đăng ký thành công. Bạn đã được đăng nhập.", "info")
        return redirect(url_for("customer.dashboard"))
 
    return render_template("customer_register.html")


# =========================================================
# QUÊN MẬT KHẨU
# =========================================================
@customer_bp.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    from stores.users import USERS
    
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        
        if username in USERS:
            # Tìm user và reset mật khẩu thành "password123"
            from werkzeug.security import generate_password_hash
            
            # Reset mật khẩu về mặc định
            USERS[username]["password_hash"] = generate_password_hash("password123")
            
            if not _using_mysql():
                # Lưu USERS vào file
                try:
                    from utils.save_data import save_users
                    save_users(USERS)
                    print(f"[INFO] User {username} password reset and saved to file")
                except Exception as e:
                    print(f"[WARN] Cannot save users to file: {e}")
            
            flash(f"Mật khẩu đã được reset. Vui lòng đăng nhập với mật khẩu mới: 'password123'", "info")
            return redirect(url_for("customer.login"))
        else:
            flash("Tên đăng nhập không tồn tại.", "error")
    
    return render_template("customer_forgot_password.html")


# =========================================================
# ĐỔI MẬT KHẨU
# =========================================================
@customer_bp.route("/change_password", methods=["GET", "POST"])
@customer_login_required
def change_password():
    from stores.users import USERS
    from werkzeug.security import generate_password_hash, check_password_hash
    
    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")
        
        # Kiểm tra mật khẩu mới khớp
        if new_password != confirm_password:
            flash("Mật khẩu mới không khớp.", "error")
            return render_template("customer_change_password.html")
        
        # Kiểm tra độ dài mật khẩu mới
        if len(new_password) < 6:
            flash("Mật khẩu mới phải có ít nhất 6 ký tự.", "error")
            return render_template("customer_change_password.html")
        
        # Lấy thông tin user hiện tại
        username = session.get("user", {}).get("name", "")
        
        if username in USERS:
            # Kiểm tra mật khẩu hiện tại
            if check_password_hash(USERS[username]["password_hash"], current_password):
                # Cập nhật mật khẩu mới
                USERS[username]["password_hash"] = generate_password_hash(new_password)
                
                if not _using_mysql():
                    # Lưu USERS vào file
                    try:
                        from utils.save_data import save_users
                        save_users(USERS)
                        print(f"[INFO] User {username} password changed and saved to file")
                    except Exception as e:
                        print(f"[WARN] Cannot save users to file: {e}")
                
                flash("Đổi mật khẩu thành công!", "success")
                return redirect(url_for("customer.dashboard"))
            else:
                flash("Mật khẩu hiện tại không đúng.", "error")
        else:
            flash("Không tìm thấy thông tin tài khoản.", "error")
    
    return render_template("customer_change_password.html")


# =========================================================
# ĐĂNG XUẤT
# =========================================================
@customer_bp.route("/logout")
def logout():
    if session.get("user", {}).get("role") == "customer":
        session.pop("user", None)
    return redirect(url_for("customer.login"))


# =========================================================
# DASHBOARD
# =========================================================
@customer_bp.route("/dashboard")
@customer_login_required
def dashboard():
    me = session["user"]["name"]
    # Có thể dùng username (lowercase) hoặc customer name
    me_lower = me.lower() if me else ""

    # Lịch giao của riêng tôi - đọc từ cả P6 và D7
    p6_schedule = []
    try:
        p6_data = DB.get("DSS", {}).get("P6", {})
        if isinstance(p6_data, dict):
            p6_schedule = p6_data.get("delivery_schedule", [])
        if not isinstance(p6_schedule, list):
            p6_schedule = []
    except (AttributeError, TypeError, KeyError):
        p6_schedule = []
    
    d7_schedule = []
    try:
        d7_data = DB.get("D7", {})
        if isinstance(d7_data, dict):
            d7_schedule = d7_data.get("delivery_schedule", [])
        if not isinstance(d7_schedule, list):
            d7_schedule = []
    except (AttributeError, TypeError, KeyError):
        d7_schedule = []
    
    # Gộp cả hai nguồn và loại bỏ trùng lặp theo order_id
    all_sched = []
    seen_order_ids = set()
    
    for s in p6_schedule + d7_schedule:
        order_id = s.get("order_id") or s.get("id", "").replace("SCH-", "")
        if order_id and order_id not in seen_order_ids:
            seen_order_ids.add(order_id)
            all_sched.append(s)
    
    # Filter lịch giao của customer này
    # Customer field trong schedule phải match với username của customer
    my_sched = []
    for s in all_sched:
        customer = str(s.get("customer", "")).strip()
        order_id = s.get("order_id", "")
        
        # So sánh chính xác customer name (username)
        if customer:
            # Match chính xác hoặc không phân biệt hoa thường
            if customer.lower() == me_lower or customer == me:
                my_sched.append(s)
            # Nếu không match, kiểm tra xem order có thuộc về customer này không
            elif order_id:
                # Tìm order trong DB để verify customer
                order = next((o for o in DB.get("D10", {}).get("orders", []) if o.get("id") == order_id), None)
                if order:
                    order_customer = str(order.get("customer", "")).strip()
                    if order_customer and (order_customer.lower() == me_lower or order_customer == me):
                                # Cập nhật customer field trong schedule để đồng bộ
                        # Nhưng chỉ cập nhật trong memory, không sửa file
                        temp_s = dict(s)  # Tạo copy để không sửa gốc
                        temp_s["customer"] = me
                        my_sched.append(temp_s)
    
    # Transform schedule data để template có thể xử lý
    formatted_sched = []
    for s in my_sched:
        formatted_sched.append({
            "date": s.get("ship_date", ""),
            "order_id": s.get("order_id", ""),
            "items": s.get("items", []) or s.get("lines", []),  # Hỗ trợ cả items và lines
            "note": s.get("note", ""),
            "late": s.get("late", False),
        })
    
    formatted_sched.sort(key=lambda x: x.get("date", ""))  # tăng dần theo ngày
    
    # Debug log để kiểm tra
    print(f"[DEBUG] Customer '{me}': Found {len(formatted_sched)} delivery schedules")

    # Đơn hàng của riêng tôi
    all_orders = DB.get("D10", {}).get("orders", [])
    my_orders = [o for o in all_orders if o.get("customer") == me]
    my_orders.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    total_sum = sum(o.get("total", 0) for o in my_orders)

    last = my_orders[0] if my_orders else None

    data = {
        "schedule": formatted_sched,
        "orders": my_orders,
        "total_sum": total_sum,
        "last": last,
    }
    return render_template("customer_dashboard.html", user=session["user"], data=data)


# =========================================================
# CATALOG
# =========================================================
@customer_bp.route("/catalog")
@customer_login_required
def catalog():
    catalog = DB.get("CATALOG", {})
    # Kiểm tra thông tin đầy đủ để hiển thị cảnh báo
    is_complete, missing_fields = _check_customer_info_complete()
    return render_template("customer_catalog.html", 
                         user=session["user"], 
                         catalog=catalog,
                         customer_info_complete=is_complete,
                         missing_fields=missing_fields)


# =========================================================
# CART helpers
# =========================================================
def _get_cart():
    """Lấy giỏ hàng từ session, nếu không có thì load từ MySQL"""
    cart = session.get("cart")
    if cart is None:
        # Load từ MySQL nếu có
        try:
            from database_driver import DBDriver
            if isinstance(DB, DBDriver):
                from database import db, Customer
                user = session.get("user", {})
                username = user.get("name") or user.get("username", "")
                user_id = user.get("id")
                
                session_db = db.get_session()
                try:
                    customer_obj = session_db.query(Customer).filter(
                        (Customer.username == username) | (Customer.id == user_id)
                    ).first()
                    if customer_obj:
                        # Kiểm tra xem customer có attribute cart không
                        if hasattr(customer_obj, 'cart') and customer_obj.cart:
                            cart = json.loads(customer_obj.cart)
                            print(f"[DEBUG] ✅ Cart loaded from MySQL for customer {username}: {len(cart)} items")
                        else:
                            cart = {}
                            print(f"[DEBUG] Cart is empty or column not available for customer {username}")
                    else:
                        cart = {}
                        print(f"[WARN] Customer not found: username={username}, user_id={user_id}")
                finally:
                    session_db.close()
            else:
                cart = {}
        except Exception as e:
            print(f"[WARN] Cannot load cart from MySQL: {e}")
            import traceback
            traceback.print_exc()
            cart = {}
        
        session["cart"] = cart
    
    return cart

def _save_cart_to_mysql(cart):
    """Lưu giỏ hàng vào MySQL"""
    try:
        from database_driver import DBDriver
        if isinstance(DB, DBDriver):
            from database import db, Customer
            
            user = session.get("user", {})
            username = user.get("name") or user.get("username", "")
            user_id = user.get("id")
            
            session_db = db.get_session()
            try:
                customer_obj = session_db.query(Customer).filter(
                    (Customer.username == username) | (Customer.id == user_id)
                ).first()
                if customer_obj:
                    # Kiểm tra xem customer có attribute cart không
                    if hasattr(customer_obj, 'cart'):
                        customer_obj.cart = json.dumps(cart) if cart else None
                        customer_obj.updated_at = datetime.now()
                        session_db.commit()
                        print(f"[DEBUG] ✅ Cart saved to MySQL for customer {username}")
                    else:
                        print(f"[WARN] Customer object does not have 'cart' attribute. Column may not exist in database.")
                else:
                    print(f"[WARN] Customer not found: username={username}, user_id={user_id}")
            except Exception as e:
                session_db.rollback()
                print(f"[WARN] Cannot save cart to MySQL: {e}")
                import traceback
                traceback.print_exc()
            finally:
                session_db.close()
    except Exception as e:
        print(f"[WARN] Error saving cart to MySQL: {e}")
        import traceback
        traceback.print_exc()


# =========================================================
# CART: thêm
# =========================================================
@customer_bp.route("/cart/add", methods=["POST"])
@customer_login_required
def cart_add():
    sku = request.form.get("sku", "").strip()
    try:
        qty = int(request.form.get("qty", "1"))
    except ValueError:
        qty = 1
    if qty <= 0:
        qty = 1

    cart = _get_cart()
    cart[sku] = cart.get(sku, 0) + qty
    session["cart"] = cart
    session.modified = True
    
    # Lưu vào MySQL
    _save_cart_to_mysql(cart)
    
    # Nếu là AJAX request, trả về JSON
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({"success": True, "cart_count": sum(cart.values())})
    
    flash("Đã thêm vào giỏ.", "info")
    return redirect(url_for("customer.cart"))


# =========================================================
# CART: cập nhật số lượng
# =========================================================
@customer_bp.route("/cart/update", methods=["POST"])
@customer_login_required
def cart_update():
    sku = request.form.get("sku", "").strip()
    try:
        qty = int(request.form.get("qty", "1"))
    except ValueError:
        qty = 1
    if qty <= 0:
        qty = 1
    
    cart = _get_cart()
    if sku not in cart:
        return jsonify({"success": False, "error": "Sản phẩm không có trong giỏ hàng"}), 404
    
    cart[sku] = qty
    session["cart"] = cart
    session.modified = True
    
    # Lưu vào MySQL
    _save_cart_to_mysql(cart)
    
    # Nếu là AJAX request, trả về JSON
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({
            "success": True, 
            "message": "Đã cập nhật số lượng",
            "cart_count": sum(cart.values())
        })
    
    flash("Đã cập nhật số lượng.", "info")
    return redirect(url_for("customer.cart"))


# =========================================================
# CART: xóa sản phẩm
# =========================================================
@customer_bp.route("/cart/remove", methods=["POST"])
@customer_login_required
def cart_remove():
    sku = request.form.get("sku", "").strip()
    
    if not sku:
        return jsonify({"success": False, "error": "Mã sản phẩm không hợp lệ"}), 400
    
    cart = _get_cart()
    if sku not in cart:
        return jsonify({"success": False, "error": "Sản phẩm không có trong giỏ hàng"}), 404
    
    # Xóa sản phẩm khỏi cart
    del cart[sku]
    session["cart"] = cart
    session.modified = True
    
    # Lưu vào MySQL
    _save_cart_to_mysql(cart)
    
    # Nếu là AJAX request, trả về JSON
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({
            "success": True, 
            "message": "Đã xóa sản phẩm khỏi giỏ hàng",
            "cart_count": sum(cart.values())
        })
    
    flash("Đã xóa sản phẩm khỏi giỏ hàng.", "info")
    return redirect(url_for("customer.cart"))


# =========================================================
# CART: API lấy số lượng
# =========================================================
@customer_bp.route("/cart/count")
@customer_login_required
def cart_count():
    cart = _get_cart()
    return jsonify({"count": sum(cart.values())})


# =========================================================
# Helper: Kiểm tra thông tin customer đầy đủ
# =========================================================
def _check_customer_info_complete(user_id=None, user_session=None):
    """
    Kiểm tra xem thông tin customer có đầy đủ để đặt hàng không
    Trả về (is_complete, missing_fields)
    """
    if user_id is None:
        user_session = user_session or session.get("user", {})
        user_id = user_session.get("id")
        username = user_session.get("name") or user_session.get("username", "")
    
    # Ưu tiên đọc từ session trước (vì session được cập nhật ngay khi save profile)
    customer_data = None
    user_session = user_session or session.get("user", {})
    
    # Kiểm tra xem session có đầy đủ thông tin không (ưu tiên session vì nó được cập nhật real-time)
    if user_session.get("full_name") or user_session.get("phone") or user_session.get("address_line"):
        # Tạo customer_data từ session (đây là nguồn đáng tin cậy nhất vì được cập nhật ngay khi save)
        customer_data = {
            "full_name": user_session.get("full_name", ""),
            "phone": user_session.get("phone", ""),
            "address_line": user_session.get("address_line", ""),
            "ward": user_session.get("ward", ""),
            "district": user_session.get("district", ""),
            "province": user_session.get("province", ""),
            "note": user_session.get("note", ""),
        }
    
    # Nếu session không có đủ thông tin, thử tìm trong DB
    if not customer_data:
        customers_dict = DB.get("customers", {})
        
        if user_id and user_id in customers_dict:
            customer_data = customers_dict[user_id]
        elif username:
            # Tìm customer bằng username (duyệt qua tất cả customers)
            username_lower = username.strip().lower()
            for cid, cust in customers_dict.items():
                if isinstance(cust, dict):
                    cust_username = (cust.get("username") or "").strip().lower()
                    if cust_username == username_lower:
                        customer_data = cust
                        break
    
    if not customer_data:
        return False, ["thông tin khách hàng"]
    
    # Các trường bắt buộc
    required_fields = {
        "full_name": "Họ và tên",
        "phone": "Số điện thoại",
        "address_line": "Địa chỉ"
    }
    
    missing = []
    for field, label in required_fields.items():
        value = customer_data.get(field, "").strip() if isinstance(customer_data.get(field), str) else ""
        if not value:
            missing.append(label)
    
    # Kiểm tra ít nhất một phần địa chỉ (ward, district, hoặc province)
    has_address_detail = any([
        (customer_data.get("ward", "") or "").strip(),
        (customer_data.get("district", "") or "").strip(),
        (customer_data.get("province", "") or "").strip()
    ])
    
    if missing:
        return False, missing
    
    # Kiểm tra địa chỉ chi tiết (có thể cảnh báo nhẹ)
    if not has_address_detail:
        # Không bắt buộc nhưng nên có
        pass
    
    return True, []


# =========================================================
# CART: xem / tạo đơn
# =========================================================
@customer_bp.route("/cart", methods=["GET", "POST"])
@customer_login_required
def cart():
    cart = _get_cart()

    # Map sku -> (name, price, unit)
    name_price = {}
    for group in DB.get("CATALOG", {}).values():
        for it in group:
            name_price[it["sku"]] = (it["name"], it["price"], it["unit"])

    items, total = [], 0
    inv = DB.get("D3", {}).get("inventory_realtime", {})
    for sku, qty in cart.items():
        name, price, unit = name_price.get(sku, ("N/A", 0, ""))
        amount = price * qty
        items.append({
            "sku": sku, "name": name, "unit": unit, "qty": qty,
            "price": price, "amount": amount, "stock": inv.get(sku, 0)
        })
        total += amount

    if request.method == "POST":
        if not items:
            flash("Giỏ hàng trống.", "error")
            return redirect(url_for("customer.catalog"))
        
        # Kiểm tra thông tin customer đầy đủ
        is_complete, missing_fields = _check_customer_info_complete()
        if not is_complete:
            missing_str = ", ".join(missing_fields)
            flash(
                f"Vui lòng cập nhật đầy đủ thông tin trước khi đặt hàng. Thiếu: {missing_str}. "
                f"Hãy vào <a href='{url_for('customer_profile')}' class='alert-link'>Thông tin giao hàng</a> để cập nhật.",
                "error"
            )
            return redirect(url_for("customer.cart"))

        # Khoảng thời gian giao mong muốn (tính theo ngày)
        try:
            wmin = int(request.form.get("window_min", 0))
            wmax = int(request.form.get("window_max", wmin))
            if wmin < 0:
                wmin = 0
            if wmax < wmin:
                wmax = wmin
        except ValueError:
            wmin, wmax = 0, 0

        # Tạo đơn
        order_id = uuid.uuid4().hex[:8].upper()
        order = {
            "id": order_id,
            "customer": session["user"]["name"],
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "lines": [{"sku": i["sku"], "qty": i["qty"], "price": i["price"]} for i in items],
            "total": total,
            "status": "NEW",
            "window": {"min": wmin, "max": wmax},
        }
        current_db = _get_active_db()
        # Lưu order vào DB trước (MySQL nếu có)
        order_saved = False
        try:
            from database_driver import DBDriver
            print(
                f"[DEBUG] Order {order_id}: DB type = {type(current_db)}, "
                f"is DBDriver = {isinstance(current_db, DBDriver)}"
            )
            if isinstance(current_db, DBDriver):
                current_db.save_order(order)
                order_saved = True
                print(f"[INFO] ✅ Order {order_id} saved to MySQL")
            else:
                current_db.setdefault("D10", {}).setdefault("orders", []).append(order)
                order_saved = True
                print(f"[INFO] Using in-memory DB, order {order_id} saved to in-memory")
        except Exception as e:
            import traceback
            print(f"[ERROR] Cannot save order to primary DB: {e}")
            traceback.print_exc()
            # Fallback: lưu vào in-memory DB nếu MySQL fail
            try:
                DB.setdefault("D10", {}).setdefault("orders", []).append(order)
                current_db = DB
                order_saved = True
                print(f"[WARN] Order {order_id} saved to in-memory DB as fallback")
            except Exception as e2:
                print(f"[ERROR] Cannot save order to in-memory DB either: {e2}")
                flash(f"Lỗi khi lưu đơn hàng: {e}", "error")
                return redirect(url_for("customer.cart"))
        
        if not order_saved:
            flash("Lỗi khi lưu đơn hàng. Vui lòng thử lại.", "error")
            return redirect(url_for("customer.cart"))
        
        # Tạo thông báo cho owner khi có đơn mới
        try:
            from stores.store import add_notification_to_owner
            customer_name = session.get("user", {}).get("name", "")
            customer_fullname = session.get("user", {}).get("full_name", "") or customer_name
            add_notification_to_owner(
                title=f"Đơn hàng mới #{order_id}",
                body=f"Khách hàng {customer_fullname} ({customer_name}) đã tạo đơn hàng #{order_id} với tổng giá trị {total:,} VNĐ. Vui lòng xem và xử lý."
            )
        except Exception as e:
            print(f"[WARN] Không thể tạo thông báo cho owner: {e}")

        # Đảm bảo D1.sales_history lưu lại đơn hàng vừa tạo
        try:
            sync_orders_into_sales_history(current_db, [order])
        except Exception as e:
            print(f"[WARN] sync_orders_into_sales_history failed: {e}")

        # Lập lịch giao & ghi D7
        ship_date, late = plan_delivery_for_order(order)
        
        if not _using_mysql():
            # Lưu delivery schedule vào file ngay sau khi tạo
            try:
                from utils.save_data import save_delivery_schedule
                d7_data = DB.get("D7", {})
                if "delivery_schedule" in d7_data:
                    save_delivery_schedule(d7_data)
            except Exception as e:
                print(f"[WARN] Không thể lưu delivery schedule sau khi tạo đơn: {e}")

        # Thông báo cho chủ hệ thống
        notif_id = uuid.uuid4().hex[:10]
        DB.setdefault("NOTIFS", {}).setdefault("owner", []).append({
            "id": notif_id,
            "type": "order_new",
            "order_id": order_id,
            "customer": session["user"]["name"],
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "title": f"Đơn hàng mới #{order_id}",
            "message": (
                f"Khách {session['user']['name']} vừa gửi đơn #{order_id}. "
                f"Yêu cầu giao trong {wmin}–{wmax} ngày. "
                f"Ngày giao dự kiến: {ship_date}"
                + (" (Ngoài khoảng mong muốn)" if late else "")
            ),
            "read": False
        })

        # Dọn giỏ & phản hồi
        session["cart"] = {}
        _save_cart_to_mysql({})  # Lưu giỏ hàng rỗng vào MySQL
        flash(
            f"Đã gửi đơn #{order_id}. Ngày giao dự kiến: {ship_date}"
            + (" (có thể trễ so với khoảng mong muốn)" if late else ""),
            "info"
        )
        return redirect(url_for("customer.orders"))

    # Kiểm tra thông tin đầy đủ để hiển thị cảnh báo nếu chưa có
    is_complete, missing_fields = _check_customer_info_complete()
    
    return render_template("customer_cart.html", 
                         items=items, 
                         total=total, 
                         user=session["user"],
                         customer_info_complete=is_complete,
                         missing_fields=missing_fields)


# =========================================================
# DELIVERY SCHEDULE (Lịch giao chi tiết)
# =========================================================
@customer_bp.route("/delivery-schedule")
@customer_login_required
def delivery_schedule():
    me = session["user"]["name"]
    me_lower = me.lower() if me else ""

    # Lấy lịch giao từ cả P6 và D7
    p6_schedule = []
    try:
        p6_data = DB.get("DSS", {}).get("P6", {})
        if isinstance(p6_data, dict):
            p6_schedule = p6_data.get("delivery_schedule", [])
        if not isinstance(p6_schedule, list):
            p6_schedule = []
    except (AttributeError, TypeError, KeyError):
        p6_schedule = []
    
    d7_schedule = []
    try:
        d7_data = DB.get("D7", {})
        if isinstance(d7_data, dict):
            d7_schedule = d7_data.get("delivery_schedule", [])
        if not isinstance(d7_schedule, list):
            d7_schedule = []
    except (AttributeError, TypeError, KeyError):
        d7_schedule = []
    
    # Gộp cả hai nguồn và loại bỏ trùng lặp theo order_id
    all_sched = []
    seen_order_ids = set()
    
    for s in p6_schedule + d7_schedule:
        order_id = s.get("order_id") or s.get("id", "").replace("SCH-", "")
        if order_id and order_id not in seen_order_ids:
            seen_order_ids.add(order_id)
            all_sched.append(s)
    
    # Filter lịch giao của customer này
    my_sched = []
    for s in all_sched:
        customer = str(s.get("customer", "")).strip()
        order_id = s.get("order_id", "")
        
        if customer:
            if customer.lower() == me_lower or customer == me:
                my_sched.append(s)
            elif order_id:
                order = next((o for o in DB.get("D10", {}).get("orders", []) if o.get("id") == order_id), None)
                if order:
                    order_customer = str(order.get("customer", "")).strip()
                    if order_customer and (order_customer.lower() == me_lower or order_customer == me):
                        temp_s = dict(s)
                        temp_s["customer"] = me
                        my_sched.append(temp_s)
    
    # Lấy tất cả đơn hàng của customer để match với lịch giao
    all_orders = DB.get("D10", {}).get("orders", [])
    my_orders = {o.get("id"): o for o in all_orders if o.get("customer") == me}
    
    # Lấy tên sản phẩm từ catalog
    from stores.store import sku_lookup
    sku_map = sku_lookup()
    
    # Kết hợp lịch giao với thông tin đơn hàng chi tiết
    schedule_with_orders = []
    for s in my_sched:
        order_id = s.get("order_id", "")
        order = my_orders.get(order_id)
        if order:
            # Đảm bảo items luôn là list
            items_list = s.get("items", [])
            if not isinstance(items_list, list):
                items_list = s.get("lines", [])
            if not isinstance(items_list, list):
                items_list = order.get("lines", [])
            if not isinstance(items_list, list):
                items_list = []
            
            schedule_with_orders.append({
                "schedule": s,
                "order": order,
                "ship_date": s.get("ship_date", ""),
                "late": s.get("late", False),
                "items": items_list,
                "note": s.get("note", ""),
            })
    
    # Sắp xếp theo ngày giao
    schedule_with_orders.sort(key=lambda x: x.get("ship_date", ""))
    
    return render_template(
        "customer_delivery_schedule.html",
        user=session["user"],
        schedules=schedule_with_orders,
        sku_lookup=sku_map,
        total_schedules=len(schedule_with_orders)
    )


# =========================================================
# ORDERS
# =========================================================
@customer_bp.route("/orders")
@customer_login_required
def orders():
    me = session["user"]["name"]
    username = session["user"].get("username") or me
    
    # Lấy DB từ app module để đảm bảo dùng MySQL nếu có
    try:
        from app import DB as AppDB
        current_db = AppDB
    except:
        current_db = DB
    
    # Lấy tất cả orders từ DB (từ MySQL nếu có)
    all_orders = current_db.get("D10", {}).get("orders", [])
    
    # Filter orders theo customer - match chính xác hoặc không phân biệt hoa thường
    my_orders = []
    me_lower = me.strip().lower() if me else ""
    username_lower = username.strip().lower() if username else ""
    
    for o in all_orders:
        order_customer = str(o.get("customer", "")).strip()
        order_customer_lower = order_customer.lower()
        
        # Match chính xác hoặc không phân biệt hoa thường
        if (order_customer == me or 
            order_customer_lower == me_lower or 
            order_customer_lower == username_lower):
            my_orders.append(o)
    
    my_orders.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    
    # Lấy tên sản phẩm từ catalog
    from stores.store import sku_lookup
    sku_map = sku_lookup()
    
    return render_template("customer_orders.html", orders=my_orders, user=session["user"], sku_lookup=sku_map)


# =========================================================
# NOTIFICATIONS
# =========================================================
@customer_bp.route("/notifications")
@customer_login_required
def notifications():
    """Hiển thị danh sách thông báo của customer"""
    me = session["user"]["name"]
    try:
        notifs_data = DB.get("NOTIFS", {})
        if isinstance(notifs_data, dict):
            customer_data = notifs_data.get("customer", {})
            # Nếu customer_data là dict (format cũ hoặc MySQL), lấy theo username
            if isinstance(customer_data, dict):
                customer_notifs = customer_data.get(me, [])
            # Nếu customer_data là list (format mới), filter theo recipient
            elif isinstance(customer_data, list):
                customer_notifs = [n for n in customer_data if n.get("recipient") == me]
            else:
                customer_notifs = []
        else:
            customer_notifs = []
    except Exception as e:
        print(f"[ERROR] Cannot load customer notifications: {e}")
        import traceback
        traceback.print_exc()
        customer_notifs = []
    
    # Sắp xếp theo thời gian mới nhất
    if isinstance(customer_notifs, list):
        customer_notifs.sort(key=lambda x: x.get("created_at", "") or "", reverse=True)
    
    return render_template("customer_notifications.html", notifs=customer_notifs, user=session["user"])

@customer_bp.route("/notifications/<nid>/read", methods=["POST"])
@customer_login_required
def notifications_read(nid):
    """Đánh dấu thông báo đã đọc"""
    me = session["user"]["name"]
    try:
        notifs_data = DB.get("NOTIFS", {})
        customer_data = notifs_data.get("customer", {}) if isinstance(notifs_data, dict) else {}
        
        # Lấy danh sách notifications của customer
        if isinstance(customer_data, dict):
            customer_notifs = customer_data.get(me, [])
        elif isinstance(customer_data, list):
            customer_notifs = [n for n in customer_data if n.get("recipient") == me]
        else:
            customer_notifs = []
        
        # Cập nhật trong memory
        for n in customer_notifs:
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
                        Notification.notification_id == nid,
                        Notification.recipient == me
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
            from utils.save_data import save_notifications
            save_notifications(DB.get("NOTIFS", {}))
    except Exception as e:
        print(f"[ERROR] Cannot mark notification as read: {e}")
        import traceback
        traceback.print_exc()
    
    # Kiểm tra nếu là AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
        return jsonify({"success": True, "message": "Đã đánh dấu thông báo là đã đọc"})
    
    flash("Đã đánh dấu thông báo là đã đọc", "info")
    return redirect(url_for("customer.notifications"))

@customer_bp.route("/notifications/read_all", methods=["POST"])
@customer_login_required
def notifications_read_all():
    """Đánh dấu tất cả thông báo là đã đọc"""
    me = session["user"]["name"]
    count = 0
    try:
        notifs_data = DB.get("NOTIFS", {})
        customer_data = notifs_data.get("customer", {}) if isinstance(notifs_data, dict) else {}
        
        # Lấy danh sách notifications của customer
        if isinstance(customer_data, dict):
            customer_notifs = customer_data.get(me, [])
        elif isinstance(customer_data, list):
            customer_notifs = [n for n in customer_data if n.get("recipient") == me]
        else:
            customer_notifs = []
        
        # Cập nhật trong memory
        for n in customer_notifs:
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
                        Notification.recipient == me,
                        Notification.recipient_role == "customer",
                        Notification.read == False
                    ).update({"read": True})
                    session_db.commit()
                    count = updated if updated > count else count
                    print(f"[INFO] Marked {count} customer notifications as read in MySQL")
                finally:
                    session_db.close()
            except Exception as e:
                print(f"[WARN] Cannot update notifications in MySQL: {e}")
        else:
            from utils.save_data import save_notifications
            save_notifications(DB.get("NOTIFS", {}))
    except Exception as e:
        print(f"[ERROR] Cannot mark all notifications as read: {e}")
        import traceback
        traceback.print_exc()
    
    # Kiểm tra nếu là AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
        return jsonify({"success": True, "message": f"Đã đánh dấu {count} thông báo là đã đọc", "count": count})
    
    flash("Đã đánh dấu tất cả thông báo là đã đọc", "info")
    return redirect(request.referrer or url_for("customer.notifications"))


# =========================================================
# ==============  QUÊN MẬT KHẨU (KHÁCH HÀNG)  =============
# =========================================================
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

def _ser():
    """Tạo serializer dùng SECRET_KEY của Flask."""
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'])

def _gen_reset_token(customer_id: int):
    """Tạo token reset riêng cho scope=customer."""
    return _ser().dumps({"scope": "customer", "cid": customer_id}, salt="reset-password")

def _verify_reset_token(token: str, max_age: int = 3600):
    """Giải mã token, trả về customer_id nếu hợp lệ (không thì None)."""
    try:
        data = _ser().loads(token, salt="reset-password", max_age=max_age)
        if data.get("scope") != "customer":
            return None
        return data.get("cid")
    except (BadSignature, SignatureExpired):
        return None

def _send_email(to: str, subject: str, body: str):
    """
    Gửi email (DEV demo). Khi triển khai, thay bằng mailer thật (Flask-Mail/SMTP...).
    """
    try:
        print(f"[MAIL DEV] To: {to}\nSubject: {subject}\n\n{body}\n")
        return True
    except Exception as e:
        print("MAIL ERROR:", e)
        return False

def _get_customer_by_username(u: str):
    """Tìm customer record trong DB['customers'] theo username."""
    for cid, row in DB.get("customers", {}).items():
        if (row or {}).get("username", "").lower() == u.lower():
            return row
    return None

def _update_customer_password(customer_id: int, raw_password: str):
    """
    Cập nhật mật khẩu:
    - Hash & lưu vào DB['customers'][cid]['password_hash'] (nếu bạn muốn track)
    - Đồng bộ sang USERS[username]['password_hash'] vì login đang đọc từ USERS
    """
    cust = DB.get("customers", {}).get(customer_id)
    if not cust:
        return False

    username = cust.get("username")
    if not username:
        return False

    h = generate_password_hash(raw_password)

    # Lưu (tùy chọn) vào bảng customers
    DB["customers"][customer_id]["password_hash"] = h

    # Đồng bộ vào USERS để login hoạt động
    if username in USERS:
        USERS[username]["password_hash"] = h
    else:
        USERS[username] = {
            "role": "customer",
            "password_hash": h,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
    
    if not _using_mysql():
        # Lưu USERS vào file
        try:
            from utils.save_data import save_users
            save_users(USERS)
            print(f"[INFO] User {username} password updated and saved to file")
        except Exception as e:
            print(f"[WARN] Cannot save users to file: {e}")
    
    return True


# Xóa hàm forgot_password trùng lặp này
# Chức năng đã được tích hợp ở đầu file (dòng 145)




@customer_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    """
    Đặt lại mật khẩu qua liên kết token.
    """
    cid = _verify_reset_token(token, max_age=3600)  # 1 giờ
    if not cid:
        flash("Liên kết không hợp lệ hoặc đã hết hạn.", "error")
        return redirect(url_for("customer.forgot_password"))

    if request.method == "POST":
        pw = request.form.get("password", "")
        cf = request.form.get("confirm", "")

        if len(pw) < 8:
            flash("Mật khẩu phải từ 8 ký tự.", "error")
            return redirect(request.url)

        if pw != cf:
            flash("Mật khẩu nhập lại không khớp.", "error")
            return redirect(request.url)

        ok = _update_customer_password(cid, pw)
        if not ok:
            flash("Có lỗi khi cập nhật mật khẩu. Thử lại sau.", "error")
            return redirect(request.url)

        flash("Đặt lại mật khẩu thành công. Vui lòng đăng nhập.", "info")
        return redirect(url_for("customer.login"))

    return render_template("customer_reset_password.html")
