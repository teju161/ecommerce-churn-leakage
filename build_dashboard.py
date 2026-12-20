import csv
import html
from pathlib import Path

base = Path("data/exports")

with (base / "category_summary.csv").open(newline="", encoding="utf-8-sig") as f:
    cat_rows = list(csv.DictReader(f))
net_revenue = sum(float(r["net_revenue"] or 0) for r in cat_rows)

with (base / "customer_churn.csv").open(newline="", encoding="utf-8-sig") as f:
    churn_map = {r["customer_id"].strip(): r for r in csv.DictReader(f)}

with (base / "revenue_leakage.csv").open(newline="", encoding="utf-8-sig") as f:
    leak_rows = list(csv.DictReader(f))

total_leak = sum(float(r["unlogged_refund_leak"] or 0) for r in leak_rows)
churned_in_queue = sum(
    1 for r in leak_rows
    if churn_map.get(r["customer_id"].strip(), {}).get("churn_status") == "Churned"
)

cat_bars = "\n".join(
    f'<div class="bar-row"><span>{html.escape(r["category"])}</span>'
    f'<strong>₹{float(r["estimated_leak"] or 0):,.2f}</strong></div>'
    for r in sorted(cat_rows, key=lambda x: float(x["estimated_leak"] or 0), reverse=True)
)

table_rows = "\n".join(
    "<tr>"
    f"<td>{html.escape(r['order_id'])}</td>"
    f"<td>{html.escape(r['customer_id'])}</td>"
    f"<td>{html.escape(r['category'])}</td>"
    f"<td>{html.escape(r['channel'])}</td>"
    f"<td>{html.escape(r['order_date'])}</td>"
    f"<td>₹{float(r['unlogged_refund_leak'] or 0):,.2f}</td>"
    "</tr>"
    for r in leak_rows
)

doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>E-commerce Churn &amp; Revenue Leakage</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <main class="container">
    <h1>E-commerce Churn &amp; Revenue Leakage</h1>
    <section class="kpis">
      <div class="card"><span>Orders</span><strong>{len(leak_rows)}</strong></div>
      <div class="card"><span>Net Revenue</span><strong>₹{net_revenue:,.0f}</strong></div>
      <div class="card"><span>Est. Leak</span><strong>₹{total_leak:,.2f}</strong></div>
      <div class="card"><span>Churned</span><strong>{churned_in_queue} / {len(leak_rows)}</strong></div>
    </section>
    <section class="panel">
      <h2>Leakage by Category</h2>
      {cat_bars}
    </section>
    <section class="panel">
      <h2>Leakage Queue ({len(leak_rows)} rows)</h2>
      <table>
        <thead>
          <tr><th>Order</th><th>Customer</th><th>Category</th><th>Channel</th><th>Date</th><th>Est. Leak</th></tr>
        </thead>
        <tbody>
          {table_rows}
        </tbody>
      </table>
    </section>
  </main>
</body>
</html>
"""

Path("index.html").write_text(doc, encoding="utf-8")
print("Wrote index.html successfully.")
