"""
Script to initialize full inventory for all products in catalog
"""
from stores.store import DB

def init_full_inventory():
    """Initialize inventory for ALL SKUs in catalog"""
    from utils.save_data import save_inventory
    
    inventory = {}
    catalog = DB.get("CATALOG", {})
    
    # Lấy tất cả SKU từ catalog
    for category, products in catalog.items():
        for product in products:
            sku = product.get("sku")
            if sku:
                # Giả lập tồn kho: 20-50 đơn vị
                import random
                qty = random.randint(20, 50)
                inventory[sku] = qty
    
    # Merge với tồn kho hiện có (giữ các SKU đã có)
    current_inv = DB.get("D3", {}).get("inventory_realtime", {})
    inventory = {**inventory, **current_inv}  # Current override new
    
    # Cập nhật DB
    DB.setdefault("D3", {})["inventory_realtime"] = inventory
    
    # Lưu vào file
    save_inventory(inventory)
    
    print(f"[OK] Initialized inventory for {len(inventory)} SKUs")
    for sku, qty in sorted(inventory.items()):
        print(f"  {sku}: {qty} units")
    
    return inventory

if __name__ == "__main__":
    init_full_inventory()

