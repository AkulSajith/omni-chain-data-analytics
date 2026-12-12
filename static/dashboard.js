const number = new Intl.NumberFormat("en-IN");
let currencyCode = "";
function money(value) {
  if (!currencyCode) return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(value || 0);
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: currencyCode, maximumFractionDigits: 0 }).format(value || 0);
}
const fields = {
  start: document.getElementById("start-date"),
  end: document.getElementById("end-date"),
  channel: document.getElementById("channel-filter"),
  category: document.getElementById("category-filter"),
};

function setNotice(message = "") {
  const notice = document.getElementById("notice");
  notice.textContent = message;
  notice.hidden = !message;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function fillOptions(select, values, label) {
  const selected = select.value;
  const options = values.map((value) => `<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`).join("");
  select.innerHTML = `<option value="">All ${label}</option>${options}`;
  if (values.includes(selected)) select.value = selected;
}

function renderKpis(kpis) {
  document.getElementById("kpi-revenue").textContent = money(kpis.revenue);
  document.getElementById("kpi-orders").textContent = number.format(kpis.orders || 0);
  document.getElementById("kpi-units").textContent = number.format(kpis.units || 0);
  document.getElementById("kpi-customers").textContent = number.format(kpis.customers || 0);
  document.getElementById("kpi-aov").textContent = money(kpis.average_order_value);
}

function renderRevenue(series) {
  const root = document.getElementById("revenue-chart");
  if (!series.length) {
    root.innerHTML = '<div class="chart-empty">No transactions match these filters.</div>';
    return;
  }
  const rows = series.slice(-14);
  const width = 700;
  const height = 190;
  const left = 42;
  const right = 8;
  const top = 14;
  const bottom = 27;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const maxValue = Math.max(...rows.map((row) => Number(row.revenue) || 0), 1);
  const slot = plotWidth / rows.length;
  const barWidth = Math.min(26, slot * 0.62);
  const horizontal = [0, 0.5, 1].map((ratio) => {
    const y = top + plotHeight * ratio;
    const label = money(maxValue * (1 - ratio));
    return `<line class="grid-line" x1="${left}" y1="${y}" x2="${width}" y2="${y}"/><text class="axis-text" x="0" y="${y + 3}">${escapeHtml(label)}</text>`;
  }).join("");
  const bars = rows.map((row, index) => {
    const amount = Number(row.revenue) || 0;
    const barHeight = (amount / maxValue) * plotHeight;
    const x = left + slot * index + (slot - barWidth) / 2;
    const y = top + plotHeight - barHeight;
    const dateLabel = String(row.date).slice(5);
    return `<g><title>${escapeHtml(row.date)}: ${escapeHtml(money(amount))}</title><rect class="revenue-bar" x="${x}" y="${y}" width="${barWidth}" height="${Math.max(barHeight, 1)}" rx="4"/><text class="axis-text" text-anchor="middle" x="${x + barWidth / 2}" y="${height - 7}">${escapeHtml(dateLabel)}</text></g>`;
  }).join("");
  root.innerHTML = `<svg class="revenue-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Daily sales index bar chart">${horizontal}${bars}</svg>`;
}

function renderCategories(rows) {
  const root = document.getElementById("category-chart");
  if (!rows.length) {
    root.innerHTML = '<div class="chart-empty">No category data matches these filters.</div>';
    return;
  }
  const maxValue = Math.max(...rows.map((row) => Number(row.revenue) || 0), 1);
  root.innerHTML = rows.slice(0, 7).map((row) => {
    const value = Number(row.revenue) || 0;
    const width = Math.max(2, (value / maxValue) * 100);
    return `<div class="category-row"><span class="category-name" title="${escapeHtml(row.category)}">${escapeHtml(row.category)}</span><div class="category-track"><div class="category-fill" style="width:${width}%"></div></div><span class="category-value">${escapeHtml(money(value))}</span></div>`;
  }).join("");
}

function renderChannels(rows) {
  const root = document.getElementById("channel-table");
  if (!rows.length) {
    root.innerHTML = '<div class="chart-empty">Channel data is unavailable for this selection.</div>';
    return;
  }
  root.innerHTML = `<table class="channel-table"><thead><tr><th>CHANNEL</th><th>SALES INDEX</th><th>BASKETS (PROXY)</th></tr></thead><tbody>${rows.map((row) => `<tr><td><span class="channel-name"><i class="channel-dot"></i>${escapeHtml(row.channel)}</span></td><td>${escapeHtml(money(row.revenue))}</td><td>${escapeHtml(number.format(row.orders || 0))}</td></tr>`).join("")}</tbody></table>`;
}

function renderRules(rules) {
  const root = document.getElementById("basket-list");
  if (!rules.length) {
    root.innerHTML = '<div class="chart-empty">Basket rules will appear after the analytics output is published.</div>';
    return;
  }
  root.innerHTML = rules.slice(0, 6).map((rule) => {
    const antecedents = Array.isArray(rule.antecedents) ? rule.antecedents.join(", ") : rule.antecedents;
    const consequents = Array.isArray(rule.consequents) ? rule.consequents.join(", ") : rule.consequents;
    const percent = (value) => `${(Number(value || 0) * 100).toFixed(2)}%`;
    return `<div class="rule-card"><div class="rule-products">${escapeHtml(antecedents || "Item set")}<span>→</span>${escapeHtml(consequents || "Associated item")}</div><div class="rule-metrics"><span>Support <b>${percent(rule.support)}</b></span><span>Confidence <b>${percent(rule.confidence)}</b></span><span>Lift <b>${Number(rule.lift || 0).toFixed(2)}</b></span></div></div>`;
  }).join("");
}

function renderSegments(data) {
  const root = document.getElementById("segment-chart");
  const segments = Array.isArray(data.segments) ? data.segments : [];
  if (data.status !== "ready" || !segments.length) {
    root.innerHTML = '<div class="chart-empty">Customer segment output is not available.</div>';
    document.getElementById("rfm-asof").textContent = "RFM SUMMARY";
    return;
  }
  const total = Number(data.customer_count) || segments.reduce((sum, row) => sum + (Number(row.customers) || 0), 0);
  const maxCount = Math.max(...segments.map((row) => Number(row.customers) || 0), 1);
  root.innerHTML = segments.map((row) => {
    const count = Number(row.customers) || 0;
    const share = total ? (count / total) * 100 : 0;
    const width = Math.max(1, (count / maxCount) * 100);
    const className = String(row.segment || "").toLowerCase().replace(/[^a-z]+/g, "-").replace(/(^-|-$)/g, "");
    return `<article class="segment-card ${escapeHtml(className)}"><div class="segment-top"><span class="segment-name">${escapeHtml(row.segment)}</span><strong class="segment-count">${number.format(count)}</strong></div><small class="segment-share">${share.toFixed(1)}% of customers</small><div class="segment-track"><div class="segment-fill" style="width:${width}%"></div></div></article>`;
  }).join("");
  const asOf = data.as_of ? new Date(`${data.as_of}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "Available";
  document.getElementById("rfm-asof").textContent = `AS OF ${asOf}`;
}

function updateFilterOptions(available) {
  fillOptions(fields.channel, available.channels || [], "channels");
  fillOptions(fields.category, available.categories || [], "categories");
}

function setConnectionState(connected, message) {
  document.getElementById("connector-state").textContent = message;
  document.querySelector(".pulse").classList.toggle("connected", connected);
  document.querySelector(".status-dot").classList.toggle("connected", connected);
}

async function loadDashboard() {
  const refresh = document.getElementById("refresh-button");
  const apply = document.getElementById("apply-filters");
  const clear = document.getElementById("clear-filters");
  refresh.disabled = true;
  apply.disabled = true;
  clear.disabled = true;
  refresh.classList.add("loading");
  const params = new URLSearchParams();
  if (fields.start.value) params.set("start_date", fields.start.value);
  if (fields.end.value) params.set("end_date", fields.end.value);
  if (fields.channel.value) params.set("channel", fields.channel.value);
  if (fields.category.value) params.set("category", fields.category.value);
  const hasFilters = [...params.keys()].length > 0;
  setNotice(hasFilters ? "Applying filters to the local transaction data… Keep this page open." : "Loading dashboard data…");
  try {
    const response = await fetch(`/api/dashboard/summary?${params.toString()}`, { headers: { Accept: "application/json" } });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Dashboard data could not be loaded.");
    setNotice("");
    currencyCode = payload.currency || "";
    renderKpis(payload.kpis || {});
    renderRevenue(payload.revenue_series || []);
    renderCategories(payload.category_performance || []);
    renderChannels(payload.channel_performance || []);
    renderRules(payload.association_rules || []);
    renderSegments(payload.customer_segments || {});
    updateFilterOptions(payload.available_filters || {});
    setConnectionState(true, "Curated H&M data connected");
    document.getElementById("updated-label").textContent = `Updated ${new Date(payload.generated_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
  } catch (error) {
    setConnectionState(false, "Waiting for data pipeline");
    document.getElementById("updated-label").textContent = "Data source unavailable";
    setNotice(error.message || "Curated data is not available yet.");
    renderKpis({});
    renderRevenue([]);
    renderCategories([]);
    renderChannels([]);
    renderRules([]);
    renderSegments({});
  } finally {
    refresh.disabled = false;
    apply.disabled = false;
    clear.disabled = false;
    refresh.classList.remove("loading");
  }
}

document.getElementById("apply-filters").addEventListener("click", loadDashboard);
document.getElementById("refresh-button").addEventListener("click", loadDashboard);
document.getElementById("clear-filters").addEventListener("click", () => {
  fields.start.value = "";
  fields.end.value = "";
  fields.channel.value = "";
  fields.category.value = "";
  loadDashboard();
});
loadDashboard();
