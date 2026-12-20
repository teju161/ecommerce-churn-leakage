import os
import sqlite3
import matplotlib.pyplot as plt
import pandas as pd

os.makedirs("outputs", exist_ok=True)

with sqlite3.connect("ecommerce_leakage.db") as conn:
    churn_counts = pd.read_sql_query(
        """
        SELECT churn_status, COUNT(*) AS customers
        FROM v_customer_churn
        GROUP BY churn_status;
        """,
        conn,
    )
    cat_summary = pd.read_sql_query(
        """
        SELECT category, estimated_leak, total_discounts
        FROM v_category_leakage_summary
        ORDER BY estimated_leak DESC;
        """,
        conn,
    )

fig, axes = plt.subplots(1, 2, figsize=(13, 5))

axes[0].bar(churn_counts["churn_status"], churn_counts["customers"])
axes[0].set_title("Customer Churn Segments (>60 Days Inactive)")
axes[0].set_ylabel("Customers")

axes[1].bar(cat_summary["category"], cat_summary["estimated_leak"])
axes[1].set_title("Estimated Revenue Leakage by Category (₹)")
axes[1].set_ylabel("Estimated Leak (₹)")
axes[1].tick_params(axis="x", rotation=20)

fig.tight_layout(pad=1.2)
fig.savefig("outputs/churn_and_leakage.png", dpi=150, bbox_inches="tight")
print(cat_summary.to_string(index=False))