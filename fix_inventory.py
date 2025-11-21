"""
Script để đảm bảo tất cả products đều có inventory record
"""
from database import db, Product, Inventory
from config import Config
import random

def fix_inventory():
    """Đảm bảo tất cả products đều có inventory record"""
    print("🔄 Connecting to database...")
    db.connect()
    
    session = db.get_session()
    
    try:
        # Lấy tất cả products
        all_products = session.query(Product).all()
        print(f"📦 Found {len(all_products)} products in database")
        
        # Lấy tất cả inventory hiện có
        existing_inventory = {item.sku: item for item in session.query(Inventory).all()}
        print(f"📊 Found {len(existing_inventory)} existing inventory items")
        
        # Đếm số products chưa có inventory
        missing_count = 0
        added_count = 0
        
        for product in all_products:
            if product.sku not in existing_inventory:
                # Tạo inventory record mới với quantity random 20-50
                qty = random.randint(20, 50)
                new_inv = Inventory(
                    sku=product.sku,
                    quantity=qty,
                    on_order=0,
                    safety_stock=0
                )
                session.add(new_inv)
                missing_count += 1
                print(f"  ✅ Added inventory for {product.sku}: {qty} units")
        
        if missing_count > 0:
            session.commit()
            print(f"\n✅ Added {missing_count} new inventory records")
        else:
            print("\n✅ All products already have inventory records")
        
        # Kiểm tra lại
        total_inventory = session.query(Inventory).count()
        print(f"\n📊 Final count: {total_inventory} inventory items for {len(all_products)} products")
        
        if total_inventory == len(all_products):
            print("✅ Perfect! All products have inventory records")
        else:
            print(f"⚠️ Warning: {len(all_products) - total_inventory} products still missing inventory")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        session.rollback()
        raise
    finally:
        session.close()

if __name__ == "__main__":
    fix_inventory()

