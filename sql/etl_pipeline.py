import os
import sqlite3
import pandas as pd

DB_PATH = "ecommerce_leakage.db"
os.makedirs("data/exports", exist_ok=True)

# 1. Extract
df = pd.read_csv("data/raw_ecommerce_orders.csv")

# 2. Clean & Transform
df["order_date"] = pd.to_datetime(
    df["order_date"], format="mixed", dayfirst=True, errors="coerce"
).dt.strftime("%Y-%m-%d")

# Fill missing subtotals with category median (avoids skew from outliers)
df["subtotal"] = df.groupby("category")["subtotal"].transform(
    lambda s: s.fillna(s.median())
)

# Recalculate discount safely if subtotal was missing during generation
mask_flash = (df["promo_code"] == "FLASH20") & (df["discount"] == 0)
df.loc[mask_flash, "discount"] = (df.loc[mask_flash, "subtotal"] * 0.20).round(2)

mask_save = (df["promo_code"] == "SAVE10") & (df["discount"] == 0)
df.loc[mask_save, "discount"] = (df.loc[mask_save, "subtotal"] * 0.10).round(2)

df["net_revenue"] = (df["subtotal"] - df["discount"] - df["refund_amt"]).clip(lower=0)

# 3. Load into SQLite & run audit views
with sqlite3.connect(DB_PATH) as conn:
    df.to_sql("orders", conn, if_exists="replace", index=False)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_category ON orders(category);")

    with open("sql/leakage_views.sql", "r", encoding="utf-8") as f:
        conn.executescript(f.read())

    churn_df = pd.read_sql_query("SELECT * FROM v_customer_churn;", conn)
    leaks_df = pd.read_sql_query("SELECT * FROM v_revenue_leakage;", conn)
    cat_summary_df = pd.read_sql_query("SELECT * FROM v_category_leakage_summary;", conn)

# 4. Export clean tables for Power BI & web dashboard
df.to_csv("data/exports/clean_orders.csv", index=False)
churn_df.to_csv("data/exports/customer_churn.csv", index=False)
leaks_df.to_csv("data/exports/revenue_leakage.csv", index=False)
cat_summary_df.to_csv("data/exports/category_summary.csv", index=False)

churn_count = (churn_df["churn_status"] == "Churned").sum()
print(
    f"Orders: {len(df)} | Churned customers: {churn_count}/{len(churn_df)} | "
    f"Leak orders: {len(leaks_df)} | Est. leak: ₹{leaks_df['unlogged_refund_leak'].sum():,.2f}"
)