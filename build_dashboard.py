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

sorted_cats = sorted(cat_rows, key=lambda x: float(x["estimated_leak"] or 0), reverse=True)
max_cat_leak = max((float(r["estimated_leak"] or 0) for r in sorted_cats), default=1.0) or 1.0

palette = ["#4f46e5", "#0ea5e9", "#f59e0b", "#10b981", "#ec4899", "#8b5cf6"]
cat_bars = []
for idx, r in enumerate(sorted_cats):
    leak_val = float(r["estimated_leak"] or 0)
    pct = max(4.0, (leak_val / max_cat_leak) * 100.0)
    color = palette[idx % len(palette)]
    cat_name = html.escape(r["category"])
    cat_bars.append(
        f'<div class="bar-item">'
        f'  <div class="bar-meta"><span>{cat_name}</span><strong>₹{leak_val:,.2f}</strong></div>'
        f'  <div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%;background:{color};"></div></div>'
        f'</div>'
    )
cat_bars_html = "\n".join(cat_bars)

table_rows = []
for r in leak_rows:
    cust_id = r["customer_id"].strip()
    is_churned = churn_map.get(cust_id, {}).get("churn_status") == "Churned"
    badge = (
        '<span class="pill pill-warn">Churned</span>'
        if is_churned
        else '<span class="pill pill-ok">Active</span>'
    )
    leak_amt = float(r["unlogged_refund_leak"] or 0)
    table_rows.append(
        "<tr>"
        f"<td>{badge}</td>"
        f"<td class='mono'>{html.escape(r['order_id'])}</td>"
        f"<td class='mono'>{html.escape(cust_id)}</td>"
        f"<td><span class='tag'>{html.escape(r['category'])}</span></td>"
        f"<td>{html.escape(r['channel'])}</td>"
        f"<td>{html.escape(r['order_date'])}</td>"
        f"<td class='num leak-amt'>₹{leak_amt:,.2f}</td>"
        "</tr>"
    )
table_rows_html = "\n".join(table_rows)

churn_rate = (churned_in_queue / len(leak_rows) * 100.0) if leak_rows else 0.0

doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>E-commerce Churn &amp; Revenue Leakage</title>
  <style>
    :root {{
      --bg: #f6f7fb;
      --surface: #ffffff;
      --ink: #0f172a;
      --muted: #64748b;
      --border: #e2e8f0;
      --indigo: #4f46e5;
      --emerald: #059669;
      --amber: #d97706;
      --rose: #e11d48;
      --shadow: 0 10px 30px -12px rgba(15, 23, 42, 0.12);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
      color: var(--ink);
      background:
        radial-gradient(900px 420px at 10% -5%, rgba(79, 70, 229, 0.12), transparent 60%),
        radial-gradient(760px 380px at 95% 0%, rgba(14, 165, 233, 0.12), transparent 55%),
        var(--bg);
      padding: 32px 20px 64px;
    }}
    .container {{ max-width: 1180px; margin: 0 auto; }}
    .hero {{
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end;
      gap: 16px; margin-bottom: 24px;
    }}
    .eyebrow {{
      display: inline-block; font-size: 12px; font-weight: 700; letter-spacing: 0.08em;
      text-transform: uppercase; color: var(--indigo);
      background: rgba(79, 70, 229, 0.1); padding: 6px 10px; border-radius: 999px;
    }}
    h1 {{ margin: 10px 0 6px; font-size: clamp(26px, 3.4vw, 38px); letter-spacing: -0.025em; }}
    .subtitle {{ margin: 0; color: var(--muted); font-size: 15px; }}
    .kpis {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px; margin-bottom: 24px;
    }}
    .card {{
      position: relative; overflow: hidden;
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 18px; padding: 20px 22px; box-shadow: var(--shadow);
    }}
    .card::before {{
      content: ""; position: absolute; inset: 0 0 auto 0; height: 4px;
      background: var(--accent, var(--indigo));
    }}
    .card.rev {{ --accent: var(--emerald); }}
    .card.leak {{ --accent: var(--rose); }}
    .card.churn {{ --accent: var(--amber); }}
    .label {{ font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }}
    .value {{ margin-top: 8px; font-size: 30px; font-weight: 800; letter-spacing: -0.02em; }}
    .meta {{ margin-top: 6px; font-size: 13px; color: var(--muted); }}
    .panel {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 18px; padding: 24px; box-shadow: var(--shadow); margin-bottom: 24px;
    }}
    .panel-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px; }}
    h2 {{ margin: 0; font-size: 18px; letter-spacing: -0.01em; }}
    .bar-item {{ margin-bottom: 14px; }}
    .bar-item:last-child {{ margin-bottom: 0; }}
    .bar-meta {{ display: flex; justify-content: space-between; font-size: 14px; margin-bottom: 6px; }}
    .bar-track {{ height: 10px; background: #eef2f7; border-radius: 999px; overflow: hidden; }}
    .bar-fill {{ height: 100%; border-radius: 999px; }}
    .table-wrap {{ overflow-x: auto; max-height: 540px; border: 1px solid var(--border); border-radius: 14px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    thead th {{
      position: sticky; top: 0; z-index: 1;
      background: #f8fafc; color: #334155; text-align: left;
      font-size: 12px; text-transform: uppercase; letter-spacing: 0.05em;
      padding: 12px 14px; border-bottom: 1px solid var(--border);
    }}
    tbody td {{ padding: 11px 14px; border-bottom: 1px solid #f1f5f9; white-space: nowrap; }}
    tbody tr:hover {{ background: #f8faff; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 13px; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .leak-amt {{ font-weight: 700; color: var(--rose); }}
    .tag {{ background: #eef2ff; color: #3730a3; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
    .pill {{ display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 700; }}
    .pill-warn {{ background: #fff1f2; color: #be123c; }}
    .pill-ok {{ background: #ecfdf5; color: #047857; }}
  </style>
</head>
<body>
  <main class="container">
    <header class="hero">
      <div>
        <span class="eyebrow">Revenue Intelligence Snapshot</span>
        <h1>E-commerce Churn &amp; Revenue Leakage</h1>
        <p class="subtitle">Static build generated from CSV exports — refund leaks, category pressure, and customer churn.</p>
      </div>
    </header>

    <section class="kpis">
      <div class="card">
        <div class="label">Tracked Orders</div>
        <div class="value">{len(leak_rows)}</div>
        <div class="meta">Leakage queue records</div>
      </div>
      <div class="card rev">
        <div class="label">Net Revenue</div>
        <div class="value">₹{net_revenue:,.0f}</div>
        <div class="meta">Across all categories</div>
      </div>
      <div class="card leak">
        <div class="label">Estimated Leak</div>
        <div class="value">₹{total_leak:,.2f}</div>
        <div class="meta">Unlogged SLA refund gap</div>
      </div>
      <div class="card churn">
        <div class="label">Churned Accounts</div>
        <div class="value">{churned_in_queue} / {len(leak_rows)}</div>
        <div class="meta">{churn_rate:.1f}% of queued orders</div>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>Leakage by Category</h2>
        <span class="meta">Ranked by estimated leak</span>
      </div>
      {cat_bars_html}
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>Leakage Queue</h2>
        <span class="meta">{len(leak_rows)} rows</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Customer State</th>
              <th>Order</th>
              <th>Customer</th>
              <th>Category</th>
              <th>Channel</th>
              <th>Date</th>
              <th class="num">Est. Leak</th>
            </tr>
          </thead>
          <tbody>
            {table_rows_html}
          </tbody>
        </table>
      </div>
    </section>
  </main>
</body>
</html>
"""

Path("index.html").write_text(doc, encoding="utf-8")
print("Wrote index.html successfully.")
