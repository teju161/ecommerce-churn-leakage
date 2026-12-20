const INR = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const REVIEW_KEY = "leakage_reviewed_orders_v1";
const BAR_COLORS = ["#e11d48", "#d97706", "#2563eb", "#0d9488", "#7c3aed", "#059669"];

function parseCSV(text) {
  const lines = text.trim().split(/\r?\n/);
  const headers = lines[0].split(",");
  return lines.slice(1).map((line) => {
    const vals = line.split(",");
    return Object.fromEntries(headers.map((h, i) => [h, vals[i] ?? ""]));
  });
}

const state = {
  orders: [],
  leaks: [],
  churn: [],
  filteredLeaks: [],
  activeOrderId: null,
  reviewed: new Set(JSON.parse(localStorage.getItem(REVIEW_KEY) || "[]")),
};

function saveReviewed() {
  localStorage.setItem(REVIEW_KEY, JSON.stringify([...state.reviewed]));
}

async function loadData() {
  const [ordersTxt, leaksTxt, churnTxt] = await Promise.all([
    fetch("../data/exports/clean_orders.csv").then((r) => r.text()),
    fetch("../data/exports/revenue_leakage.csv").then((r) => r.text()),
    fetch("../data/exports/customer_churn.csv").then((r) => r.text()),
  ]);

  state.orders = parseCSV(ordersTxt);
  state.leaks = parseCSV(leaksTxt);
  state.churn = parseCSV(churnTxt);

  populateFilters();
  render();
}

function populateFilters() {
  const channelSel = document.getElementById("channelFilter");
  const catSel = document.getElementById("categoryFilter");
  const channels = [...new Set(state.orders.map((r) => r.channel).filter(Boolean))].sort();
  const categories = [...new Set(state.orders.map((r) => r.category).filter(Boolean))].sort();

  for (const ch of channels) channelSel.add(new Option(ch, ch));
  for (const cat of categories) catSel.add(new Option(cat, cat));
}

function matchesSearch(row, q) {
  if (!q) return true;
  return (
    (row.order_id || "").toLowerCase().includes(q) ||
    (row.customer_id || "").toLowerCase().includes(q) ||
    (row.category || "").toLowerCase().includes(q)
  );
}

function renderBars(leaks, activeCat) {
  const totals = {};
  for (const r of leaks) {
    const cat = r.category || "Other";
    totals[cat] = (totals[cat] || 0) + (Number(r.unlogged_refund_leak) || 0);
  }
  const entries = Object.entries(totals).sort((a, b) => b[1] - a[1]);
  const maxVal = entries[0]?.[1] || 1;
  const wrap = document.getElementById("liveBars");
  wrap.innerHTML = "";

  if (!entries.length) {
    wrap.innerHTML = `<p class="panel-sub">No leakage rows match the current filter.</p>`;
    return;
  }

  entries.forEach(([cat, val], idx) => {
    const pct = Math.max(4, Math.round((val / maxVal) * 100));
    const row = document.createElement("div");
    row.className = `bar-row${activeCat === cat ? " is-selected" : ""}`;
    row.innerHTML = `
      <div class="bar-label">${cat}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${pct}%; background:${BAR_COLORS[idx % BAR_COLORS.length]};"></div></div>
      <div class="bar-val">${INR.format(val)}</div>
    `;
    row.addEventListener("click", () => {
      const catSel = document.getElementById("categoryFilter");
      catSel.value = catSel.value === cat ? "ALL" : cat;
      render();
    });
    wrap.appendChild(row);
  });
}

