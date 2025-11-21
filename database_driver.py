"""
Database driver - Compatibility layer for existing code
Maps old dict-based DB to MySQL operations
"""
from database import db, Base
from datetime import datetime, date
from typing import Dict, Any, List, Optional
import json

from utils.status_mapper import (
    to_db_status,
    to_display_status,
    normalize_order_status_column,
)
from utils.logging_utils import safe_print

print = safe_print  # type: ignore

class DBDriver:
    """
    Compatibility layer that makes MySQL look like the old dict-based DB
    Used to migrate existing code with minimal changes
    """
    
    def __init__(self):
        self.session = None
        
    def get_session(self):
        """Get SQLAlchemy session - tạo mới cho mỗi request để tránh cache"""
        # Tạo session mới mỗi lần để đảm bảo dữ liệu luôn fresh
        # Đóng session cũ nếu có
        if self.session:
            try:
                self.session.close()
            except:
                pass
        self.session = db.get_session()
        return self.session
    
    def commit(self):
        """Commit changes"""
        if self.session:
            self.session.commit()
    
    def rollback(self):
        """Rollback changes"""
        if self.session:
            self.session.rollback()
    
    def close(self):
        """Close session"""
        if self.session:
            try:
                self.session.close()
            except:
                pass
            self.session = None
    
    # ==================================================
    # SAVE METHODS (to persist data to MySQL)
    # ==================================================
    
    def save_order(self, order_data: Dict[str, Any]):
        """Save order to MySQL"""
        # Tạo fresh session để đảm bảo commit đúng cách
        fresh_session = db.get_session()
        try:
            from database import Order, OrderLine
            from datetime import datetime
            
            order_id = order_data.get("id")
            print(f"[DEBUG] Saving order {order_id} to MySQL...")
            
            # Check if order exists
            existing = fresh_session.query(Order).filter(Order.order_id == order_id).first()
            
            status_db = to_db_status(order_data.get("status"))

            if existing:
                # Update existing order
                existing.customer = order_data.get("customer", "")
                existing.total = float(order_data.get("total", 0))
                existing.status = status_db
                window = order_data.get("window", {})
                existing.window_min = window.get("min", 0) if isinstance(window, dict) else 0
                existing.window_max = window.get("max", 0) if isinstance(window, dict) else 0
                existing.updated_at = datetime.now()
                print(f"[DEBUG] Updating existing order {order_id}")
            else:
                # Create new order
                new_order = Order(
                    order_id=order_id,
                    customer=order_data.get("customer", ""),
                    total=float(order_data.get("total", 0)),
                    status=status_db,
                    window_min=order_data.get("window", {}).get("min", 0) if isinstance(order_data.get("window"), dict) else 0,
                    window_max=order_data.get("window", {}).get("max", 0) if isinstance(order_data.get("window"), dict) else 0,
                    created_at=datetime.fromisoformat(order_data.get("created_at", datetime.now().isoformat())) if isinstance(order_data.get("created_at"), str) else datetime.now()
                )
                fresh_session.add(new_order)
                print(f"[DEBUG] Creating new order {order_id}")
            
            # Update order lines
            lines = order_data.get("lines", [])
            # Delete old lines
            deleted = fresh_session.query(OrderLine).filter(OrderLine.order_id == order_id).delete()
            print(f"[DEBUG] Deleted {deleted} old order lines")
            # Add new lines
            for line in lines:
                order_line = OrderLine(
                    order_id=order_id,
                    sku=line.get("sku"),
                    qty=int(line.get("qty", 0)),
                    price=float(line.get("price", 0))
                )
                fresh_session.add(order_line)
            
            fresh_session.commit()
            print(f"[DEBUG] ✅ Order {order_id} committed to MySQL")
        except Exception as e:
            fresh_session.rollback()
            import traceback
            print(f"[ERROR] Error saving order to MySQL: {e}")
            traceback.print_exc()
            raise
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def save_inventory(self, inventory_dict: Dict[str, int]):
        """Save inventory to MySQL"""
        session = self.get_session()
        try:
            from database import Inventory
            from datetime import datetime
            
            print(f"[DEBUG] Saving inventory to MySQL ({len(inventory_dict)} items)...")
            
            updated_count = 0
            created_count = 0
            
            for sku, quantity in inventory_dict.items():
                inv = session.query(Inventory).filter(Inventory.sku == sku).first()
                if inv:
                    inv.quantity = int(quantity)
                    inv.last_updated = datetime.now()
                    updated_count += 1
                else:
                    # Create new inventory record
                    new_inv = Inventory(
                        sku=sku,
                        quantity=int(quantity),
                        on_order=0,
                        safety_stock=0
                    )
                    session.add(new_inv)
                    created_count += 1
            
            session.commit()
            print(f"[DEBUG] ✅ Inventory committed: {updated_count} updated, {created_count} created")
        except Exception as e:
            session.rollback()
            import traceback
            print(f"[ERROR] Error saving inventory to MySQL: {e}")
            traceback.print_exc()
            raise
    
    def save_customer(self, customer_data: Dict[str, Any]):
        """Save customer to MySQL"""
        session = self.get_session()
        try:
            from database import Customer, User
            from datetime import datetime
            
            customer_id = customer_data.get("id")
            username = customer_data.get("username", "")
            
            if not username:
                return
            
            # Find user
            user = session.query(User).filter(User.username == username).first()
            if not user:
                print(f"[WARN] User {username} not found, skipping customer save")
                return
            
            # Find or create customer
            customer = session.query(Customer).filter(
                (Customer.id == customer_id) | (Customer.username == username)
            ).first()
            
            if customer:
                # Update existing
                customer.full_name = customer_data.get("full_name", "")
                customer.phone = customer_data.get("phone", "")
                customer.address_line = customer_data.get("address_line", "")
                customer.ward = customer_data.get("ward", "")
                customer.district = customer_data.get("district", "")
                customer.province = customer_data.get("province", "")
                customer.note = customer_data.get("note", "")
                customer.updated_at = datetime.now()
            else:
                # Create new
                customer = Customer(
                    id=customer_id if customer_id else None,
                    user_id=user.id,
                    username=username,
                    full_name=customer_data.get("full_name", ""),
                    phone=customer_data.get("phone", ""),
                    address_line=customer_data.get("address_line", ""),
                    ward=customer_data.get("ward", ""),
                    district=customer_data.get("district", ""),
                    province=customer_data.get("province", ""),
                    note=customer_data.get("note", ""),
                    created_at=datetime.fromisoformat(customer_data.get("created_at", datetime.now().isoformat())) if isinstance(customer_data.get("created_at"), str) else datetime.now()
                )
                session.add(customer)
            
            session.commit()
            print(f"[DEBUG] ✅ Customer {username} saved to MySQL")
        except Exception as e:
            session.rollback()
            import traceback
            print(f"[ERROR] Error saving customer to MySQL: {e}")
            traceback.print_exc()
    
    def save_sales_history(self, sales_list: List[Dict[str, Any]]):
        """Save sales history to MySQL"""
        session = self.get_session()
        try:
            from database import SalesHistory
            from datetime import datetime
            
            saved_count = 0
            for sale in sales_list:
                date_str = sale.get("date", "")
                if not date_str:
                    continue
                
                try:
                    sale_date = datetime.fromisoformat(date_str).date() if "T" not in date_str else datetime.fromisoformat(date_str.split("T")[0]).date()
                except:
                    try:
                        sale_date = datetime.strptime(date_str[:10], "%Y-%m-%d").date()
                    except:
                        continue
                
                # Check if exists
                existing = session.query(SalesHistory).filter(
                    SalesHistory.date == sale_date,
                    SalesHistory.sku == sale.get("sku", ""),
                    SalesHistory.order_id == sale.get("order_id", "")
                ).first()
                
                if not existing:
                    new_sale = SalesHistory(
                        date=sale_date,
                        sku=sale.get("sku", ""),
                        qty=int(sale.get("qty", 0) or 0),
                        price=float(sale.get("price", 0) or 0),
                        customer=sale.get("customer", ""),
                        order_id=sale.get("order_id", "")
                    )
                    session.add(new_sale)
                    saved_count += 1
            
            session.commit()
            print(f"[DEBUG] ✅ Saved {saved_count} sales history records to MySQL")
        except Exception as e:
            session.rollback()
            import traceback
            print(f"[ERROR] Error saving sales history to MySQL: {e}")
            traceback.print_exc()
    
    def save_delivery_schedule(self, schedule_list: List[Dict[str, Any]]):
        """Save delivery schedule to MySQL"""
        session = self.get_session()
        try:
            from database import DeliverySchedule, ScheduleItem
            from datetime import datetime
            
            saved_count = 0
            for sched in schedule_list:
                schedule_id = sched.get("id", f"SCH-{sched.get('order_id', 'UNKNOWN')}")
                order_id = sched.get("order_id", "")
                
                if not order_id:
                    continue
                
                existing = session.query(DeliverySchedule).filter(DeliverySchedule.schedule_id == schedule_id).first()
                if not existing:
                    try:
                        ship_date = datetime.fromisoformat(sched.get("ship_date", datetime.now().date().isoformat())).date() if isinstance(sched.get("ship_date"), str) else sched.get("ship_date")
                    except:
                        ship_date = datetime.now().date()
                    
                    new_schedule = DeliverySchedule(
                        schedule_id=schedule_id,
                        order_id=order_id,
                        customer=sched.get("customer", ""),
                        ship_date=ship_date,
                        late=bool(sched.get("late", False)),
                        note=sched.get("note", ""),
                        stock_ok=bool(sched.get("stock_ok", True))
                    )
                    session.add(new_schedule)
                    session.flush()
                    
                    # Add schedule items
                    for item in sched.get("items", []):
                        schedule_item = ScheduleItem(
                            schedule_id=schedule_id,
                            sku=item.get("sku", ""),
                            qty=int(item.get("qty", 0) or 0),
                            before_qty=int(item.get("before", 0) or 0),
                            take_qty=int(item.get("take", 0) or 0),
                            after_qty=int(item.get("after", 0) or 0),
                            remain_qty=int(item.get("remain", 0) or 0)
                        )
                        session.add(schedule_item)
                    
                    saved_count += 1
            
            session.commit()
            print(f"[DEBUG] ✅ Saved {saved_count} delivery schedules to MySQL")
        except Exception as e:
            session.rollback()
            import traceback
            print(f"[ERROR] Error saving delivery schedule to MySQL: {e}")
            traceback.print_exc()
    
    def save_dss_forecast(self, forecast_dict: Dict[str, Dict[str, Any]]):
        """Save DSS P2 forecast to MySQL"""
        session = self.get_session()
        try:
            from database import DSSForecast
            from datetime import datetime
            
            saved_count = 0
            for sku, fc_data in forecast_dict.items():
                existing = session.query(DSSForecast).filter(DSSForecast.sku == sku).first()
                if existing:
                    # Update existing
                    existing.avg_per_day = float(fc_data.get("avg_per_day", 0) or 0)
                    # Lưu avg_per_day_calendar và avg_per_day_sales_days
                    existing.avg_per_day_calendar = float(fc_data.get("avg_per_day_calendar", fc_data.get("avg_per_day", 0) or 0) or 0)
                    existing.avg_per_day_sales_days = float(fc_data.get("avg_per_day_sales_days", fc_data.get("avg_per_day", 0) or 0) or 0)
                    existing.window_days = int(fc_data.get("window_days", 14) or 14)
                    existing.horizon_days = int(fc_data.get("horizon_days", 7) or 7)
                    existing.demand_next = int(fc_data.get("demand_next", 0) or 0)
                    existing.method = fc_data.get("method", "auto")
                    existing.last_run_at = datetime.now()
                else:
                    # Create new
                    new_fc = DSSForecast(
                        sku=sku,
                        avg_per_day=float(fc_data.get("avg_per_day", 0) or 0),
                        avg_per_day_calendar=float(fc_data.get("avg_per_day_calendar", fc_data.get("avg_per_day", 0) or 0) or 0),
                        avg_per_day_sales_days=float(fc_data.get("avg_per_day_sales_days", fc_data.get("avg_per_day", 0) or 0) or 0),
                        window_days=int(fc_data.get("window_days", 14) or 14),
                        horizon_days=int(fc_data.get("horizon_days", 7) or 7),
                        demand_next=int(fc_data.get("demand_next", 0) or 0),
                        method=fc_data.get("method", "auto")
                    )
                    session.add(new_fc)
                    saved_count += 1
            
            session.commit()
            print(f"[DEBUG] ✅ Saved {saved_count} DSS forecasts to MySQL")
        except Exception as e:
            session.rollback()
            import traceback
            print(f"[ERROR] Error saving DSS forecast to MySQL: {e}")
            traceback.print_exc()
    
    def save_dss_plan(self, plan_rows: List[Dict[str, Any]]):
        """Save DSS P4 plan to MySQL"""
        session = self.get_session()
        try:
            from database import DSSPlan
            from datetime import datetime
            
            saved_count = 0
            for plan_row in plan_rows:
                if not isinstance(plan_row, dict):
                    continue
                sku = plan_row.get("sku", "")
                if not sku:
                    continue
                
                try:
                    plan_date = datetime.fromisoformat(plan_row.get("date", datetime.now().date().isoformat())).date() if isinstance(plan_row.get("date"), str) else datetime.now().date()
                except:
                    plan_date = datetime.now().date()
                
                existing = session.query(DSSPlan).filter(
                    DSSPlan.sku == sku,
                    DSSPlan.date == plan_date
                ).first()
                
                if existing:
                    # Update existing
                    existing.qty_suggest = int(plan_row.get("qty", 0) or 0)
                    existing.avg_per_day = float(plan_row.get("avg_per_day", 0) or 0)
                    existing.need_cycle = int(plan_row.get("need_cycle", 0) or 0)
                    existing.cycle_days = int(plan_row.get("cycle_days", 7) or 7)
                    existing.rop = int(plan_row.get("rop", 0) or 0)
                    existing.order_up_to = int(plan_row.get("order_up_to", 50) or 50)
                    existing.on_order = int(plan_row.get("on_order", 0) or 0)
                    existing.lead_time_days = int(plan_row.get("lead_time_days", 2) or 2)
                    existing.safety_stock = int(plan_row.get("safety_stock", 0) or 0)
                    existing.note = plan_row.get("note", "")
                else:
                    # Create new
                    new_plan = DSSPlan(
                        sku=sku,
                        date=plan_date,
                        qty_suggest=int(plan_row.get("qty", 0) or 0),
                        avg_per_day=float(plan_row.get("avg_per_day", 0) or 0),
                        need_cycle=int(plan_row.get("need_cycle", 0) or 0),
                        cycle_days=int(plan_row.get("cycle_days", 7) or 7),
                        rop=int(plan_row.get("rop", 0) or 0),
                        order_up_to=int(plan_row.get("order_up_to", 50) or 50),
                        on_order=int(plan_row.get("on_order", 0) or 0),
                        lead_time_days=int(plan_row.get("lead_time_days", 2) or 2),
                        safety_stock=int(plan_row.get("safety_stock", 0) or 0),
                        note=plan_row.get("note", "")
                    )
                    session.add(new_plan)
                    saved_count += 1
            
            session.commit()
            print(f"[DEBUG] ✅ Saved {saved_count} DSS plan rows to MySQL")
        except Exception as e:
            session.rollback()
            import traceback
            print(f"[ERROR] Error saving DSS plan to MySQL: {e}")
            traceback.print_exc()
    
    # ==================================================
    # COMPATIBILITY METHODS (to work like dict DB)
    # ==================================================
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get data from database - maps old D1, D2, D3... to tables
        
        Example: get("D3", {}).get("inventory_realtime", {})
        """
        if key == "D1":
            return self._get_sales_history()
        elif key == "D2":
            return self._get_market()
        elif key == "D3":
            return self._get_inventory()
        elif key == "D4":
            return self._get_suppliers()
        elif key == "D5":
            return self._get_forecast()
        elif key == "D6":
            return self._get_plan()
        elif key == "D7":
            return self._get_schedule()
        elif key == "D8":
            return self._get_policies()
        elif key == "D9":
            return self._get_risk()
        elif key == "D10":
            return self._get_orders()
        elif key == "DSS":
            return self._get_dss()
        elif key == "CATALOG":
            return self._get_catalog()
        elif key == "customers":
            return self._get_customers()
        elif key == "CFG":
            return self._get_config()
        elif key == "NOTIFS":
            return self._get_notifications()
        else:
            return default or {}
    
    def setdefault(self, key: str, default: Any) -> Any:
        """
        Set default value (mostly for creating structure)
        Returns the dict-like structure
        """
        return self.get(key, default)
    
    def __getitem__(self, key: str) -> Any:
        """
        Support dict-like access: DB["D10"]
        """
        result = self.get(key)
        if result is None:
            raise KeyError(f"Key '{key}' not found")
        return result
    
    def __contains__(self, key: str) -> bool:
        """
        Support 'in' operator: "D10" in DB
        """
        return self.get(key) is not None
    
    # ==================================================
    # DATA GETTERS
    # ==================================================
    
    def _get_sales_history(self) -> Dict[str, Any]:
        """Get D1: Sales history"""
        fresh_session = db.get_session()
        try:
            from database import SalesHistory
            sales = fresh_session.query(SalesHistory).order_by(SalesHistory.date.desc()).limit(1000).all()
            return {
                "sales_history": [
                    {
                        "date": str(s.date),
                        "sku": s.sku,
                        "qty": s.qty,
                        "price": s.price,
                        "customer": s.customer,
                        "order_id": s.order_id,
                        "created_at": s.created_at.isoformat() if s.created_at else None
                    }
                    for s in sales
                ]
            }
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_market(self) -> Dict[str, Any]:
        """Get D2: Market data"""
        session = self.get_session()
        try:
            from database import Config
            price_idx = session.query(Config).filter(Config.config_key == "price_index").first()
            return {
                "market": {
                    "price_index": float(price_idx.config_value) if price_idx else 1.0
                }
            }
        finally:
            pass
    
    def _get_inventory(self) -> Dict[str, Any]:
        """Get D3: Inventory - bao gồm tất cả products từ database"""
        # Tạo session mới để đảm bảo fresh data
        fresh_session = db.get_session()
        try:
            from database import Inventory, Product
            
            # Lấy tất cả inventory items từ database (fresh query, không cache)
            inv_items = fresh_session.query(Inventory).all()
            inventory_dict = {}
            on_order_dict = {}
            
            for item in inv_items:
                if item.sku:
                    inventory_dict[item.sku] = int(item.quantity) if item.quantity is not None else 0
                    on_order_dict[item.sku] = int(item.on_order) if item.on_order is not None else 0
            
            # Lấy tất cả products từ database để đảm bảo hiển thị đầy đủ
            all_products = fresh_session.query(Product).all()
            for product in all_products:
                sku = product.sku
                if sku and sku not in inventory_dict:
                    # Nếu product chưa có trong inventory, thêm vào với quantity = 0
                    inventory_dict[sku] = 0
                    on_order_dict[sku] = 0
            
            return {
                "inventory_realtime": inventory_dict,
                "on_order": on_order_dict
            }
        finally:
            # Đóng fresh session
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_suppliers(self) -> Dict[str, Any]:
        """Get D4: Suppliers"""
        fresh_session = db.get_session()
        try:
            from database import Supplier
            suppliers = fresh_session.query(Supplier).all()
            result = {}
            for s in suppliers:
                if s.sku not in result:
                    result[s.sku] = {}
                if s.supplier_role == "primary":
                    result[s.sku]["primary"] = {
                        "name": s.supplier_name,
                        "cost": s.cost,
                        "leadtime": s.leadtime,
                        "reliability": s.reliability
                    }
                else:
                    if "alts" not in result[s.sku]:
                        result[s.sku]["alts"] = []
                    result[s.sku]["alts"].append({
                        "name": s.supplier_name,
                        "cost": s.cost,
                        "leadtime": s.leadtime,
                        "reliability": s.reliability
                    })
            return {"suppliers": result}
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_forecast(self) -> Dict[str, Any]:
        """Get D5: Forecast data"""
        fresh_session = db.get_session()
        try:
            from database import DSSForecast
            forecasts = fresh_session.query(DSSForecast).all()
            return {
                "forecast": {
                    f.sku: {
                        "avg_per_day": float(f.avg_per_day) if f.avg_per_day else 0.0,
                        "window_days": int(f.window_days) if f.window_days else 0,
                        "horizon_days": int(f.horizon_days) if f.horizon_days else 0,
                        "demand_next": float(f.demand_next) if f.demand_next else 0.0,
                        "method": f.method or ""
                    }
                    for f in forecasts
                }
            }
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_plan(self) -> Dict[str, Any]:
        """Get D6: Plan data"""
        fresh_session = db.get_session()
        try:
            from database import DSSPlan
            plans = fresh_session.query(DSSPlan).all()
            return {
                "periodic_plan": {
                    "items": [
                        {
                            "sku": p.sku,
                            "date": str(p.date),
                            "qty": int(p.qty_suggest) if p.qty_suggest else 0
                        }
                        for p in plans
                    ]
                }
            }
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_schedule(self) -> Dict[str, Any]:
        """Get D7: Delivery schedule"""
        fresh_session = db.get_session()
        try:
            from database import DeliverySchedule, ScheduleItem
            schedules = fresh_session.query(DeliverySchedule).all()
            schedule_list = []
            for s in schedules:
                items = fresh_session.query(ScheduleItem).filter(
                    ScheduleItem.schedule_id == s.schedule_id
                ).all()
                schedule_list.append({
                    "id": s.schedule_id,
                    "order_id": s.order_id,
                    "customer": s.customer,
                    "ship_date": str(s.ship_date),
                    "late": int(s.late) if s.late else 0,
                    "note": s.note or "",
                    "items": [
                        {
                            "sku": i.sku,
                            "qty": int(i.qty) if i.qty else 0,
                            "before": int(i.before_qty) if i.before_qty else 0,
                            "take": int(i.take_qty) if i.take_qty else 0,
                            "after": int(i.after_qty) if i.after_qty else 0,
                            "remain": int(i.remain_qty) if i.remain_qty else 0
                        }
                        for i in items
                    ]
                })
            return {"delivery_schedule": schedule_list}
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_policies(self) -> Dict[str, Any]:
        """Get D8: Policies"""
        return {"policies": {}}
    
    def _get_risk(self) -> Dict[str, Any]:
        """Get D9: Risk scenarios"""
        return {"risk_scenarios": {}, "results": {}}
    
    def _get_orders(self) -> Dict[str, Any]:
        """Get D10: Orders"""
        fresh_session = db.get_session()
        try:
            from database import Order, OrderLine
            try:
                orders = fresh_session.query(Order).all()
            except LookupError as e:
                fresh_session.rollback()
                print(f"[WARN] Invalid order status detected while loading orders: {e}")
                try:
                    normalized = normalize_order_status_column(fresh_session)
                    if normalized:
                        print(f"[INFO] Normalized {normalized} legacy order statuses in MySQL")
                except Exception as norm_err:
                    print(f"[ERROR] Cannot normalize order statuses: {norm_err}")
                    raise
                orders = fresh_session.query(Order).all()
            order_list = []
            for o in orders:
                lines = fresh_session.query(OrderLine).filter(
                    OrderLine.order_id == o.order_id
                ).all()
                order_list.append({
                    "id": o.order_id,
                    "customer": o.customer or "",
                    "total": float(o.total) if o.total else 0.0,
                    "status": to_display_status(str(o.status) if o.status else None),
                    "window": {"min": int(o.window_min) if o.window_min else 0, "max": int(o.window_max) if o.window_max else 0},
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                    "lines": [
                        {"sku": l.sku, "qty": int(l.qty) if l.qty else 0, "price": float(l.price) if l.price else 0.0}
                        for l in lines
                    ]
                })
            return {"orders": order_list}
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_dss(self) -> Dict[str, Any]:
        """Get DSS data"""
        try:
            p2_data = self._get_dss_p2()
            p4_data = self._get_dss_p4()
            p6_data = self._get_dss_p6()
            result = {
                "P2": p2_data if isinstance(p2_data, dict) else {},
                "P4": p4_data if isinstance(p4_data, dict) else {},
                "P6": p6_data if isinstance(p6_data, dict) else {}
            }
            print(f"[DEBUG _get_dss] P2 keys: {list(p2_data.keys()) if isinstance(p2_data, dict) else 'NOT DICT'}, P4 keys: {list(p4_data.keys()) if isinstance(p4_data, dict) else 'NOT DICT'}, P6 keys: {list(p6_data.keys()) if isinstance(p6_data, dict) else 'NOT DICT'}")
            return result
        except Exception as e:
            import traceback
            print(f"[ERROR _get_dss] Error getting DSS data: {e}")
            traceback.print_exc()
            return {"P2": {}, "P4": {}, "P6": {}}
    
    def _get_dss_p2(self) -> Dict[str, Any]:
        """Get P2 forecast"""
        from database import DSSForecast
        fresh_session = db.get_session()
        try:
            forecasts = fresh_session.query(DSSForecast).all()
            return {
                "forecast": {
                    f.sku: {
                        "avg_per_day": float(f.avg_per_day) if f.avg_per_day else 0.0,
                        "avg_per_day_calendar": float(f.avg_per_day_calendar) if f.avg_per_day_calendar is not None else (float(f.avg_per_day) if f.avg_per_day else 0.0),
                        "avg_per_day_sales_days": float(f.avg_per_day_sales_days) if f.avg_per_day_sales_days is not None else (float(f.avg_per_day) if f.avg_per_day else 0.0),
                        "horizon_days": int(f.horizon_days) if f.horizon_days else 0,
                        "window_days": int(f.window_days) if f.window_days else 0,
                        "demand_next": int(f.demand_next) if f.demand_next else 0,
                        "method": f.method or "",
                        "ts": f.last_run_at.isoformat() if f.last_run_at else None
                    }
                    for f in forecasts
                }
            }
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_dss_p4(self) -> Dict[str, Any]:
        """Get P4 plan"""
        from database import DSSPlan
        fresh_session = db.get_session()
        try:
            plans = fresh_session.query(DSSPlan).all()
            return {
                "plan_rows": [
                    {
                        "date": str(p.date),
                        "sku": p.sku,
                        "qty": int(p.qty_suggest) if p.qty_suggest else 0,
                        "avg_per_day": float(p.avg_per_day) if p.avg_per_day else 0.0,
                        "need_cycle": bool(p.need_cycle) if p.need_cycle is not None else False,
                        "cycle_days": int(p.cycle_days) if p.cycle_days else 0,
                        "rop": int(p.rop) if p.rop else 0,
                        "order_up_to": int(p.order_up_to) if p.order_up_to else 0,
                        "on_order": int(p.on_order) if p.on_order else 0,
                        "lead_time_days": int(p.lead_time_days) if p.lead_time_days else 0,
                        "ss_mode": "percent",
                        "safety_stock": int(p.safety_stock) if p.safety_stock else 0,
                        "note": p.note or ""
                    }
                    for p in plans
                ]
            }
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_dss_p6(self) -> Dict[str, Any]:
        """Get P6 schedule"""
        schedule_data = self._get_schedule()
        return {
            "delivery_schedule": schedule_data.get("delivery_schedule", [])
        }
    
    def _get_catalog(self) -> Dict[str, Any]:
        """Get CATALOG"""
        fresh_session = db.get_session()
        try:
            from database import Product
            products = fresh_session.query(Product).all()
            catalog = {}
            for p in products:
                cat = p.category or "Khác"
                if cat not in catalog:
                    catalog[cat] = []
                catalog[cat].append({
                    "sku": p.sku,
                    "name": p.name,
                    "unit": p.unit,
                    "price": float(p.price) if p.price else 0.0,
                    "brand": p.brand,
                    "image_url": p.image_url
                })
            return catalog
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_customers(self) -> Dict[int, Any]:
        """Get customers dict"""
        fresh_session = db.get_session()
        try:
            from database import Customer
            customers = fresh_session.query(Customer).all()
            result = {}
            for c in customers:
                result[c.id] = {
                    "id": c.id,
                    "username": c.username,
                    "full_name": c.full_name or "",
                    "phone": c.phone or "",
                    "address_line": c.address_line or "",
                    "ward": c.ward or "",
                    "district": c.district or "",
                    "province": c.province or "",
                    "note": c.note or "",
                    "created_at": c.created_at.isoformat() if c.created_at else None
                }
            return result
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_config(self) -> Dict[str, Any]:
        """Get config"""
        fresh_session = db.get_session()
        try:
            from database import Config
            configs = fresh_session.query(Config).all()
            result = {}
            for c in configs:
                result[c.config_key] = c.config_value
            return result
        finally:
            try:
                fresh_session.close()
            except:
                pass
    
    def _get_notifications(self) -> Dict[str, Any]:
        """Get notifications"""
        fresh_session = db.get_session()
        try:
            from database import Notification
            try:
                owner_notifs = fresh_session.query(Notification).filter(
                    Notification.recipient_role == "owner"
                ).order_by(Notification.created_at.desc()).limit(50).all()
            except Exception as e:
                print(f"[WARN] Error querying owner notifications: {e}")
                owner_notifs = []
            
            try:
                customer_notifs = fresh_session.query(Notification).filter(
                    Notification.recipient_role == "customer"
                ).order_by(Notification.created_at.desc()).limit(50).all()
            except Exception as e:
                print(f"[WARN] Error querying customer notifications: {e}")
                customer_notifs = []
            
            # Tạo dict cho customer notifications theo username (tương thích với code cũ)
            customer_dict = {}
            for n in customer_notifs:
                recipient = n.recipient or ""
                if recipient not in customer_dict:
                    customer_dict[recipient] = []
                customer_dict[recipient].append({
                    "id": n.notification_id,
                    "type": n.type or "",
                    "title": n.title or "",
                    "message": n.message or "",
                    "order_id": n.order_id or "",
                    "customer": n.customer or "",
                    "created_at": n.created_at.isoformat() if n.created_at else None,
                    "read": bool(n.read) if n.read is not None else False
                })
            
            return {
                "owner": [
                    {
                        "id": n.notification_id,
                        "type": n.type or "",
                        "title": n.title or "",
                        "message": n.message or "",
                        "order_id": n.order_id or "",
                        "customer": n.customer or "",
                        "created_at": n.created_at.isoformat() if n.created_at else None,
                        "read": bool(n.read) if n.read is not None else False
                    }
                    for n in owner_notifs
                ],
                "customer": customer_dict
            }
        except Exception as e:
            print(f"[ERROR] Error getting notifications: {e}")
            import traceback
            traceback.print_exc()
            return {"owner": [], "customer": []}
        finally:
            try:
                fresh_session.close()
            except:
                pass


# Create global instance (acts like old DB dict)
DB = DBDriver()

