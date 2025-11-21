from __future__ import annotations
from datetime import date, datetime
from typing import Dict, Any

# =========================
# CSDL trong bộ nhớ (demo)
# =========================

DB: Dict[str, Any] = {
    # D1: Lịch sử bán hàng (Sales History)
    "D1": {"sales_history": []},
    
    # D3: Tồn kho realtime (Inventory)
    "D3": {"inventory_realtime": {
        "FF01": 40, "FF02": 35, "FF03": 50, "FF04": 20,
        "FF05": 25, "FF06": 30, "FF07": 18, "FF08": 22,
        "SF01": 40, "SF02": 15, "SF03": 28,
        "MF01": 30, "MF02": 45, "MF03": 36,
    }},
    
    # D4: Nhà cung cấp (Suppliers)
    "D4": {"suppliers": {
        "FF01": {
            "primary": {"name": "SeaDelight VN", "leadtime": 2, "cost": 150000, "reliability": 0.93},
            "alts": [{"name": "OceanFresh Co", "leadtime": 3, "cost": 146000, "reliability": 0.90}]
        },
        "FF02": {
            "primary": {"name": "AussieBeef Imports", "leadtime": 4, "cost": 140000, "reliability": 0.92},
            "alts": [{"name": "BeefHouse Co", "leadtime": 5, "cost": 136000, "reliability": 0.89}]
        },
        "FF03": {
            "primary": {"name": "Mekong Pork", "leadtime": 2, "cost": 60000, "reliability": 0.91},
            "alts": [{"name": "CP Foods", "leadtime": 2, "cost": 62000, "reliability": 0.94}]
        },
        "FF04": {
            "primary": {"name": "Highland Game VN", "leadtime": 5, "cost": 105000, "reliability": 0.88}
        },
        "FF05": {
            "primary": {"name": "Nordic Salmon", "leadtime": 5, "cost": 98000, "reliability": 0.93},
            "alts": [{"name": "OceanFresh Co", "leadtime": 4, "cost": 96000, "reliability": 0.90}]
        },
        "FF06": {"primary": {"name": "BenTre Seafood", "leadtime": 2, "cost": 95000, "reliability": 0.92}},
        "FF07": {"primary": {"name": "PhuQuoc Fishery", "leadtime": 3, "cost": 98000, "reliability": 0.91}},
        "FF08": {"primary": {"name": "AussieBeef Imports", "leadtime": 4, "cost": 90000, "reliability": 0.92}},
        "SF01": {"primary": {"name": "VinhHoan Corp", "leadtime": 2, "cost": 70000, "reliability": 0.95}},
        "SF02": {"primary": {"name": "BinhDinh Tuna", "leadtime": 3, "cost": 135000, "reliability": 0.90}},
        "SF03": {"primary": {"name": "MinhPhu Seafood", "leadtime": 3, "cost": 185000, "reliability": 0.94}},
        "MF01": {"primary": {"name": "USMeat VN", "leadtime": 5, "cost": 150000, "reliability": 0.91}},
        "MF02": {"primary": {"name": "CP Foods", "leadtime": 2, "cost": 60000, "reliability": 0.95}},
        "MF03": {"primary": {"name": "Anova Poultry", "leadtime": 3, "cost": 76000, "reliability": 0.90}},
    }},
    
    # D5, D6, D8, D9: DEPRECATED - Không dùng trong phiên bản mới
    # (Giữ lại để tương thích ngược với code cũ)
    "D5": {"forecast": {}},  # Đã thay bằng DB["DSS"]["P2"]
    "D6": {"periodic_plan": {}},  # Đã thay bằng DB["DSS"]["P4"]
    "D8": {"policies": {}},
    "D9": {"risk_scenarios": {}, "results": {}},
    
    # D7: Lịch giao hàng (Delivery Schedule)
    "D7": {"delivery_schedule": []},
    
    # D10: Đơn hàng (Orders)
    "D10": {"orders": []},

    # Customers: Danh sách khách hàng
    "customers": {},
    "_cust_seq": 0,
    
    # DSS: Kết quả các tiến trình (P2, P4, P6)
    "DSS": {},
    
    # CFG: Cấu hình hệ thống
    "CFG": {},
    
    # CATALOG: Danh mục sản phẩm (Product Catalog)
    # Tất cả đơn vị đã được chuyển thành "kg" và giá đã được điều chỉnh phù hợp
    "CATALOG": {
        "Thịt đông lạnh": [
            # Thịt bò
            {"sku": "MF01", "name": "Thịt Bò Úc Không Xương", "unit": "kg", "price": 480000,
             "brand": "AussieBeef", "image_url": "https://beefboss.vn/wp-content/uploads/2023/09/gubouckhongxuong.jpg"},
            {"sku": "MF02", "name": "Ba Chỉ Bò Úc", "unit": "kg", "price": 258000,
             "brand": "Australian Prime", "image_url": "https://thitbo.vivusea.com/upload/images/product/ba-chi-bo-uc_(1).jpg"},
            {"sku": "MF03", "name": "Thịt Bò Hà Lan Cắt Lát", "unit": "kg", "price": 370000,
             "brand": "Dutch Beef", "image_url": "https://fujimart.vn/wp-content/uploads/2023/11/Ba-chi-bo-My-cat-lat-500g.png"},
            {"sku": "MF04", "name": "Sườn Non Bò New Zealand", "unit": "kg", "price": 420000,
             "brand": "NZ Beef", "image_url": "https://bizweb.dktcdn.net/thumb/1024x1024/100/406/569/products/suon-non-bo.jpg?v=1622024405910"},
            # Thịt heo
            {"sku": "MP01", "name": "Thịt Heo Xay CP", "unit": "kg", "price": 150000,
             "brand": "CP Foods", "image_url": "https://cdn-www.vinid.net/aeca8be2-cac-mon-canh-voi-thit-heo-xay.jpg"},
            {"sku": "MP02", "name": "Sườn Heo Non CP", "unit": "kg", "price": 145000,
             "brand": "CP Foods", "image_url": "https://baf.vn/wp-content/uploads/2023/08/suon-non.png"},
            # Thịt gà
            {"sku": "MF05", "name": "Ức Gà Không Da Dabaco", "unit": "kg", "price": 125000,
             "brand": "Dabaco", "image_url": "https://thucphamsachgiatot.vn/image/cache/catalog/uc-ga-phi-le-700x700.jpg"},
            {"sku": "MF06", "name": "Cánh Gà Đông Lạnh Vissan", "unit": "kg", "price": 98000,
             "brand": "Vissan", "image_url": "https://vinafood.vn/wp-content/uploads/2021/10/Canh-ga.jpg"},
        ],
        "Cá đông lạnh": [
            {"sku": "SF01", "name": "Cá Hồi Nauy Tươi Sống", "unit": "kg", "price": 380000,
             "brand": "Atlantic Salmon", "image_url": "https://goodfood.vn/uploads/source/ca-hoi-nauy-von-giau-duong-chat-tot-cho-tim-mach-va-suc-khoe.jpg"},
            {"sku": "SF02", "name": "Cá Ngừ Đại Dương Cắt Khúc", "unit": "kg", "price": 195000,
             "brand": "Tuna Vietnam", "image_url": "https://bizweb.dktcdn.net/100/308/217/files/ca-ngu-0e531462-8cea-47b6-ac08-cefb2052d17b.jpg?v=1593677851906"},
            {"sku": "SF03", "name": "Cá Basa Phi Lê Vinh Hoàn", "unit": "kg", "price": 85000,
             "brand": "Vinh Hoàn", "image_url": "https://agifish.com.vn/media/product_img/2021/02/01/philecabasacatmieng.jpg"},
            {"sku": "SF04", "name": "Cá Thu Đông Lạnh", "unit": "kg", "price": 125000,
             "brand": "Tuna Vietnam", "image_url": "https://fozeni.com/wp-content/uploads/2022/05/Screenshot_5.png"},
        ],
        "Tôm - Sò - Ốc đông lạnh": [
            {"sku": "SF05", "name": "Tôm Sú Đông Lạnh Minh Phú", "unit": "kg", "price": 220000,
             "brand": "Minh Phú", "image_url": "https://bizweb.dktcdn.net/thumb/grande/100/406/569/articles/tom-su-dong-lanh-cac-loai.jpg?v=1648546745587"},
            {"sku": "SF06", "name": "Tôm Hùm Alaska", "unit": "kg", "price": 450000,
             "brand": "Alaska Seafood", "image_url": "https://tomhumviet.com/wp-content/uploads/2023/11/16.jpg"},
            {"sku": "SF07", "name": "Còi Sò Nhật Bản", "unit": "kg", "price": 189000,
             "brand": "Japanese Scallop", "image_url": "https://haisanxanh.com/uploads/images/coi-so-diep-nhat-ban.jpg"},
            {"sku": "SF08", "name": "Nghêu Đông Lạnh", "unit": "kg", "price": 95000,
             "brand": "Green Food", "image_url": "https://cdn.tgdd.vn/Products/Images/8400/239251/bhx/files/ngheu-lua-tran-gia-khay-200g-202106021024357850.jpg"},
            {"sku": "SF09", "name": "Tôm Tít Đông Lạnh", "unit": "kg", "price": 185000,
             "brand": "Vietnam Shrimp", "image_url": "https://tuhaisan.vn/wp-content/uploads/2020/07/thit-tom-tit.jpg"},
        ],
        "Mực - Bạch tuộc đông lạnh": [
            {"sku": "SF10", "name": "Mực Ống Đông Lạnh", "unit": "kg", "price": 165000,
             "brand": "Phú Quốc", "image_url": "https://thesakuji.com/wp-content/uploads/2020/11/muc.jpg"},
            {"sku": "SF11", "name": "Mực Nang Đông Lạnh", "unit": "kg", "price": 175000,
             "brand": "Phú Quốc", "image_url": "https://product.hstatic.net/200000051334/product/m_c_nang_grande_96507cfc443242dbba062de9c8730af3_grande.png"},
            {"sku": "SF12", "name": "Bạch Tuộc Đông Lạnh", "unit": "kg", "price": 195000,
             "brand": "Phú Quốc", "image_url": "http://cdn.tgdd.vn/Files/2022/01/05/1409150/bach-tuoc-cach-che-bien-cac-mon-ngon-tu-bach-tuoc-202201050737531800.jpg"},
        ],
        "Trái cây đông lạnh": [
            {"sku": "FF01", "name": "Dâu Tây Đông Lạnh", "unit": "kg", "price": 170000,
             "brand": "McCain", "image_url": "https://images.unsplash.com/photo-1518635017498-87f514b751ba?w=400"},
            {"sku": "FF02", "name": "Việt Quất Đông Lạnh", "unit": "kg", "price": 240000,
             "brand": "Birdseye", "image_url": "https://images.unsplash.com/photo-1498557850523-fd3d118b962e?w=400"},
            {"sku": "FF03", "name": "Xoài Cắt Hạt Lựu Đông Lạnh", "unit": "kg", "price": 150000,
             "brand": "Green Giant", "image_url": "http://www.agrogreen.vn/UserUpload/Product/3cef6faa-5615-48fa-a13e-51836b68c113.jpg?height=470&Watermark="},
            {"sku": "FF04", "name": "Chuối Cắt Lát Đông Lạnh", "unit": "kg", "price": 110000,
             "brand": "Dole", "image_url": "https://images.unsplash.com/photo-1571771894821-ce9b6c11b08e?w=400"},
        ],
        "Rau củ đông lạnh": [
            {"sku": "FF05", "name": "Bông Cải Xanh Đông Lạnh", "unit": "kg", "price": 130000,
             "brand": "McCain", "image_url": "https://images.unsplash.com/photo-1584270354949-c26b0d5b4a0c?w=400"},
            {"sku": "FF06", "name": "Cà Rốt Baby Đông Lạnh", "unit": "kg", "price": 90000,
             "brand": "Green Giant", "image_url": "https://raucuquadalat.com/wp-content/uploads/2022/09/ca-rot-baby.jpg"},
            {"sku": "FF07", "name": "Đậu Que Đông Lạnh", "unit": "kg", "price": 110000,
             "brand": "Birdseye", "image_url": "https://cdn.tgdd.vn/News/1512834/11-2-800x450.jpg"},
            {"sku": "FF08", "name": "Ngô Hạt Đông Lạnh", "unit": "kg", "price": 96000,
             "brand": "Green Giant", "image_url": "https://gianongsan.org/wp-content/uploads/2021/03/gia-ngo-hat.jpg"},
        ]
    },
    
    # NOTIFS: Thông báo (Notifications)
    "NOTIFS": {"owner": []}
}

