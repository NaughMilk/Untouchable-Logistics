# processes/__init__.py

from . import p2
from . import p4
from . import p6  # nếu có P6
from services.data_sync import sync_orders_into_sales_history

def run_process(pid: str, form_data: dict, DB: dict):
    pid = (pid or "").upper()

    try:
        sync_orders_into_sales_history(DB)
    except Exception as e:
        print(f"[WARN] sync_orders_into_sales_history failed before process {pid}: {e}")

    if pid == "P2":
        return p2.run(DB, form_data)   # P2

    elif pid == "P4":
        return p4.run(DB, form_data)   # P4

    elif pid == "P6":
        return p6.run(DB, form_data)   # P6

    # Mặc định: PID không có
    return None, [f"PID {pid} chưa được định nghĩa."]
