import csv
import html
import json
from pathlib import Path

base = Path("data/exports")

def load_csv(path: Path, required_cols: set[str]) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required CSV: {path}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = set(reader.fieldnames or [])
        missing = required_cols - headers
        if missing:
            raise ValueError(f"{path} is missing columns: {sorted(missing)}")
        return list(reader)

cat_rows = load_csv(
    base / "category_summary.csv",
    {"category", "net_revenue", "estimated_leak", "total_orders"},
)
churn_rows = load_csv(
    base / "customer_churn.csv",
    {"customer_id", "churn_status"},
)
leak_rows = load_csv(
    base / "revenue_leakage.csv",
    {"order_id", "customer_id", "category", "channel", "order_date", "unlogged_refund_leak"},
)

net_revenue = sum(float(r.get("net_revenue") or 0) for r in cat_rows)
churn_map = {
    (r.get("customer_id") or "").strip(): r
    for r in churn_rows
    if (r.get("customer_id") or "").strip()
}

total_leak = sum(float(r.get("unlogged_refund_leak") or 0) for r in leak_rows)
churned_in_queue = sum(
    1
    for r in leak_rows
    if (churn_map.get((r.get("customer_id") or "").strip(), {}).get("churn_status") or "").strip() == "Churned"
)

sorted_cats = sorted(cat_rows, key=lambda x: float(x.get("estimated_leak") or 0), reverse=True)
max_cat_leak = max((float(r.get("estimated_leak") or 0) for r in sorted_cats), default=1.0) or 1.0

categories_payload = [
    {
        "category": (r.get("category") or "Other").strip() or "Other",
        "leak": round(float(r.get("estimated_leak") or 0), 2),
        "revenue": round(float(r.get("net_revenue") or 0), 2),
        "orders": int(float(r.get("total_orders") or 0)),
        "pct": round(max(4.0, (float(r.get("estimated_leak") or 0) / max_cat_leak) * 100.0), 1),
    }
    for r in sorted_cats
]

orders_payload = []
for r in leak_rows:
    cust_id = (r.get("customer_id") or "").strip()
    churn_info = churn_map.get(cust_id, {})
    is_churned = (churn_info.get("churn_status") or "").strip() == "Churned"
    raw_idle = churn_info.get("days_since_last_order")
    try:
        days_idle = max(0, int(float(raw_idle))) if raw_idle not in (None, "") else 0
    except ValueError:
        days_idle = 0

    orders_payload.append({
        "state": "Churned" if is_churned else "Active",
        "order": (r.get("order_id") or "").strip(),
        "customer": cust_id,
        "category": (r.get("category") or "Other").strip() or "Other",
        "channel": (r.get("channel") or "").strip(),
        "date": (r.get("order_date") or "").strip(),
        "leak": round(float(r.get("unlogged_refund_leak") or 0), 2),
        "days_idle": days_idle,
    })

churn_rate = (churned_in_queue / len(leak_rows) * 100.0) if leak_rows else 0.0
top_cat = categories_payload[0]["category"] if categories_payload else "N/A"
top_leak = categories_payload[0]["leak"] if categories_payload else 0.0

data_json = json.dumps({
    "orders_count": len(leak_rows),
    "net_revenue": round(net_revenue, 2),
    "total_leak": round(total_leak, 2),
    "churned_count": churned_in_queue,
    "churn_rate": round(churn_rate, 1),
    "top_category": top_cat,
    "top_leak": round(top_leak, 2),
    "categories": categories_payload,
    "orders": orders_payload,
}).replace("</", "<\\/")

doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>E-commerce Churn &amp; Revenue Leakage</title>
  <style>
    :root {{
      --bg: #f4f6fb;
      --surface: #ffffff;
      --surface-2: #f8fafc;
      --ink: #0f172a;
      --muted: #64748b;
      --border: #e2e8f0;
      --indigo: #4f46e5;
      --emerald: #059669;
      --amber: #d97706;
      --rose: #e11d48;
      --shadow: 0 12px 32px -14px rgba(15, 23, 42, 0.14);
    }}
    body.dark {{
      --bg: #090d1a;
      --surface: #11182c;
      --surface-2: #17203a;
      --ink: #f8fafc;
      --muted: #94a3b8;
      --border: #24304d;
      --shadow: 0 14px 36px -14px rgba(0, 0, 0, 0.55);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
      color: var(--ink);
      background:
        radial-gradient(920px 440px at 8% -6%, rgba(79, 70, 229, 0.16), transparent 60%),
        radial-gradient(780px 400px at 96% 0%, rgba(14, 165, 233, 0.14), transparent 55%),
        var(--bg);
      padding: 28px 18px 64px;
      transition: background 0.2s ease, color 0.2s ease;
    }}
    .container {{ max-width: 1220px; margin: 0 auto; }}
    .hero {{
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end;
      gap: 16px; margin-bottom: 22px;
    }}
    .eyebrow {{
      display: inline-flex; align-items: center; gap: 8px;
      font-size: 12px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
      color: var(--indigo); background: rgba(79, 70, 229, 0.12);
      padding: 6px 12px; border-radius: 999px;
    }}
    h1 {{ margin: 10px 0 6px; font-size: clamp(26px, 3.4vw, 38px); letter-spacing: -0.025em; }}
    .subtitle {{ margin: 0; color: var(--muted); font-size: 14px; }}
    .toolbar {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
    .btn {{
      border: 1px solid var(--border); background: var(--surface); color: var(--ink);
      padding: 9px 14px; border-radius: 12px; font-size: 13px; font-weight: 600;
      cursor: pointer; transition: all 0.15s ease;
    }}
    .btn:hover {{ border-color: var(--indigo); transform: translateY(-1px); }}
    .btn.active {{ background: var(--indigo); color: #fff; border-color: var(--indigo); }}
    .alert-banner {{
      display: none; margin-bottom: 18px; padding: 12px 16px; border-radius: 12px;
      border: 1px solid rgba(225, 29, 72, 0.35); background: rgba(225, 29, 72, 0.1);
      color: var(--rose); font-size: 13.5px; font-weight: 600;
    }}
    .kpis {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px; margin-bottom: 20px;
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
    .label {{ font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }}
    .value {{ margin-top: 8px; font-size: 30px; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; }}
    .meta {{ margin-top: 6px; font-size: 13px; color: var(--muted); }}
    .grid-2 {{ display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 18px; margin-bottom: 20px; }}
    @media (max-width: 900px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
    .panel {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 18px; padding: 22px; box-shadow: var(--shadow); margin-bottom: 20px;
    }}
    .panel-head {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 16px; }}
    h2 {{ margin: 0; font-size: 18px; letter-spacing: -0.01em; }}
    .bar-btn {{
      width: 100%; text-align: left; background: transparent; border: 1px solid transparent;
      border-radius: 12px; padding: 8px 10px; cursor: pointer; color: var(--ink); margin-bottom: 6px;
    }}
    .bar-btn:hover, .bar-btn.active {{ background: var(--surface-2); border-color: var(--indigo); }}
    .bar-meta {{ display: flex; justify-content: space-between; font-size: 14px; margin-bottom: 6px; }}
    .bar-track {{ height: 10px; background: rgba(148, 163, 184, 0.2); border-radius: 999px; overflow: hidden; }}
    .bar-fill {{ height: 100%; border-radius: 999px; }}
    .callout {{
      background: var(--surface-2); border: 1px solid var(--border); border-radius: 14px;
      padding: 14px 16px; margin-bottom: 12px;
    }}
    .callout strong {{ display: block; font-size: 14px; margin-bottom: 4px; }}
    .callout span {{ font-size: 13px; color: var(--muted); }}
    .controls {{
      display: grid; grid-template-columns: 1.5fr repeat(3, minmax(140px, 1fr)) auto;
      gap: 10px; margin-bottom: 14px;
    }}
    @media (max-width: 900px) {{ .controls {{ grid-template-columns: 1fr 1fr; }} }}
    .input, .select {{
      width: 100%; padding: 10px 12px; border-radius: 12px;
      border: 1px solid var(--border); background: var(--surface-2); color: var(--ink); font-size: 13px;
    }}
    .table-wrap {{ overflow: auto; max-height: 520px; border: 1px solid var(--border); border-radius: 14px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
    thead th {{
      position: sticky; top: 0; z-index: 1; background: var(--surface-2); color: var(--muted);
      text-align: left; font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.06em;
      padding: 12px 14px; border-bottom: 1px solid var(--border);
    }}
    tbody td {{ padding: 11px 14px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
    tbody tr:hover {{ background: var(--surface-2); }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12.5px; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .leak-amt {{ font-weight: 700; color: var(--rose); }}
    .tag {{ background: rgba(79, 70, 229, 0.12); color: var(--indigo); padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
    .pill {{ display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; }}
    .pill-warn {{ background: rgba(225, 29, 72, 0.14); color: var(--rose); }}
    .pill-ok {{ background: rgba(5, 150, 105, 0.14); color: var(--emerald); }}
    body.ops .insights-panel {{ display: none; }}
  </style>
</head>
<body>
  <main class="container">
    <header class="hero">
      <div>
        <span class="eyebrow">Revenue &amp; Churn Studio</span>
        <h1>E-commerce Churn &amp; Revenue Leakage</h1>
        <p class="subtitle">Embedded CSV build — interactive search, sorting, category drill-down, and view modes.</p>
      </div>
      <div class="toolbar">
        <button class="btn active" id="modeExec" type="button">Executive Model</button>
        <button class="btn" id="modeOps" type="button">Ops Queue</button>
        <button class="btn" id="toggleTheme" type="button">Dark Mode</button>
        <button class="btn" id="exportCsv" type="button">Export View CSV</button>
      </div>
    </header>

    <div class="alert-banner" id="errorBanner" role="alert"></div>

    <section class="kpis">
      <div class="card">
        <div class="label">Visible Orders</div>
        <div class="value" id="kpiOrders">{len(leak_rows)}</div>
        <div class="meta" id="kpiOrdersMeta">of {len(leak_rows)} total leakage records</div>
      </div>
      <div class="card rev">
        <div class="label">Net Revenue</div>
        <div class="value" id="kpiRevenue">₹{net_revenue:,.0f}</div>
        <div class="meta">Across all product categories</div>
      </div>
      <div class="card leak">
        <div class="label">Filtered Leak</div>
        <div class="value" id="kpiLeak">₹{total_leak:,.2f}</div>
        <div class="meta">Total unlogged SLA refund gap</div>
      </div>
      <div class="card churn">
        <div class="label">Churned Accounts</div>
        <div class="value" id="kpiChurn">{churned_in_queue} / {len(leak_rows)}</div>
        <div class="meta" id="kpiChurnMeta">{churn_rate:.1f}% churned in view</div>
      </div>
    </section>

    <section class="grid-2 insights-panel">
      <div class="panel" style="margin-bottom:0;">
        <div class="panel-head">
          <h2>Leakage by Category</h2>
          <span class="meta" id="catHint">Click a bar to filter</span>
        </div>
        <div id="catBars"></div>
      </div>
      <div class="panel" style="margin-bottom:0;">
        <div class="panel-head">
          <h2>Priority Model Notes</h2>
          <span class="meta">Auto-ranked</span>
        </div>
        <div class="callout">
          <strong>1. Highest-Leak Category</strong>
          <span>{html.escape(top_cat)} leads estimated leakage at ₹{top_leak:,.2f}.</span>
        </div>
        <div class="callout">
          <strong>2. Retention Exposure</strong>
          <span>{churned_in_queue} of {len(leak_rows)} queued orders belong to churned customers ({churn_rate:.1f}%).</span>
        </div>
        <div class="callout">
          <strong>3. Audit Workflow</strong>
          <span>Filter by category or churn status, sort by leak amount, then export the slice.</span>
        </div>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>Leakage Queue</h2>
        <span class="meta" id="queueCount">{len(leak_rows)} rows</span>
      </div>
      <div class="controls">
        <input class="input" id="searchInput" type="search" placeholder="Search order ID, customer ID, or channel...">
        <select class="select" id="categoryFilter"><option value="">All Categories</option></select>
        <select class="select" id="stateFilter">
          <option value="">All Customer States</option>
          <option value="Churned">Churned Only</option>
          <option value="Active">Active Only</option>
        </select>
        <select class="select" id="sortSelect">
          <option value="leak-desc">Sort: Leak (High → Low)</option>
          <option value="leak-asc">Sort: Leak (Low → High)</option>
          <option value="date-desc">Sort: Date (Newest)</option>
          <option value="date-asc">Sort: Date (Oldest)</option>
          <option value="state-desc">Sort: Churned First</option>
        </select>
        <button class="btn" id="resetBtn" type="button">Reset</button>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>State</th>
              <th>Order</th>
              <th>Customer</th>
              <th>Category</th>
              <th>Channel</th>
              <th>Date</th>
              <th class="num">Est. Leak</th>
            </tr>
          </thead>
          <tbody id="queueBody"></tbody>
        </table>
      </div>
    </section>
  </main>

  <script id="dashboard-data" type="application/json">{data_json}</script>
  <script>
    const escapeHtml = (v) => String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

    const csvCell = (v) => `"${{String(v ?? "").replace(/"/g, '""')}}"`;

    const showBanner = (msg) => {{
      const el = document.getElementById("errorBanner");
      if (!el) return;
      el.textContent = msg;
      el.style.display = "block";
    }};

    let DATA = null;
    try {{
      DATA = JSON.parse(document.getElementById("dashboard-data").textContent);
    }} catch (err) {{
      showBanner("Embedded dashboard JSON failed to parse: " + err.message);
    }}

    if (DATA) {{
      const palette = ["#4f46e5", "#0ea5e9", "#f59e0b", "#10b981", "#ec4899", "#8b5cf6"];
      const state = {{ q: "", category: "", customerState: "", sort: "leak-desc" }};

      const searchInput = document.getElementById("searchInput");
      const categoryFilter = document.getElementById("categoryFilter");
      const stateFilter = document.getElementById("stateFilter");
      const sortSelect = document.getElementById("sortSelect");
      const queueBody = document.getElementById("queueBody");
      const catBars = document.getElementById("catBars");

      DATA.categories.forEach((c) => {{
        const opt = document.createElement("option");
        opt.value = c.category;
        opt.textContent = c.category;
        categoryFilter.appendChild(opt);
      }});

      const fmtINR = (n) => "₹" + Number(n || 0).toLocaleString("en-IN", {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});

      function renderCategories() {{
        catBars.innerHTML = "";
        DATA.categories.forEach((c, i) => {{
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "bar-btn" + (state.category === c.category ? " active" : "");
          const color = palette[i % palette.length];
          const pct = Number(c.pct) || 0;
          btn.innerHTML = `
            <div class="bar-meta"><span>${{escapeHtml(c.category)}}</span><strong>${{fmtINR(c.leak)}}</strong></div>
            <div class="bar-track"><div class="bar-fill" style="width:${{pct}}%;background:${{color}};"></div></div>
          `;
          btn.addEventListener("click", () => {{
            state.category = state.category === c.category ? "" : c.category;
            categoryFilter.value = state.category;
            render();
          }});
          catBars.appendChild(btn);
        }});
      }}

      function filteredRows() {{
        const q = state.q.trim().toLowerCase();
        const rows = DATA.orders.filter((r) => {{
          if (state.category && r.category !== state.category) return false;
          if (state.customerState && r.state !== state.customerState) return false;
          if (q && ![r.order, r.customer, r.channel, r.category].some((v) => String(v || "").toLowerCase().includes(q))) return false;
          return true;
        }});
        const sorters = {{
          "leak-desc": (a, b) => b.leak - a.leak,
          "leak-asc": (a, b) => a.leak - b.leak,
          "date-desc": (a, b) => String(b.date).localeCompare(String(a.date)),
          "date-asc": (a, b) => String(a.date).localeCompare(String(b.date)),
          "state-desc": (a, b) => String(b.state).localeCompare(String(a.state)) || (b.leak - a.leak),
        }};
        return [...rows].sort(sorters[state.sort] || sorters["leak-desc"]);
      }}

      function render() {{
        renderCategories();
        const rows = filteredRows();
        const leakSum = rows.reduce((s, r) => s + Number(r.leak || 0), 0);
        const churned = rows.filter((r) => r.state === "Churned").length;
        const rate = rows.length ? ((churned / rows.length) * 100).toFixed(1) : "0.0";

        document.getElementById("kpiOrders").textContent = String(rows.length);
        document.getElementById("kpiOrdersMeta").textContent = `of ${{DATA.orders_count}} total leakage records`;
        document.getElementById("kpiLeak").textContent = fmtINR(leakSum);
        document.getElementById("kpiChurn").textContent = `${{churned}} / ${{rows.length}}`;
        document.getElementById("kpiChurnMeta").textContent = `${{rate}}% churned in view`;
        document.getElementById("queueCount").textContent = `${{rows.length}} rows`;

        queueBody.innerHTML = rows.map((r) => {{
          const pill = r.state === "Churned"
            ? '<span class="pill pill-warn">Churned</span>'
            : '<span class="pill pill-ok">Active</span>';
          return `<tr>
            <td>${{pill}}</td>
            <td class="mono">${{escapeHtml(r.order)}}</td>
            <td class="mono">${{escapeHtml(r.customer)}}</td>
            <td><span class="tag">${{escapeHtml(r.category)}}</span></td>
            <td>${{escapeHtml(r.channel)}}</td>
            <td>${{escapeHtml(r.date)}}</td>
            <td class="num leak-amt">${{fmtINR(r.leak)}}</td>
          </tr>`;
        }}).join("") || '<tr><td colspan="7" style="text-align:center;padding:24px;">No matching rows.</td></tr>';
      }}

      searchInput.addEventListener("input", (e) => {{ state.q = e.target.value; render(); }});
      categoryFilter.addEventListener("change", (e) => {{ state.category = e.target.value; render(); }});
      stateFilter.addEventListener("change", (e) => {{ state.customerState = e.target.value; render(); }});
      sortSelect.addEventListener("change", (e) => {{ state.sort = e.target.value; render(); }});

      document.getElementById("resetBtn").addEventListener("click", () => {{
        state.q = ""; state.category = ""; state.customerState = ""; state.sort = "leak-desc";
        searchInput.value = ""; categoryFilter.value = ""; stateFilter.value = ""; sortSelect.value = "leak-desc";
        render();
      }});

      document.getElementById("modeExec").addEventListener("click", () => {{
        document.body.classList.remove("ops");
        document.getElementById("modeExec").classList.add("active");
        document.getElementById("modeOps").classList.remove("active");
      }});
      document.getElementById("modeOps").addEventListener("click", () => {{
        document.body.classList.add("ops");
        document.getElementById("modeOps").classList.add("active");
        document.getElementById("modeExec").classList.remove("active");
      }});
      document.getElementById("toggleTheme").addEventListener("click", (e) => {{
        document.body.classList.toggle("dark");
        e.target.textContent = document.body.classList.contains("dark") ? "Light Mode" : "Dark Mode";
      }});
      document.getElementById("exportCsv").addEventListener("click", () => {{
        const rows = filteredRows();
        const header = "state,order_id,customer_id,category,channel,order_date,est_leak,days_idle";
        const lines = rows.map((r) => [
          r.state, r.order, r.customer, r.category, r.channel, r.date, r.leak, r.days_idle
        ].map(csvCell).join(","));
        const blob = new Blob([[header, ...lines].join("\n")], {{ type: "text/csv;charset=utf-8;" }});
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "filtered_leakage_queue.csv";
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }});

      render();
    }}
  </script>
</body>
</html>
"""

Path("index.html").write_text(doc, encoding="utf-8")
print("Wrote index.html successfully.")