# ====================================
# Cấu hình & tiện ích dùng chung (demo)
# ====================================

CAPACITY = {"orders_per_day": 10}


def _is_mysql_db() -> bool:
    try:
        from database_driver import DBDriver
        return isinstance(DB, DBDriver)
    except Exception:
        return False


def _save_notification_mysql(
    recipient: str,
    recipient_role: str,
    notif_type: str,
    title: str,
    body: str,
    order_id: str = "",
) -> None:
    if not _is_mysql_db():
        return
    try:
        session = DB.get_session()  # type: ignore[attr-defined]
    except Exception as e:
        print(f"[WARN] Cannot get DB session for notification: {e}")
        return

    try:
        from database import Notification

        notif = Notification(
            notification_id=next_id("N"),
            recipient=recipient,
            recipient_role=recipient_role,
            type=notif_type,
            title=title,
            message=body,
            order_id=order_id,
            customer=recipient if recipient_role == "customer" else "",
            read=False,
        )
        session.add(notif)
        session.commit()
    except Exception as e:
        session.rollback()
        print(f"[WARN] Cannot save notification to MySQL: {e}")
    finally:
        try:
            session.close()
        except Exception:
            pass


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def next_id(prefix: str) -> str:
    return f"{prefix}{datetime.now():%y%m%d%H%M%S}"

