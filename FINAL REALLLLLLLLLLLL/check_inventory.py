"""
Script để kiểm tra inventory trong database
"""
from database import db, Product, Inventory

def check_inventory():
    """Kiểm tra inventory trong database"""
    print("=" * 60)
    print("🔍 Checking Inventory in MySQL Database")
    print("=" * 60)
    
    db.connect()
    session = db.get_session()
    
    try:
        # Đếm products
        products = session.query(Product).all()
        print(f"\n📦 Products: {len(products)}")
        
        # Đếm inventory
        inv_items = session.query(Inventory).all()
        print(f"📊 Inventory items: {len(inv_items)}")
        
        # Phân loại inventory
        out_of_stock = [i for i in inv_items if i.quantity == 0]
        low_stock = [i for i in inv_items if 0 < i.quantity < 30]
        normal_stock = [i for i in inv_items if i.quantity >= 30]
        
        print(f"\n📊 Inventory breakdown:")
        print(f"  - Hết hàng (0): {len(out_of_stock)}")
        print(f"  - Tồn kho thấp (1-29): {len(low_stock)}")
        print(f"  - Bình thường (30+): {len(normal_stock)}")
        
        # Kiểm tra products chưa có inventory
        product_skus = {p.sku for p in products}
        inventory_skus = {i.sku for i in inv_items}
        missing_skus = product_skus - inventory_skus
        
        if missing_skus:
            print(f"\n⚠️ Products without inventory: {len(missing_skus)}")
            for sku in sorted(missing_skus):
                print(f"  - {sku}")
        else:
            print(f"\n✅ All products have inventory records")
        
        # Hiển thị một số ví dụ
        print(f"\n📋 Sample inventory (first 10):")
        for i, item in enumerate(inv_items[:10], 1):
            product = session.query(Product).filter(Product.sku == item.sku).first()
            name = product.name if product else "N/A"
            print(f"  {i}. {item.sku}: {item.quantity} - {name}")
        
    finally:
        session.close()
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    check_inventory()

