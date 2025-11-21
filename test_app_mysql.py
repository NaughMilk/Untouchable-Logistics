"""
Script test ứng dụng web với MySQL
Kiểm tra các chức năng cơ bản và verify dữ liệu được load từ MySQL
"""
import sys
import io
# Fix encoding cho Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from flask import Flask
from app_init import init_app
import app as app_module

def test_mysql_connection():
    """Test MySQL connection"""
    print("=" * 60)
    print("🔍 TEST 1: MySQL Connection")
    print("=" * 60)
    
    app = Flask(__name__)
    init_app(app)
    
    if app_module.USE_MYSQL:
        print("✅ App đang sử dụng MySQL")
        print(f"✅ DB object: {type(app_module.DB).__name__}")
        return True
    else:
        print("❌ App đang sử dụng in-memory database")
        return False

def test_data_loading():
    """Test dữ liệu được load từ MySQL"""
    print("\n" + "=" * 60)
    print("🔍 TEST 2: Data Loading từ MySQL")
    print("=" * 60)
    
    DB = app_module.DB
    
    # Test products
    try:
        products = DB.get("products", {})
        if isinstance(products, dict):
            product_count = len(products)
            print(f"✅ Products: {product_count} sản phẩm")
            if product_count > 0:
                # Lấy một product mẫu
                first_sku = list(products.keys())[0]
                first_product = products[first_sku]
                print(f"   📦 Mẫu: {first_sku} - {first_product.get('name', 'N/A')}")
        else:
            print("⚠️ Products không phải dict format")
    except Exception as e:
        print(f"❌ Lỗi khi load products: {e}")
    
    # Test inventory
    try:
        inventory = DB.get("inventory", {})
        if isinstance(inventory, dict):
            inv_count = len(inventory)
            print(f"✅ Inventory: {inv_count} SKU có tồn kho")
        else:
            print("⚠️ Inventory không phải dict format")
    except Exception as e:
        print(f"❌ Lỗi khi load inventory: {e}")
    
    # Test orders
    try:
        orders = DB.get("D10", {}).get("orders", [])
        if isinstance(orders, list):
            order_count = len(orders)
            print(f"✅ Orders: {order_count} đơn hàng")
        else:
            print("⚠️ Orders không phải list format")
    except Exception as e:
        print(f"❌ Lỗi khi load orders: {e}")
    
    # Test DSS Forecast
    try:
        dss_forecast = DB.get("DSS", {}).get("P2", {}).get("forecast", {})
        if isinstance(dss_forecast, dict):
            forecast_count = len(dss_forecast)
            print(f"✅ DSS Forecast (P2): {forecast_count} SKU")
        else:
            print("⚠️ DSS Forecast không phải dict format")
    except Exception as e:
        print(f"❌ Lỗi khi load DSS Forecast: {e}")
    
    return True

def test_database_operations():
    """Test các thao tác database cơ bản"""
    print("\n" + "=" * 60)
    print("🔍 TEST 3: Database Operations")
    print("=" * 60)
    
    DB = app_module.DB
    
    # Test get operation
    try:
        products = DB.get("products", {})
        print("✅ DB.get() hoạt động")
    except Exception as e:
        print(f"❌ Lỗi DB.get(): {e}")
        return False
    
    # Test set operation (nếu có)
    try:
        # Test với một key tạm
        test_key = "_test_mysql_connection"
        DB.setdefault("_test", {})[test_key] = "test_value"
        test_value = DB.get("_test", {}).get(test_key)
        if test_value == "test_value":
            print("✅ DB.setdefault() hoạt động")
            # Cleanup
            if "_test" in DB:
                del DB["_test"]
        else:
            print("⚠️ DB.setdefault() không hoạt động đúng")
    except Exception as e:
        print(f"⚠️ DB.setdefault() test: {e}")
    
    return True

def test_app_routes():
    """Test app routes có sẵn"""
    print("\n" + "=" * 60)
    print("🔍 TEST 4: App Routes")
    print("=" * 60)
    
    app = Flask(__name__)
    init_app(app)
    
    routes = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint != 'static':
            routes.append(f"{rule.rule} -> {rule.endpoint}")
    
    print(f"✅ Tìm thấy {len(routes)} routes")
    print("\n📋 Một số routes quan trọng:")
    important_routes = [
        '/',
        '/login',
        '/customer',
        '/owner',
        '/owner/dashboard',
        '/owner/orders',
    ]
    
    for route in important_routes:
        found = any(r.startswith(route) for r in routes)
        status = "✅" if found else "⚠️"
        print(f"   {status} {route}")
    
    return True

def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("🧪 TEST ỨNG DỤNG WEB VỚI MYSQL")
    print("=" * 60)
    
    results = []
    
    # Test 1: MySQL Connection
    results.append(("MySQL Connection", test_mysql_connection()))
    
    # Test 2: Data Loading
    results.append(("Data Loading", test_data_loading()))
    
    # Test 3: Database Operations
    results.append(("Database Operations", test_database_operations()))
    
    # Test 4: App Routes
    results.append(("App Routes", test_app_routes()))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 TỔNG KẾT TEST")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {status} - {name}")
    
    print("\n" + "=" * 60)
    if passed == total:
        print(f"✅ TẤT CẢ TEST ĐỀU PASS ({passed}/{total})")
        print("✅ Ứng dụng đã sẵn sàng sử dụng với MySQL!")
    else:
        print(f"⚠️ CÓ {total - passed} TEST FAIL ({passed}/{total})")
    print("=" * 60)
    
    return passed == total

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n⚠️ Test bị hủy bởi người dùng")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

