"""
Utility functions to save data to persistent storage
"""
import json
import os
from datetime import datetime

DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

def save_orders(orders):
    """Save orders to JSON file"""
    try:
        with open(f"{DATA_DIR}/orders.json", "w", encoding="utf-8") as f:
            json.dump(orders, f, default=str, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WARN] Cannot save orders: {e}")

def load_orders():
    """Load orders from JSON file"""
    try:
        with open(f"{DATA_DIR}/orders.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except Exception as e:
        print(f"[WARN] Cannot load orders: {e}")
        return []

def save_inventory(inventory):
    """Save inventory to JSON file"""
    try:
        with open(f"{DATA_DIR}/inventory.json", "w", encoding="utf-8") as f:
            json.dump(inventory, f, default=str, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WARN] Cannot save inventory: {e}")

def load_inventory():
    """Load inventory from JSON file"""
    try:
        with open(f"{DATA_DIR}/inventory.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except Exception as e:
        print(f"[WARN] Cannot load inventory: {e}")
        return {}

def save_sales(sales_data):
    """Save sales history to JSON file"""
    try:
        with open(f"{DATA_DIR}/sales.json", "w", encoding="utf-8") as f:
            json.dump(sales_data, f, default=str, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WARN] Cannot save sales data: {e}")

def load_sales():
    """Load sales history from JSON file"""
    try:
        with open(f"{DATA_DIR}/sales.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except Exception as e:
        print(f"[WARN] Cannot load sales data: {e}")
        return []

def save_dss(dss_data):
    """Save DSS data to JSON file"""
    try:
        with open(f"{DATA_DIR}/dss.json", "w", encoding="utf-8") as f:
            json.dump(dss_data, f, default=str, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WARN] Cannot save DSS data: {e}")

def load_dss():
    """Load DSS data from JSON file"""
    try:
        with open(f"{DATA_DIR}/dss.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except Exception as e:
        print(f"[WARN] Cannot load DSS data: {e}")
        return {}

def save_customers(customers_data):
    """Save customers dict to JSON file"""
    try:
        # Chuyển dict với key là int/string về format có thể serialize
        # customers_data là dict có key là id (int hoặc str)
        customers_list = []
        for customer_id, customer_info in customers_data.items():
            if isinstance(customer_info, dict):
                # Đảm bảo id trong dict khớp với key
                customer_dict = dict(customer_info)
                customer_dict["id"] = customer_id
                customers_list.append(customer_dict)
            else:
                # Nếu không phải dict, chuyển thành dict
                customers_list.append({"id": customer_id, "data": customer_info})
        
        with open(f"{DATA_DIR}/customers.json", "w", encoding="utf-8") as f:
            json.dump(customers_list, f, default=str, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WARN] Cannot save customers: {e}")

def load_customers():
    """Load customers dict from JSON file"""
    try:
        with open(f"{DATA_DIR}/customers.json", "r", encoding="utf-8") as f:
            customers_list = json.load(f)
        
        # Chuyển lại về dict với key là id
        customers_dict = {}
        for customer in customers_list:
            if isinstance(customer, dict) and "id" in customer:
                customer_id = customer.get("id")
                # Chuyển id về int nếu có thể
                try:
                    customer_id = int(customer_id)
                except (ValueError, TypeError):
                    pass
                # Giữ lại id trong dict để đảm bảo tính nhất quán
                # (id trong dict phải khớp với key)
                customer["id"] = customer_id
                customers_dict[customer_id] = customer
        
        return customers_dict
    except FileNotFoundError:
        return {}
    except Exception as e:
        print(f"[WARN] Cannot load customers: {e}")
        return {}

def save_users(users_data):
    """Save users dict to JSON file"""
    try:
        # users_data là dict với key là username (str)
        # Tạo copy để không ảnh hưởng đến dict gốc, và chỉ lưu các fields cần thiết
        users_to_save = {}
        for username, user_info in users_data.items():
            users_to_save[username] = {
                "password_hash": user_info.get("password_hash", ""),
                "role": user_info.get("role", "customer"),
                "created_at": user_info.get("created_at", "")
            }
        with open(f"{DATA_DIR}/users.json", "w", encoding="utf-8") as f:
            json.dump(users_to_save, f, default=str, indent=2, ensure_ascii=False)
        print(f"[OK] Saved {len(users_to_save)} users to file: {list(users_to_save.keys())}")
    except Exception as e:
        print(f"[WARN] Cannot save users: {e}")
        import traceback
        traceback.print_exc()

def load_users():
    """Load users dict from JSON file"""
    try:
        with open(f"{DATA_DIR}/users.json", "r", encoding="utf-8") as f:
            users_dict = json.load(f)
            print(f"[OK] Loaded {len(users_dict)} users from storage: {list(users_dict.keys())}")
            return users_dict
    except FileNotFoundError:
        print("[INFO] users.json not found, will use default users")
        return {}
    except Exception as e:
        print(f"[WARN] Cannot load users: {e}")
        import traceback
        traceback.print_exc()
        return {}

def save_notifications(notifications_data):
    """Save notifications to JSON file"""
    try:
        with open(f"{DATA_DIR}/notifications.json", "w", encoding="utf-8") as f:
            json.dump(notifications_data, f, default=str, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WARN] Cannot save notifications: {e}")

def load_notifications():
    """Load notifications from JSON file"""
    try:
        with open(f"{DATA_DIR}/notifications.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"owner": [], "customer": {}}
    except Exception as e:
        print(f"[WARN] Cannot load notifications: {e}")
        return {"owner": [], "customer": {}}

def save_delivery_schedule(schedule_data):
    """Save delivery schedule (D7) to JSON file"""
    try:
        with open(f"{DATA_DIR}/delivery_schedule.json", "w", encoding="utf-8") as f:
            json.dump(schedule_data, f, default=str, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WARN] Cannot save delivery schedule: {e}")

def load_delivery_schedule():
    """Load delivery schedule (D7) from JSON file"""
    try:
        with open(f"{DATA_DIR}/delivery_schedule.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except Exception as e:
        print(f"[WARN] Cannot load delivery schedule: {e}")
        return {}

def save_all(DB):
    """Save all data to files"""
    try:
        # Save orders
        if "D10" in DB and "orders" in DB["D10"]:
            save_orders(DB["D10"]["orders"])
        
        # Save inventory
        if "D3" in DB and "inventory_realtime" in DB["D3"]:
            save_inventory(DB["D3"]["inventory_realtime"])
        
        # Save sales history (D1)
        if "D1" in DB and "sales_history" in DB["D1"]:
            save_sales(DB["D1"]["sales_history"])
        
        # Save DSS
        if "DSS" in DB:
            save_dss(DB["DSS"])
        
        # Save delivery schedule (D7)
        if "D7" in DB:
            d7_data = DB["D7"]
            if isinstance(d7_data, dict) and "delivery_schedule" in d7_data:
                save_delivery_schedule(d7_data)
        
        # Save customers và customer sequence
        if "customers" in DB:
            save_customers(DB["customers"])
        
        # Save customer sequence (_cust_seq)
        if "_cust_seq" in DB:
            try:
                with open(f"{DATA_DIR}/customer_seq.json", "w", encoding="utf-8") as f:
                    json.dump({"seq": DB["_cust_seq"]}, f, indent=2)
            except Exception as e:
                print(f"[WARN] Cannot save customer sequence: {e}")
        
        # Save notifications
        if "NOTIFS" in DB:
            save_notifications(DB["NOTIFS"])
        
        # Note: USERS is saved separately via save_users() when users are modified
        
        print("[OK] Data saved to files")
    except Exception as e:
        print(f"[WARN] Cannot save data: {e}")

def load_all(DB):
    """Load all data from files"""
    try:
        # Load orders
        DB.setdefault("D10", {})["orders"] = load_orders()
        
        # Load inventory
        DB.setdefault("D3", {})["inventory_realtime"] = load_inventory()
        
        # Load delivery schedule (D7)
        delivery_schedule_data = load_delivery_schedule()
        if delivery_schedule_data:
            # Nếu là dict với key "delivery_schedule"
            if isinstance(delivery_schedule_data, dict) and "delivery_schedule" in delivery_schedule_data:
                DB.setdefault("D7", {})["delivery_schedule"] = delivery_schedule_data["delivery_schedule"]
            # Nếu là list trực tiếp
            elif isinstance(delivery_schedule_data, list):
                DB.setdefault("D7", {})["delivery_schedule"] = delivery_schedule_data
            # Nếu là dict nhưng không có key delivery_schedule, merge vào D7
            elif isinstance(delivery_schedule_data, dict):
                DB.setdefault("D7", {}).update(delivery_schedule_data)
        
        # Load sales history (D1)
        DB.setdefault("D1", {})["sales_history"] = load_sales()
        
        # Load DSS
        DB["DSS"] = load_dss()
        
        # Load customers
        loaded_customers = load_customers()
        if loaded_customers:
            DB.setdefault("customers", {}).update(loaded_customers)
            print(f"[OK] Loaded {len(loaded_customers)} customers from storage")
        
        # Load customer sequence
        try:
            with open(f"{DATA_DIR}/customer_seq.json", "r", encoding="utf-8") as f:
                seq_data = json.load(f)
                if "seq" in seq_data:
                    DB["_cust_seq"] = int(seq_data["seq"])
        except FileNotFoundError:
            # Nếu chưa có file, giữ nguyên giá trị hiện tại
            pass
        except Exception as e:
            print(f"[WARN] Cannot load customer sequence: {e}")
        
        # Load notifications
        loaded_notifs = load_notifications()
        if loaded_notifs:
            DB.setdefault("NOTIFS", {}).update(loaded_notifs)
            owner_count = len(loaded_notifs.get("owner", []))
            customer_count = sum(len(v) for v in loaded_notifs.get("customer", {}).values())
            print(f"[OK] Loaded {owner_count} owner notifications and {customer_count} customer notifications")
        
        print("[OK] Data loaded from files")
    except Exception as e:
        print(f"[WARN] Cannot load data: {e}")

