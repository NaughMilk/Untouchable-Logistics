"""
Script để cân bằng tồn kho theo tỉ lệ:
- 10% hết hàng (quantity = 0)
- 30% tồn kho thấp (1-29)
- 60% bình thường (30+)
"""
import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from database import db, Product, Inventory
from config import Config
import random

def rebalance_inventory():
    """Cân bằng tồn kho theo tỉ lệ"""
    print("🔄 Connecting to database...")
    db.connect()
    
    session = db.get_session()
    
    try:
        # Lấy tất cả products
        all_products = session.query(Product).all()
        total_products = len(all_products)
        print(f"📦 Found {total_products} products in database")
        
        if total_products == 0:
            print("❌ No products found!")
            return
        
        # Tính số lượng theo tỉ lệ
        out_of_stock_count = int(total_products * 0.1)  # 10%
        low_stock_count = int(total_products * 0.3)    # 30%
        normal_stock_count = total_products - out_of_stock_count - low_stock_count  # 60%
        
        print(f"\n📊 Target distribution:")
        print(f"  - Hết hàng (0): {out_of_stock_count} products")
        print(f"  - Tồn kho thấp (1-29): {low_stock_count} products")
        print(f"  - Bình thường (30+): {normal_stock_count} products")
        
        # Shuffle products để phân bố ngẫu nhiên
        products_list = list(all_products)
        random.shuffle(products_list)
        
        updated_count = 0
        
        # 10% hết hàng (quantity = 0)
        for i in range(out_of_stock_count):
            product = products_list[i]
            inv = session.query(Inventory).filter(Inventory.sku == product.sku).first()
            if inv:
                inv.quantity = 0
            else:
                inv = Inventory(sku=product.sku, quantity=0, on_order=0, safety_stock=0)
                session.add(inv)
            updated_count += 1
            print(f"  ✅ {product.sku}: 0 (hết hàng)")
        
        # 30% tồn kho thấp (1-29)
        for i in range(out_of_stock_count, out_of_stock_count + low_stock_count):
            product = products_list[i]
            qty = random.randint(1, 29)
            inv = session.query(Inventory).filter(Inventory.sku == product.sku).first()
            if inv:
                inv.quantity = qty
            else:
                inv = Inventory(sku=product.sku, quantity=qty, on_order=0, safety_stock=0)
                session.add(inv)
            updated_count += 1
            print(f"  ✅ {product.sku}: {qty} (tồn kho thấp)")
        
        # 60% bình thường (30+)
        for i in range(out_of_stock_count + low_stock_count, total_products):
            product = products_list[i]
            qty = random.randint(30, 100)
            inv = session.query(Inventory).filter(Inventory.sku == product.sku).first()
            if inv:
                inv.quantity = qty
            else:
                inv = Inventory(sku=product.sku, quantity=qty, on_order=0, safety_stock=0)
                session.add(inv)
            updated_count += 1
            print(f"  ✅ {product.sku}: {qty} (bình thường)")
        
        session.commit()
        print(f"\n✅ Updated {updated_count} inventory records")
        
        # Kiểm tra lại
        print("\n📊 Final distribution:")
        out_of_stock = session.query(Inventory).filter(Inventory.quantity == 0).count()
        low_stock = session.query(Inventory).filter(Inventory.quantity > 0, Inventory.quantity < 30).count()
        normal_stock = session.query(Inventory).filter(Inventory.quantity >= 30).count()
        
        print(f"  - Hết hàng (0): {out_of_stock} products")
        print(f"  - Tồn kho thấp (1-29): {low_stock} products")
        print(f"  - Bình thường (30+): {normal_stock} products")
        print(f"  - Tổng: {out_of_stock + low_stock + normal_stock} products")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        session.rollback()
        raise
    finally:
        session.close()

if __name__ == "__main__":
    rebalance_inventory()