def scheduled_count_on(d: date | str) -> int:
    iso = d if isinstance(d, str) else d.isoformat()
    return sum(1 for x in DB["D7"]["delivery_schedule"] if x.get("ship_date") == iso)

def add_schedule(order_id: str, customer: str, ship_date_iso: str, late: bool, note: str = "") -> None:
    DB["D7"]["delivery_schedule"].append({
        "id": f"SCH-{order_id}",
        "order_id": order_id,
        "customer": customer,
        "ship_date": ship_date_iso,
        "late": bool(late),
        "note": note or "auto-planned",
    })

def add_notification_to_owner(title: str, body: str, notif_type: str = "info") -> None:
    if _is_mysql_db():
        _save_notification_mysql("owner", "owner", notif_type, title, body)
        return

    DB.setdefault("NOTIFS", {}).setdefault("owner", []).append({
        "id": next_id("N"),
        "title": title,
        "body": body,
        "created_at": now_iso(),
        "read": False,
    })


def add_notification_to_customer(customer_username: str, title: str, body: str, order_id: str = "", notif_type: str = "order") -> None:
    """Thêm thông báo cho customer"""
    if _is_mysql_db():
        _save_notification_mysql(customer_username, "customer", notif_type, title, body, order_id)
        return

    DB.setdefault("NOTIFS", {}).setdefault("customer", {}).setdefault(customer_username, []).append({
        "id": next_id("N"),
        "type": notif_type,
        "title": title,
        "message": body,
        "order_id": order_id,
        "created_at": now_iso(),
        "read": False,
    })

