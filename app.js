const STORAGE_KEY = "leakage_reviewed_orders_v1";

const state = {
  leakRows: [],
  churnRows: [],
  categoryRows: [],
  search: "",
  channel: "ALL",
  category: "ALL",
  needsReviewOnly: false,
  activeTab: "leakage",
  selectedOrderId: null,
  reviewed: new Set(loadReviewed()),
};

function loadReviewed() {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(raw) ? raw : [];
  } catch {
    return [];
  }
}

function saveReviewed() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify([...state.reviewed]));
  } catch {
    // Ignore storage quota / privacy mode errors
  }
}

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let inQuotes = false;

  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    const next = text[i + 1];

    if (inQuotes) {
      if (ch === '"' && next === '"') {
        field += '"';
        i += 1;
      } else if (ch === '"') {
        inQuotes = false;
      } else {
        field += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      row.push(field);
      field = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && next === "\n") i += 1;
      row.push(field);
      if (row.some((cell) => cell.trim() !== "")) rows.push(row);
      row = [];
      field = "";
    } else {
      field += ch;
    }
  }
  if (field.length > 0 || row.length > 0) {
    row.push(field);
    if (row.some((cell) => cell.trim() !== "")) rows.push(row);
  }

  if (!rows.length) return [];
  const headers = rows[0].map((h) => h.trim().toLowerCase().replace(/\s+/g, "_"));
  return rows.slice(1).map((cells) => {
    const obj = {};
    headers.forEach((h, idx) => {
      obj[h] = (cells[idx] ?? "").trim();
    });
    return obj;
  });
}

function toNum(val) {
  if (val === undefined || val === null) return 0;
  const cleaned = String(val).replace(/[₹,\s]/g, "");
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : 0;
}

function fmtCurrency(n) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: n % 1 === 0 ? 0 : 2,
  }).format(n);
}

function pick(row, keys, fallback = "") {
  for (const k of keys) {
    if (row[k] !== undefined && row[k] !== "") return row[k];
  }
  return fallback;
}

