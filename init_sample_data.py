"""
Initialize sample data for the DSS system
Creates sample orders, forecasts, and plans for testing
"""
from datetime import datetime, timedelta
from stores.store import DB

def init_sample_data():
    """Initialize sample data for testing"""
    print("[INFO] Initializing sample data...")
    
    # 1. Add sample DSS P2 forecast
    if not DB.get("DSS"):
        DB["DSS"] = {}
    
    DB["DSS"]["P2"] = {
        "forecast": {
            "FF01": {
                "avg_per_day": 1.0,
                "horizon_days": 7,
                "window_days": 14,
                "demand_next": 7,
                "method": "auto",
            },
            "FF02": {
                "avg_per_day": 0.5,
                "horizon_days": 7,
                "window_days": 14,
                "demand_next": 3,
                "method": "auto",
            },
            "FF03": {
                "avg_per_day": 1.5,
                "horizon_days": 7,
                "window_days": 14,
                "demand_next": 10,
                "method": "auto",
            },
        },
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")
    }
    
    # 2. Add sample DSS P4 plan
    DB["DSS"]["P4"] = {
        "plan_rows": [
            {
                "date": datetime.now().date().isoformat(),
                "sku": "FF01",
                "qty": 0,
                "avg_per_day": 1.0,
                "need_cycle": 7,
                "cycle_days": 7,
                "rop": 10,
                "order_up_to": 50,
                "on_order": 0,
                "lead_time_days": 2,
                "safety_stock": 3,
                "note": "Tồn 40 + Đang về 0 ≥ ROP 10 – chưa cần nhập"
            }
        ],
        "by_sku": {
            "FF01": {
                "date": datetime.now().date().isoformat(),
                "sku": "FF01",
                "qty_suggest": 0,
                "avg_per_day": 1.0,
                "need_cycle": 7,
                "cycle_days": 7,
                "rop": 10,
                "order_up_to": 50,
                "on_order": 0,
                "lead_time_days": 2,
                "safety_stock": 3,
                "note": "Tồn 40 + Đang về 0 ≥ ROP 10 – chưa cần nhập"
            }
        },
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")
    }
    
    # 3. Add sample orders for P6 với số lượng lớn và tỷ lệ giống nhau cao
    # Tập trung vào nhóm sản phẩm chính để DSS dễ phân tích patterns
    sample_orders = [
        # Đơn hàng 1: Thịt bò - số lượng lớn
        {
            "id": "ORD001",
            "customer": "alice",
            "created_at": datetime.now().isoformat(),
            "total": 2400000,  # Số tiền lớn
            "status": "NEW",  # Chờ duyệt
            "window": {"min": 2, "max": 5},
            "lines": [
                {"sku": "MF01", "qty": 3, "price": 480000},  # Thịt Bò Úc
                {"sku": "MF02", "qty": 5, "price": 129000},   # Ba Chỉ Bò Úc
                {"sku": "MF04", "qty": 2, "price": 420000}   # Sườn Non Bò NZ
            ]
        },
        # Đơn hàng 2: Cá và hải sản - số lượng lớn
        {
            "id": "ORD002",
            "customer": "alice",
            "created_at": (datetime.now() - timedelta(hours=1)).isoformat(),
            "total": 1750000,
            "status": "NEW",
            "window": {"min": 3, "max": 6},
            "lines": [
                {"sku": "SF01", "qty": 2, "price": 380000},   # Cá Hồi Nauy
                {"sku": "SF05", "qty": 3, "price": 220000},   # Tôm Sú
                {"sku": "SF07", "qty": 2, "price": 189000}   # Còi Sò Nhật
            ]
        },
        # Đơn hàng 3: Thịt heo và gà - số lượng trung bình
        {
            "id": "ORD003",
            "customer": "alice",
            "created_at": (datetime.now() - timedelta(hours=2)).isoformat(),
            "total": 920000,
            "status": "NEW",
            "window": {"min": 1, "max": 3},
            "lines": [
                {"sku": "MP01", "qty": 6, "price": 75000},   # Thịt Heo Xay
                {"sku": "MP02", "qty": 3, "price": 145000},  # Sườn Heo
                {"sku": "MF05", "qty": 2, "price": 125000}   # Ức Gà
            ]
        },
        # Đơn hàng 4: Hải sản cao cấp - số lượng lớn
        {
            "id": "ORD004",
            "customer": "bob",
            "created_at": (datetime.now() - timedelta(hours=3)).isoformat(),
            "total": 2450000,
            "status": "NEW",
            "window": {"min": 2, "max": 4},
            "lines": [
                {"sku": "SF05", "qty": 4, "price": 220000},  # Tôm Sú
                {"sku": "SF06", "qty": 3, "price": 450000},  # Tôm Hùm
                {"sku": "SF01", "qty": 3, "price": 380000}   # Cá Hồi
            ]
        },
        # Đơn hàng 5: Mực và bạch tuộc
        {
            "id": "ORD005",
            "customer": "alice",
            "created_at": (datetime.now() - timedelta(hours=4)).isoformat(),
            "total": 835000,
            "status": "NEW",
            "window": {"min": 2, "max": 5},
            "lines": [
                {"sku": "SF10", "qty": 3, "price": 165000},  # Mực Ống
                {"sku": "SF11", "qty": 2, "price": 175000}   # Mực Nang
            ]
        },
        # Đơn hàng 6: Trái cây và rau củ
        {
            "id": "ORD006",
            "customer": "bob",
            "created_at": (datetime.now() - timedelta(hours=5)).isoformat(),
            "total": 1180000,
            "status": "NEW",
            "window": {"min": 3, "max": 7},
            "lines": [
                {"sku": "FF01", "qty": 8, "price": 85000},   # Dâu Tây
                {"sku": "FF02", "qty": 5, "price": 120000},   # Việt Quất
                {"sku": "FF05", "qty": 10, "price": 65000}   # Bông Cải
            ]
        },
        # Đơn hàng 7: Mix - nhiều sản phẩm giống nhau
        {
            "id": "ORD007",
            "customer": "alice",
            "created_at": (datetime.now() - timedelta(hours=6)).isoformat(),
            "total": 2850000,
            "status": "NEW",
            "window": {"min": 2, "max": 6},
            "lines": [
                {"sku": "MF01", "qty": 2, "price": 480000},  # Thịt Bò Úc
                {"sku": "MF02", "qty": 4, "price": 129000},  # Ba Chỉ Bò
                {"sku": "SF05", "qty": 5, "price": 220000},  # Tôm Sú
                {"sku": "SF01", "qty": 3, "price": 380000},  # Cá Hồi
                {"sku": "SF07", "qty": 3, "price": 189000}   # Còi Sò
            ]
        },
        # Đơn hàng 8: Đơn hàng cũ đã duyệt (để test DSS với historical data)
        {
            "id": "ORD008",
            "customer": "bob",
            "created_at": (datetime.now() - timedelta(days=1)).isoformat(),
            "total": 1590000,
            "status": "CONFIRMED",
            "window": {"min": 1, "max": 3},
            "lines": [
                {"sku": "MF01", "qty": 2, "price": 480000},
                {"sku": "SF05", "qty": 3, "price": 220000}
            ]
        },
        # Đơn hàng 9: Đơn hàng cũ
        {
            "id": "ORD009",
            "customer": "alice",
            "created_at": (datetime.now() - timedelta(days=2)).isoformat(),
            "total": 980000,
            "status": "CONFIRMED",
            "window": {"min": 2, "max": 4},
            "lines": [
                {"sku": "MP01", "qty": 8, "price": 75000},
                {"sku": "MF05", "qty": 4, "price": 125000}
            ]
        },
        # Đơn hàng 10: Đơn hàng cũ
        {
            "id": "ORD010",
            "customer": "bob",
            "created_at": (datetime.now() - timedelta(days=3)).isoformat(),
            "total": 1275000,
            "status": "CONFIRMED",
            "window": {"min": 3, "max": 6},
            "lines": [
                {"sku": "SF01", "qty": 2, "price": 380000},
                {"sku": "SF07", "qty": 3, "price": 189000},
                {"sku": "FF01", "qty": 4, "price": 85000}
            ]
        }
    ]
    
    DB["D10"]["orders"] = sample_orders
    print(f"[OK] Added {len(sample_orders)} sample orders")
    
    # 4. Run P6 to create delivery schedule
    try:
        from services.scheduler import plan_delivery_for_all
        
        result = plan_delivery_for_all(
            DB,
            daily_cap=50,
            many_qty=10,
            short_days=2,
            include_ok_suppliers=True,
            commit=False
        )
        
        # Store in DSS.P6
        DB["DSS"]["P6"] = {
            "delivery_schedule": result.get("delivery_schedule", []),
            "priority_board": result.get("priority_board", []),
            "shortages": result.get("shortages", []),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "config": result.get("config", {})
        }
        
        print(f"[OK] Created P6 delivery schedule with {len(result.get('delivery_schedule', []))} items")
    except Exception as e:
        print(f"[WARN] Could not create P6 schedule: {e}")
    
    # 5. Add some sales history for forecasting
    sample_sales = []
    for i in range(14):
        date = datetime.now() - timedelta(days=i)
        sample_sales.append({
            "date": date.date().isoformat(),
            "sku": "FF01",
            "qty": 1 if i % 2 == 0 else 2,
            "price": 189000,
            "customer": "alice",
            "order_id": f"DEMO{i:03d}"
        })
    
    DB["D1"]["sales_history"] = sample_sales
    print(f"[OK] Added {len(sample_sales)} sample sales records")
    
    # 6. Update inventory based on sample orders
    DB["D3"]["inventory_realtime"]["FF01"] = 38  # Giảm từ 40 xuống vì có đơn
    
    # 7. Add CFG
    DB["CFG"] = {
        "company_name": "Untouchable Logistics",
        "lead_time_days": 2,
        "address": "279 Nguyễn Tri Phương, Quận 10, TP.HCM"
    }
    
    print("[OK] Sample data initialized successfully!")
    return True

if __name__ == "__main__":
    init_sample_data()
    print("\n[OK] All sample data created!")
    print("You can now view reports with complete P2, P4, and P6 data.")

