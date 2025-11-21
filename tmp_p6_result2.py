from app import app, DB
from processes import run_process
with app.app_context():
    result, _ = run_process('P6', {}, DB)
    current_db = DB
    # replicate block
    real_inv = current_db.setdefault('D3', {}).setdefault('inventory_realtime', {})
    inv_run = {k: int(v or 0) for k, v in real_inv.items()}
    for s in result.get('delivery_schedule', []):
        s['inventory_real'] = {sku: int(real_inv.get(sku, 0) or 0) for sku in (real_inv.keys() if real_inv else [])}
        break
    first = result.get('delivery_schedule', [None])[0]
    print('first order inventory real len', len(first.get('inventory_real', {})))
    sample = list(first.get('inventory_real', {}).items())[:5]
    print('sample', sample)