def sku_lookup() -> Dict[str, Dict[str, Any]]:
    mapping = {}
    for _, items in DB.get("CATALOG", {}).items():
        for it in items:
            mapping[it["sku"]] = it
    return mapping

def next_customer_id() -> int:
    """Get next customer ID - supports both MySQL and in-memory DB"""
    try:
        from database_driver import DBDriver
        if isinstance(DB, DBDriver):
            # Nếu dùng MySQL, lấy max customer id từ database
            from database import db, Customer
            from sqlalchemy import func
            session_db = db.get_session()
            try:
                max_id = session_db.query(func.max(Customer.id)).scalar()
                if max_id is None:
                    return 1
                return int(max_id) + 1
            finally:
                session_db.close()
        else:
            # In-memory DB: dùng _cust_seq
            if "_cust_seq" not in DB:
                DB["_cust_seq"] = 0
            DB["_cust_seq"] += 1
            return DB["_cust_seq"]
    except Exception as e:
        print(f"[WARN] Error in next_customer_id: {e}")
        # Fallback: dùng _cust_seq
        if "_cust_seq" not in DB:
            DB["_cust_seq"] = 0
        DB["_cust_seq"] += 1
        return DB["_cust_seq"]

def find_customer_id_by_username(username: str) -> int | None:
    """Find customer ID by username - supports both MySQL and in-memory DB"""
    username = (username or "").strip().lower()
    
    try:
        from database_driver import DBDriver
        if isinstance(DB, DBDriver):
            # Nếu dùng MySQL, query trực tiếp
            from database import db, Customer
            from sqlalchemy import func
            session_db = db.get_session()
            try:
                customer = session_db.query(Customer).filter(
                    func.lower(Customer.username) == username
                ).first()
                if customer:
                    return int(customer.id)
            finally:
                session_db.close()
        
        # Fallback: tìm trong in-memory DB
        customers_dict = DB.get("customers", {})
        for c in customers_dict.values():
            if isinstance(c, dict):
                if (c.get("username") or "").lower() == username:
                    return c.get("id")
    except Exception as e:
        print(f"[WARN] Error in find_customer_id_by_username: {e}")
        # Fallback: tìm trong in-memory DB
        customers_dict = DB.get("customers", {})
        for c in customers_dict.values():
            if isinstance(c, dict):
                if (c.get("username") or "").lower() == username:
                    return c.get("id")
    
    return None