function render() {
  const ch = document.getElementById("channelFilter").value;
  const cat = document.getElementById("categoryFilter").value;
  const q = document.getElementById("searchInput").value.trim().toLowerCase();
  const needsReviewOnly = document.getElementById("needsReviewOnly").checked;

  const orders = state.orders.filter(
    (r) => (ch === "ALL" || r.channel === ch) && (cat === "ALL" || r.category === cat) && matchesSearch(r, q)
  );
  const baseLeaks = state.leaks.filter(
    (r) => (ch === "ALL" || r.channel === ch) && (cat === "ALL" || r.category === cat) && matchesSearch(r, q)
  );
  const leaks = (needsReviewOnly ? baseLeaks.filter((r) => !state.reviewed.has(r.order_id)) : baseLeaks)
    .sort((a, b) => (Number(b.unlogged_refund_leak) || 0) - (Number(a.unlogged_refund_leak) || 0));

  state.filteredLeaks = leaks;

  const netRev = orders.reduce((acc, r) => acc + (Number(r.net_revenue) || 0), 0);
  const unreviewedLeakSum = baseLeaks
    .filter((r) => !state.reviewed.has(r.order_id))
    .reduce((acc, r) => acc + (Number(r.unlogged_refund_leak) || 0), 0);
  const reviewedInView = baseLeaks.filter((r) => state.reviewed.has(r.order_id)).length;
  const churnedCount = state.churn.filter((r) => r.churn_status === "Churned").length;

  document.getElementById("kpiOrders").textContent = orders.length.toLocaleString("en-IN");
  document.getElementById("kpiOrdersNote").textContent = `${leaks.length} shown in queue`;
  document.getElementById("kpiRevenue").textContent = INR.format(netRev);
  document.getElementById("kpiLeak").textContent = INR.format(unreviewedLeakSum);
  document.getElementById("kpiReviewedNote").textContent = `${reviewedInView} of ${baseLeaks.length} reviewed`;
  document.getElementById("kpiChurn").textContent = `${churnedCount} / ${state.churn.length}`;
  document.getElementById("rowCount").textContent = `${leaks.length} leak rows`;

  renderBars(baseLeaks, cat);

  const leakBody = document.querySelector("#leakTable tbody");
  leakBody.innerHTML = "";
  for (const row of leaks.slice(0, 200)) {
    const isDone = state.reviewed.has(row.order_id);
    const tr = document.createElement("tr");
    if (isDone) tr.classList.add("is-reviewed");
    tr.innerHTML = `
      <td><span class="badge ${isDone ? "badge-done" : "badge-open"}">${isDone ? "Reviewed" : "Needs Review"}</span></td>
      <td>${row.order_id}</td>
      <td>${row.customer_id}</td>
      <td>${row.category}</td>
      <td>${row.channel}</td>
      <td>${row.order_date}</td>
      <td><strong>${INR.format(Number(row.unlogged_refund_leak) || 0)}</strong></td>
    `;
    tr.addEventListener("click", () => openDialog(`Leak Order ${row.order_id}`, row, true));
    leakBody.appendChild(tr);
  }

  const churnBody = document.querySelector("#churnTable tbody");
  churnBody.innerHTML = "";
  const churnRows = state.churn.filter((r) => !q || (r.customer_id || "").toLowerCase().includes(q));
  for (const row of churnRows.slice(0, 200)) {
    const isChurned = row.churn_status === "Churned";
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${row.customer_id}</td>
      <td>${row.total_orders}</td>
      <td>${row.last_order_date}</td>
      <td>${row.days_since_last_order}</td>
      <td>${INR.format(Number(row.total_net_revenue) || 0)}</td>
      <td><span class="badge ${isChurned ? "badge-churn" : "badge-active"}">${row.churn_status}</span></td>
    `;
    tr.addEventListener("click", () => openDialog(`Customer ${row.customer_id}`, row, false));
    churnBody.appendChild(tr);
  }
}

function openDialog(title, record, isLeak) {
  const dlg = document.getElementById("rowDialog");
  const toggleBtn = document.getElementById("toggleReviewBtn");
  const badge = document.getElementById("dialogBadge");

  document.getElementById("dialogTitle").textContent = title;
  document.getElementById("dialogBody").textContent = JSON.stringify(record, null, 2);

  if (isLeak) {
    state.activeOrderId = record.order_id;
    const isDone = state.reviewed.has(record.order_id);
    badge.className = `badge ${isDone ? "badge-done" : "badge-open"}`;
    badge.textContent = isDone ? "Reviewed" : "Needs Review";
    toggleBtn.style.display = "inline-block";
    toggleBtn.textContent = isDone ? "Reopen Leak" : "Mark as Reviewed";
  } else {
    state.activeOrderId = null;
    badge.className = `badge ${record.churn_status === "Churned" ? "badge-churn" : "badge-active"}`;
    badge.textContent = record.churn_status;
    toggleBtn.style.display = "none";
  }
  dlg.showModal();
}

document.getElementById("toggleReviewBtn").addEventListener("click", () => {
  if (!state.activeOrderId) return;
  if (state.reviewed.has(state.activeOrderId)) {
    state.reviewed.delete(state.activeOrderId);
  } else {
    state.reviewed.add(state.activeOrderId);
  }
  saveReviewed();
  document.getElementById("rowDialog").close();
  render();
});

document.getElementById("clearReviewsBtn").addEventListener("click", () => {
  state.reviewed.clear();
  saveReviewed();
  render();
});

document.getElementById("exportBtn").addEventListener("click", () => {
  const rows = state.filteredLeaks;
  if (!rows.length) return;
  const headers = Object.keys(rows[0]);
  const csv = [
    headers.join(","),
    ...rows.map((r) => headers.map((h) => `"${String(r[h] ?? "").replace(/"/g, '""')}"`).join(",")),
  ].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "filtered_revenue_leakage.csv";
  a.click();
  URL.revokeObjectURL(url);
});

document.getElementById("channelFilter").addEventListener("change", render);
document.getElementById("categoryFilter").addEventListener("change", render);
document.getElementById("searchInput").addEventListener("input", render);
document.getElementById("needsReviewOnly").addEventListener("change", render);
document.getElementById("resetBtn").addEventListener("click", () => {
  document.getElementById("channelFilter").value = "ALL";
  document.getElementById("categoryFilter").value = "ALL";
  document.getElementById("searchInput").value = "";
  document.getElementById("needsReviewOnly").checked = false;
  render();
});

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`view-${btn.dataset.tab}`).classList.add("active");
  });
});

loadData().catch((err) => {
  document.querySelector(".container").prepend(
    Object.assign(document.createElement("p"), {
      textContent: `Could not load CSV exports (${err.message}). Make sure python -m http.server 8000 is running from the project root.`,
    })
  );
});