async function fetchCsv(path) {
  const res = await fetch(path, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch ${path} (${res.status})`);
  return parseCsv(await res.text());
}

function normalizeLeakRows(raw) {
  return raw.map((r, idx) => {
    const orderId = pick(r, ["order_id", "order", "id"], `ROW-${idx + 1}`);
    const leak = toNum(pick(r, ["unlogged_refund_leak", "expected_sla_refund", "estimated_leak", "est_leak"], 0));
    return {
      raw: r,
      order_id: orderId,
      customer_id: pick(r, ["customer_id", "customer", "user_id"], "—"),
      category: pick(r, ["category", "product_category"], "Other"),
      channel: pick(r, ["channel", "sales_channel"], "Unknown"),
      order_date: pick(r, ["order_date", "date"], "—"),
      subtotal: toNum(r.subtotal),
      discount: toNum(r.discount),
      refund_amt: toNum(r.refund_amt),
      expected_sla_refund: toNum(r.expected_sla_refund),
      unlogged_refund_leak: leak,
    };
  });
}

function normalizeChurnRows(raw) {
  return raw.map((r) => ({
    raw: r,
    customer_id: pick(r, ["customer_id", "customer"], "—"),
    total_orders: toNum(pick(r, ["total_orders", "orders"], 0)),
    last_order_date: pick(r, ["last_order_date", "last_order"], "—"),
    days_since_last_order: toNum(pick(r, ["days_since_last_order", "days_idle"], 0)),
    total_net_revenue: toNum(pick(r, ["total_net_revenue", "net_revenue"], 0)),
    churn_status: pick(r, ["churn_status", "status"], "Active"),
  }));
}

function normalizeCategoryRows(raw) {
  return raw.map((r) => ({
    raw: r,
    category: pick(r, ["category"], "Other"),
    total_orders: toNum(r.total_orders),
    gross_subtotal: toNum(r.gross_subtotal),
    total_discounts: toNum(r.total_discounts),
    net_revenue: toNum(r.net_revenue),
    leak_orders: toNum(r.leak_orders),
    estimated_leak: toNum(r.estimated_leak),
  }));
}

function getFilteredLeakRows() {
  const q = state.search.trim().toLowerCase();
  return state.leakRows.filter((r) => {
    if (state.channel !== "ALL" && r.channel !== state.channel) return false;
    if (state.category !== "ALL" && r.category !== state.category) return false;
    if (state.needsReviewOnly && state.reviewed.has(r.order_id)) return false;
    if (q) {
      const hay = `${r.order_id} ${r.customer_id} ${r.category} ${r.channel}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function populateSelects() {
  const channelSel = document.getElementById("channelFilter");
  const categorySel = document.getElementById("categoryFilter");
  if (!channelSel || !categorySel) return;

  const channels = [...new Set(state.leakRows.map((r) => r.channel))].sort();
  const categories = [
    ...new Set([
      ...state.leakRows.map((r) => r.category),
      ...state.categoryRows.map((r) => r.category),
    ]),
  ].sort();

  channelSel.innerHTML = '<option value="ALL">All channels</option>' +
    channels.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
  categorySel.innerHTML = '<option value="ALL">All categories</option>' +
    categories.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderBars() {
  const host = document.getElementById("liveBars");
  if (!host) return;

  const totals = new Map();
  for (const r of state.leakRows) {
    totals.set(r.category, (totals.get(r.category) || 0) + r.unlogged_refund_leak);
  }
  const entries = [...totals.entries()].sort((a, b) => b[1] - a[1]);
  const maxVal = Math.max(...entries.map(([, v]) => v), 1);
  const palette = ["#2563eb", "#0d9488", "#d97706", "#e11d48", "#7c3aed", "#059669"];

  host.innerHTML = entries.map(([cat, val], idx) => {
    const pct = Math.max((val / maxVal) * 100, val > 0 ? 4 : 0);
    const selected = state.category === cat ? " is-selected" : "";
    const color = palette[idx % palette.length];
    return `
      <div class="bar-row${selected}" data-category="${escapeHtml(cat)}">
        <span class="bar-label">${escapeHtml(cat)}</span>
        <div class="bar-track">
          <div class="bar-fill" style="width:${pct.toFixed(1)}%;background:${color};"></div>
        </div>
        <span class="bar-val">${fmtCurrency(val)}</span>
      </div>
    `;
  }).join("");

  host.querySelectorAll(".bar-row").forEach((el) => {
    el.addEventListener("click", () => {
      const cat = el.dataset.category;
      state.category = state.category === cat ? "ALL" : cat;
      const sel = document.getElementById("categoryFilter");
      if (sel) sel.value = state.category;
      render();
    });
  });
}

function renderKpis(filtered) {
  const totalLeak = filtered.reduce((sum, r) => sum + r.unlogged_refund_leak, 0);
  const reviewedCount = filtered.filter((r) => state.reviewed.has(r.order_id)).length;
  const unreviewedLeak = filtered
    .filter((r) => !state.reviewed.has(r.order_id))
    .reduce((sum, r) => sum + r.unlogged_refund_leak, 0);

  const netRev = state.category === "ALL"
    ? state.categoryRows.reduce((sum, r) => sum + r.net_revenue, 0)
    : state.categoryRows
        .filter((r) => r.category === state.category)
        .reduce((sum, r) => sum + r.net_revenue, 0);

  const churnedCount = state.churnRows.filter(
    (r) => r.churn_status.toLowerCase().includes("churn") || r.days_since_last_order >= 60
  ).length;

  setText("kpiOrders", String(filtered.length));
  setText("kpiOrdersNote", `${filtered.length} shown in queue`);
  setText("kpiRevenue", fmtCurrency(netRev));
  setText("kpiLeak", fmtCurrency(unreviewedLeak));
  setText("kpiReviewedNote", `${reviewedCount} of ${filtered.length} reviewed (total ${fmtCurrency(totalLeak)})`);
  setText("kpiChurn", `${churnedCount} / ${state.churnRows.length}`);
  setText("rowCount", `${filtered.length} leak rows`);
}

function renderLeakTable(filtered) {
  const tbody = document.querySelector("#leakTable tbody");
  if (!tbody) return;

  tbody.innerHTML = filtered.map((r) => {
    const isReviewed = state.reviewed.has(r.order_id);
    const badgeClass = isReviewed ? "badge-done" : "badge-open";
    const statusLabel = isReviewed ? "Reviewed" : "Needs Review";
    return `
      <tr class="${isReviewed ? "is-reviewed" : ""}" data-order="${escapeHtml(r.order_id)}">
        <td><span class="badge ${badgeClass}">${statusLabel}</span></td>
        <td>${escapeHtml(r.order_id)}</td>
        <td>${escapeHtml(r.customer_id)}</td>
        <td>${escapeHtml(r.category)}</td>
        <td>${escapeHtml(r.channel)}</td>
        <td>${escapeHtml(r.order_date)}</td>
        <td>${fmtCurrency(r.unlogged_refund_leak)}</td>
      </tr>
    `;
  }).join("");

  tbody.querySelectorAll("tr").forEach((tr) => {
    tr.addEventListener("click", () => openDialog(tr.dataset.order));
  });
}

function renderChurnTable() {
  const tbody = document.querySelector("#churnTable tbody");
  if (!tbody) return;

  tbody.innerHTML = state.churnRows.map((r) => {
    const isChurned = r.churn_status.toLowerCase().includes("churn") || r.days_since_last_order >= 60;
    const badgeClass = isChurned ? "badge-churn" : "badge-active";
    return `
      <tr>
        <td>${escapeHtml(r.customer_id)}</td>
        <td>${r.total_orders}</td>
        <td>${escapeHtml(r.last_order_date)}</td>
        <td>${r.days_since_last_order}</td>
        <td>${fmtCurrency(r.total_net_revenue)}</td>
        <td><span class="badge ${badgeClass}">${escapeHtml(r.churn_status)}</span></td>
      </tr>
    `;
  }).join("");
}

function openDialog(orderId) {
  const row = state.leakRows.find((r) => r.order_id === orderId);
  const dialog = document.getElementById("rowDialog");
  if (!row || !dialog) return;

  state.selectedOrderId = orderId;
  const isReviewed = state.reviewed.has(orderId);

  setText("dialogTitle", `Order ${row.order_id}`);
  const badge = document.getElementById("dialogBadge");
  if (badge) {
    badge.className = `badge ${isReviewed ? "badge-done" : "badge-open"}`;
    badge.textContent = isReviewed ? "Reviewed" : "Needs Review";
  }

  setText("dialogBody", JSON.stringify(row.raw, null, 2));
  setText("toggleReviewBtn", isReviewed ? "Mark as Needs Review" : "Mark as Reviewed");

  if (typeof dialog.showModal === "function") dialog.showModal();
}

function setText(id, text) {
  const el = document.getElementById(id);
  if (el) el.textContent = text;
}

function exportFilteredCsv(filtered) {
  const headers = [
    "status",
    "order_id",
    "customer_id",
    "category",
    "channel",
    "order_date",
    "unlogged_refund_leak",
  ];
  const lines = [
    headers.join(","),
    ...filtered.map((r) => [
      state.reviewed.has(r.order_id) ? "Reviewed" : "Needs Review",
      r.order_id,
      r.customer_id,
      r.category,
      r.channel,
      r.order_date,
      r.unlogged_refund_leak,
    ].map((v) => `"${String(v).replaceAll('"', '""')}"`).join(",")),
  ];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "filtered_leakage_queue.csv";
  a.click();
  URL.revokeObjectURL(url);
}

function render() {
  const filtered = getFilteredLeakRows();
  renderBars();
  renderKpis(filtered);
  renderLeakTable(filtered);
  renderChurnTable();
}

function bindEvents() {
  document.getElementById("searchInput")?.addEventListener("input", (e) => {
    state.search = e.target.value;
    render();
  });

  document.getElementById("channelFilter")?.addEventListener("change", (e) => {
    state.channel = e.target.value;
    render();
  });

  document.getElementById("categoryFilter")?.addEventListener("change", (e) => {
    state.category = e.target.value;
    render();
  });

  document.getElementById("needsReviewOnly")?.addEventListener("change", (e) => {
    state.needsReviewOnly = e.target.checked;
    render();
  });

  document.getElementById("resetBtn")?.addEventListener("click", () => {
    state.search = "";
    state.channel = "ALL";
    state.category = "ALL";
    state.needsReviewOnly = false;
    const s = document.getElementById("searchInput");
    const ch = document.getElementById("channelFilter");
    const ca = document.getElementById("categoryFilter");
    const nr = document.getElementById("needsReviewOnly");
    if (s) s.value = "";
    if (ch) ch.value = "ALL";
    if (ca) ca.value = "ALL";
    if (nr) nr.checked = false;
    render();
  });

  document.getElementById("clearReviewsBtn")?.addEventListener("click", () => {
    state.reviewed.clear();
    saveReviewed();
    render();
  });

  document.getElementById("exportBtn")?.addEventListener("click", () => {
    exportFilteredCsv(getFilteredLeakRows());
  });

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.dataset.tab;
      state.activeTab = tab;
      document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${tab}`));
    });
  });

  document.getElementById("toggleReviewBtn")?.addEventListener("click", () => {
    if (!state.selectedOrderId) return;
    if (state.reviewed.has(state.selectedOrderId)) {
      state.reviewed.delete(state.selectedOrderId);
    } else {
      state.reviewed.add(state.selectedOrderId);
    }
    saveReviewed();
    openDialog(state.selectedOrderId);
    render();
  });
}

async function init() {
  bindEvents();
  try {
    const [leakRaw, churnRaw, catRaw] = await Promise.all([
      fetchCsv("data/exports/revenue_leakage.csv"),
      fetchCsv("data/exports/customer_churn.csv"),
      fetchCsv("data/exports/category_summary.csv"),
    ]);
    state.leakRows = normalizeLeakRows(leakRaw);
    state.churnRows = normalizeChurnRows(churnRaw);
    state.categoryRows = normalizeCategoryRows(catRaw);
    populateSelects();
    render();
  } catch (err) {
    console.error(err);
    setText("rowCount", "Failed to fetch CSVs");
  }
}

init();
