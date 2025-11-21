from app import app, DB
from processes import run_process
with app.app_context():
    result, messages = run_process('P6', {}, DB)
    ds = result.get('delivery_schedule', [])
    print('schedule len', len(ds))
    if ds:
        first = ds[0]
        print('first order', first.get('order_id'))
        inv = first.get('inventory_real')
        print('inv type', type(inv), 'len', len(inv) if isinstance(inv, dict) else None)
        if isinstance(inv, dict):
            items = list(inv.items())[:5]
            print('sample', items)
