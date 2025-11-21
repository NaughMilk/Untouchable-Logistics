"""
Data migration script
Imports sample data into MySQL database
"""
import sys
from database import db, Base
from config import Config

def migrate_data():
    """Run data migration"""
    print("🔄 Initializing database connection...")
    cfg = Config()
    
    # Connect to database
    db.connect()
    print(f"✅ Connected to database: {cfg.DB_NAME}")
    
    # Create all tables
    print("📋 Creating tables...")
    db.create_tables()
    print("✅ Tables created")
    
    # Get session
    session = db.get_session()
    
    try:
        # Import sample data
        print("📥 Importing sample data...")
        
        from database import User, Customer, Product, Inventory, Supplier, Config as ConfigModel
        
        # 1. Add sample users
        print("  - Users...")
        from werkzeug.security import generate_password_hash
        
        admin = session.query(User).filter(User.username == 'admin').first()
        if not admin:
            admin = User(
                username='admin',
                password_hash=generate_password_hash('admin123'),
                role='owner'
            )
            session.add(admin)
        
        alice = session.query(User).filter(User.username == 'alice').first()
        if not alice:
            alice = User(
                username='alice',
                password_hash=generate_password_hash('alice123'),
                role='customer'
            )
            session.add(alice)
        
        session.commit()
        
        # 2. Add sample customers
        print("  - Customers...")
        customer = session.query(Customer).filter(Customer.username == 'alice').first()
        if not customer:
            alice_user = session.query(User).filter(User.username == 'alice').first()
            customer = Customer(
                user_id=alice_user.id,
                username='alice',
                full_name='Alice Nguyen',
                phone='0901234567',
                address_line='123 Đường Nguyễn Văn A',
                ward='Phường 1',
                district='Quận 1',
                province='TP.HCM'
            )
            session.add(customer)
        
        # 3. Add ALL products from catalog
        print("  - Products (migrating from stores/store.py)...")
        from stores.store import DB as StoreDB
        
        catalog = StoreDB.get("CATALOG", {})
        products_added = 0
        
        for category, products in catalog.items():
            for product in products:
                sku = product.get("sku")
                if not sku:
                    continue
                
                # Check if product already exists
                existing = session.query(Product).filter(Product.sku == sku).first()
                if not existing:
                    new_product = Product(
                        sku=sku,
                        name=product.get("name", sku),
                        category=category,
                        unit=product.get("unit", "kg"),
                        price=float(product.get("price", 0)),
                        brand=product.get("brand", ""),
                        image_url=product.get("image_url", f'/static/img/frozen/{sku.lower()}.jpg')
                    )
                    session.add(new_product)
                    products_added += 1
        
        session.commit()
        print(f"    ✅ Added {products_added} new products")
        
        # 4. Add inventory for ALL products in catalog
        print("  - Inventory (creating for all products)...")
        from database import Inventory as InventoryModel
        import random
        
        # Get all products from database
        all_products = session.query(Product).all()
        inventory_added = 0
        inventory_updated = 0
        
        # Default inventory from stores/store.py (if exists)
        default_inventory = StoreDB.get("D3", {}).get("inventory_realtime", {})
        
        for product in all_products:
            sku = product.sku
            # Use default inventory if exists, otherwise random 20-50
            if sku in default_inventory:
                qty = int(default_inventory[sku])
            else:
                qty = random.randint(20, 50)
            
            inv = session.query(InventoryModel).filter(InventoryModel.sku == sku).first()
            if not inv:
                inv = InventoryModel(sku=sku, quantity=qty)
                session.add(inv)
                inventory_added += 1
            else:
                # Update existing inventory if it's 0 or very low
                if inv.quantity == 0 or inv.quantity < 10:
                    inv.quantity = qty
                    inventory_updated += 1
        
        session.commit()
        print(f"    ✅ Added {inventory_added} new inventory items, updated {inventory_updated} items")
        
        # 5. Add suppliers from stores/store.py
        print("  - Suppliers (migrating from stores/store.py)...")
        from database import Supplier
        
        suppliers_data = StoreDB.get("D4", {}).get("suppliers", {})
        suppliers_added = 0
        
        for sku, supplier_info in suppliers_data.items():
            if not isinstance(supplier_info, dict):
                continue
            
            # Add primary supplier
            if "primary" in supplier_info and supplier_info["primary"]:
                primary = supplier_info["primary"]
                existing = session.query(Supplier).filter(
                    Supplier.sku == sku,
                    Supplier.supplier_name == primary.get("name", ""),
                    Supplier.supplier_role == "primary"
                ).first()
                if not existing:
                    supplier = Supplier(
                        sku=sku,
                        supplier_name=primary.get("name", ""),
                        supplier_role="primary",
                        cost=float(primary.get("cost", 0)),
                        leadtime=int(primary.get("leadtime", 2)),
                        reliability=float(primary.get("reliability", 0.9))
                    )
                    session.add(supplier)
                    suppliers_added += 1
            
            # Add alternate suppliers
            if "alts" in supplier_info and isinstance(supplier_info["alts"], list):
                for alt in supplier_info["alts"]:
                    if not isinstance(alt, dict):
                        continue
                    existing = session.query(Supplier).filter(
                        Supplier.sku == sku,
                        Supplier.supplier_name == alt.get("name", ""),
                        Supplier.supplier_role == "alt"
                    ).first()
                    if not existing:
                        supplier = Supplier(
                            sku=sku,
                            supplier_name=alt.get("name", ""),
                            supplier_role="alt",
                            cost=float(alt.get("cost", 0)),
                            leadtime=int(alt.get("leadtime", 3)),
                            reliability=float(alt.get("reliability", 0.9))
                        )
                        session.add(supplier)
                        suppliers_added += 1
        
        session.commit()
        print(f"    ✅ Added {suppliers_added} suppliers")
        
        # 6. Add config
        print("  - Config...")
        config_data = {
            'company_name': 'Untouchable Logistics',
            'lead_time_days': '2',
            'daily_capacity': '50',
            'many_qty_threshold': '10',
            'short_days_threshold': '2'
        }
        
        for key, value in config_data.items():
            cfg = session.query(ConfigModel).filter(ConfigModel.config_key == key).first()
            if not cfg:
                cfg = ConfigModel(config_key=key, config_value=value)
                session.add(cfg)
            else:
                cfg.config_value = value
        
        session.commit()
        
        print("\n✅ Migration completed successfully!")
        print("\n📊 Data summary:")
        print(f"  - Users: {session.query(User).count()}")
        print(f"  - Customers: {session.query(Customer).count()}")
        print(f"  - Products: {session.query(Product).count()}")
        print(f"  - Inventory items: {session.query(InventoryModel).count()}")
        print(f"  - Suppliers: {session.query(Supplier).count()}")
        
    except Exception as e:
        print(f"❌ Error during migration: {e}")
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    try:
        migrate_data()
    except KeyboardInterrupt:
        print("\n⚠️ Migration cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        sys.exit(1)

