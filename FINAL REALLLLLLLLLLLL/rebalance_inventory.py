"""
Rebalance inventory quantities to satisfy requested distribution:
- Each SKU quantity in [0, 200]
- ~10% SKUs out-of-stock (0)
- ~30% SKUs low stock (<20)
- ~60% SKUs normal (20..200)

Run:
  python rebalance_inventory.py

Optional env:
  SEED=123 sets deterministic randomization
"""
import os
import random
from typing import Dict

from utils.save_data import load_inventory, save_inventory


def rebalance_inventory_distribution(inv: Dict[str, int], seed: int | None = None) -> Dict[str, int]:
    if seed is not None:
        random.seed(seed)

    skus = list(inv.keys())
    if not skus:
        return {}

    random.shuffle(skus)
    n = len(skus)

    # compute buckets with rounding safeguards
    n_zero = max(0, int(round(n * 0.10)))
    n_low  = max(0, int(round(n * 0.30)))
    if n_zero + n_low > n:
        n_low = max(0, n - n_zero)
    n_norm = max(0, n - n_zero - n_low)

    zeros  = skus[:n_zero]
    lows   = skus[n_zero:n_zero + n_low]
    normals= skus[n_zero + n_low:]

    out: Dict[str, int] = {}
    # assign quantities
    for s in zeros:
        out[s] = 0
    for s in lows:
        out[s] = random.randint(1, 19)  # <20
    for s in normals:
        out[s] = random.randint(20, 200)

    return out


def main():
    seed_env = os.getenv("SEED")
    seed = None
    try:
        if seed_env is not None:
            seed = int(seed_env)
    except Exception:
        seed = None

    current = load_inventory()
    if not current:
        print("[WARN] No inventory found in data/inventory.json; nothing to rebalance.")
        return

    new_inv = rebalance_inventory_distribution(current, seed)
    save_inventory(new_inv)

    # print brief summary
    n = len(new_inv)
    cnt_zero = sum(1 for q in new_inv.values() if q == 0)
    cnt_low  = sum(1 for q in new_inv.values() if 0 < q < 20)
    cnt_norm = n - cnt_zero - cnt_low
    print(f"[OK] Rebalanced {n} SKUs: zeros={cnt_zero}, low={cnt_low}, normal={cnt_norm}")


if __name__ == "__main__":
    main()


