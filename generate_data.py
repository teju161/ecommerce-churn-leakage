import os
import random
from datetime import datetime, timedelta
import pandas as pd

os.makedirs("data", exist_ok=True)
random.seed(42)

categories = ["Electronics", "Fashion", "Home & Kitchen", "Beauty", "Grocery"]
channels = ["Mobile App", "Web", "Marketplace"]
promos = ["NONE", "SAVE10", "FIRST50", "FLASH20"]

base_date = datetime(2026, 12, 1)
rows = []

for i in range(1, 1201):
    order_id = f"EC-{20000 + i}"
    customer_id = f"C-{random.randint(100, 450):03d}"
    category = random.choice(categories)
    channel = random.choice(channels)
    promo = random.choice(promos)

    days_ago = random.randint(1, 150)
    if int(customer_id.split("-")[1]) % 4 == 0:
        days_ago = random.randint(65, 160)

    dt = base_date - timedelta(days=days_ago)
    order_date = dt.strftime("%Y-%m-%d")
    if i % 40 == 0:
        order_date = dt.strftime("%d/%m/%Y")

    subtotal = random.choice([499.0, 999.0, 1499.0, 2499.0, 3999.0, None])
    discount = 0.0
    if promo == "SAVE10" and subtotal:
        discount = round(subtotal * 0.10, 2)
    elif promo == "FIRST50":
        discount = 50.0
    elif promo == "FLASH20" and subtotal:
        discount = round(subtotal * 0.20, 2)

    delivery_days = random.randint(1, 9)
    sla_breached = 1 if delivery_days > 6 else 0

    if sla_breached and i % 3 == 0:
        refund_amt = 0.0
    elif sla_breached and subtotal:
        refund_amt = round(subtotal * 0.15, 2)
    else:
        refund_amt = 0.0

    rows.append({
        "order_id": order_id,
        "customer_id": customer_id,
        "category": category,
        "channel": channel,
        "order_date": order_date,
        "promo_code": promo,
        "subtotal": subtotal,
        "discount": discount,
        "delivery_days": delivery_days,
        "sla_breached": sla_breached,
        "refund_amt": refund_amt,
    })

df = pd.DataFrame(rows)
df.to_csv("data/raw_ecommerce_orders.csv", index=False)
print("Saved data/raw_ecommerce_orders.csv with", len(df), "rows.")