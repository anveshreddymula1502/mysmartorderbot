import os
import csv
import io
import json
from datetime import datetime
from fastapi import APIRouter, Depends, File, Form, UploadFile, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from database import get_db
import models

router = APIRouter()


# ============================================================================
# MERCHANT DASHBOARD  —  /api/admin/{phone_number_id}/dashboard
# Isolated: shows only that merchant's data. No cross-merchant visibility.
# ============================================================================

def _merchant_dashboard_html(merchant: models.Merchant) -> str:
    """Inject merchant constants into JS; rest of HTML uses those constants."""
    constants = f"""
    const MERCHANT_ID   = {json.dumps(merchant.phone_number_id)};
    const MERCHANT_NAME = {json.dumps(merchant.business_name)};
    const MERCHANT_UPI  = {json.dumps(merchant.upi_vpa)};
    const MERCHANT_WABA = {json.dumps(merchant.whatsapp_business_account_id or "")};
    """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>{merchant.business_name} — Store Dashboard</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    .tr-hover:hover td {{ background:#f8fafc; }}
    input[type=number]::-webkit-inner-spin-button {{ opacity:.4; }}
    .tab-btn {{ @apply px-4 py-2 text-sm font-medium transition-colors border-b-2 }}
    .tab-btn.active {{ @apply border-emerald-500 text-emerald-700 }}
    .tab-btn.inactive {{ @apply border-transparent text-gray-500 hover:text-gray-700 }}
  </style>
</head>
<body class="bg-slate-50 min-h-screen font-sans text-gray-800">

<!-- HEADER -->
<header class="bg-white border-b border-slate-200 shadow-sm sticky top-0 z-10">
  <div class="max-w-5xl mx-auto px-6 py-3 flex items-center gap-3">
    <div class="w-9 h-9 rounded-xl bg-emerald-500 flex items-center justify-center text-white text-lg">🏪</div>
    <div>
      <h1 class="font-bold text-base text-gray-900 leading-tight">{merchant.business_name}</h1>
      <p class="text-xs text-gray-400 font-mono">ID: {merchant.phone_number_id}</p>
    </div>
    <div class="ml-auto flex items-center gap-3">
      <div class="hidden sm:block text-right">
        <p class="text-xs text-gray-400">UPI VPA</p>
        <p class="text-xs font-mono font-semibold text-emerald-700">{merchant.upi_vpa}</p>
      </div>
      <button onclick="refreshAll()" class="text-xs bg-emerald-50 hover:bg-emerald-100 text-emerald-700 px-3 py-1.5 rounded-lg font-medium transition">↺ Refresh</button>
    </div>
  </div>

  <!-- TAB NAVIGATION -->
  <div class="max-w-5xl mx-auto px-6 flex gap-6 border-t border-slate-100">
    <button onclick="switchTab('inventory')" class="tab-btn active" id="tab-inventory">📦 Inventory</button>
    <button onclick="switchTab('orders')" class="tab-btn inactive" id="tab-orders">📋 Orders</button>
    <button onclick="switchTab('finance')" class="tab-btn inactive" id="tab-finance">💰 Finance</button>
  </div>
</header>

<div class="max-w-5xl mx-auto px-6 py-6 space-y-8">

  <!-- TOAST -->
  <div id="toast" class="fixed top-5 right-5 z-50 hidden">
    <div id="toast-inner" class="px-5 py-3 rounded-xl shadow-lg text-sm font-medium text-white min-w-[220px]"></div>
  </div>

  <!-- ═══════════════════════════════════════════════════════════════════ -->
  <!-- TAB: INVENTORY -->
  <!-- ═══════════════════════════════════════════════════════════════════ -->
  <div id="tab-content-inventory">

    <!-- INVENTORY MANAGEMENT -->
    <section class="grid grid-cols-1 lg:grid-cols-2 gap-6">

      <!-- Add Product -->
      <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div class="bg-gradient-to-r from-blue-500 to-indigo-500 px-5 py-4">
          <h2 class="text-white font-semibold">Add Product</h2>
          <p class="text-blue-100 text-xs mt-0.5">Add a new item to your catalog</p>
        </div>
        <div class="p-5 space-y-3">
          <input id="prod-name" type="text" placeholder="Product name" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"/>
          <div class="grid grid-cols-2 gap-3">
            <input id="prod-price" type="number" min="0" step="0.01" placeholder="Price (Rs.)" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"/>
            <input id="prod-stock" type="number" min="0" placeholder="Stock qty" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"/>
          </div>
          <button onclick="addProduct()" class="w-full bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-4 py-2.5 rounded-lg transition">+ Add Product</button>
        </div>
      </div>

      <!-- CSV Upload -->
      <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div class="bg-gradient-to-r from-violet-500 to-purple-600 px-5 py-4">
          <h2 class="text-white font-semibold">Bulk Upload via CSV</h2>
          <p class="text-violet-100 text-xs mt-0.5">Import your full product list at once</p>
        </div>
        <div class="p-5 space-y-4">
          <label class="flex flex-col items-center justify-center w-full h-28 border-2 border-dashed border-slate-200 rounded-xl cursor-pointer hover:border-violet-300 hover:bg-violet-50 transition">
            <div class="text-center">
              <div class="text-2xl mb-1">📄</div>
              <p class="text-sm text-slate-500">Click to select <span class="font-medium text-violet-600">.csv file</span></p>
              <p class="text-xs text-slate-400 mt-0.5">Columns: name, price, stock</p>
            </div>
            <input id="csv-file" type="file" accept=".csv" class="hidden" onchange="updateFileLabel(this)"/>
          </label>
          <p id="csv-filename" class="text-xs text-slate-400 text-center"></p>
          <div class="bg-slate-50 rounded-lg p-3 text-xs text-slate-500 font-mono">
            <p class="font-semibold text-slate-600 mb-1">Format:</p>
            <p>name,price,stock</p>
            <p>Silk Saree,1499.00,5</p>
          </div>
          <button onclick="uploadCSV()" class="w-full bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium px-4 py-2.5 rounded-lg transition">↑ Import CSV</button>
        </div>
      </div>
    </section>

    <!-- PRODUCTS TABLE -->
    <section id="products-section">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-base font-semibold text-gray-700">Your Product Catalog</h2>
        <span id="product-count" class="text-xs text-gray-400"></span>
      </div>
      <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full text-sm">
            <thead>
              <tr class="bg-slate-50 border-b border-slate-100 text-xs uppercase tracking-wide text-slate-500">
                <th class="px-5 py-3 text-left">ID</th>
                <th class="px-5 py-3 text-left">Product</th>
                <th class="px-5 py-3 text-right">Price</th>
                <th class="px-5 py-3 text-center">Stock</th>
                <th class="px-5 py-3 text-center">Remove</th>
              </tr>
            </thead>
            <tbody id="product-tbody">
              <tr><td colspan="5" class="px-5 py-8 text-center text-gray-400 text-sm">Loading…</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

  </div>

  <!-- ═══════════════════════════════════════════════════════════════════ -->
  <!-- TAB: ORDERS -->
  <!-- ═══════════════════════════════════════════════════════════════════ -->
  <div id="tab-content-orders" class="hidden">

    <!-- ORDERS PANEL -->
    <section>
      <div class="flex items-center justify-between mb-3">
        <div>
          <h2 class="text-base font-semibold text-gray-700">Incoming Orders</h2>
          <p class="text-xs text-gray-400 mt-0.5">Orders placed through your WhatsApp agent</p>
        </div>
        <span id="order-count" class="text-xs text-gray-400"></span>
      </div>
      <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div id="orders-list">
          <div class="px-5 py-8 text-center text-gray-400 text-sm">Loading orders…</div>
        </div>
      </div>
    </section>

  </div>

  <!-- ═══════════════════════════════════════════════════════════════════ -->
  <!-- TAB: FINANCE LEDGER -->
  <!-- ═══════════════════════════════════════════════════════════════════ -->
  <div id="tab-content-finance" class="hidden space-y-8">

    <!-- FINANCE SUMMARY CARDS -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <p class="text-xs text-gray-400 font-semibold uppercase tracking-wide mb-1">Total Revenue</p>
        <p class="text-2xl font-bold text-emerald-700" id="total-revenue">₹0.00</p>
      </div>
      <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <p class="text-xs text-gray-400 font-semibold uppercase tracking-wide mb-1">Total Refunded</p>
        <p class="text-2xl font-bold text-red-600" id="total-refunded">₹0.00</p>
      </div>
      <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <p class="text-xs text-gray-400 font-semibold uppercase tracking-wide mb-1">Pending Payments</p>
        <p class="text-2xl font-bold text-amber-600" id="pending-payments">₹0.00</p>
      </div>
      <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <p class="text-xs text-gray-400 font-semibold uppercase tracking-wide mb-1">Net Settlement</p>
        <p class="text-2xl font-bold text-blue-700" id="net-settlement">₹0.00</p>
      </div>
    </div>

    <!-- PAYMENT MODES BREAKDOWN -->
    <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
      <p class="text-xs font-semibold text-gray-600 uppercase tracking-wide mb-3">Payment Modes Distribution</p>
      <div id="payment-modes-grid" class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <!-- Populated by JS -->
      </div>
    </div>

    <!-- FILTERS -->
    <div class="flex gap-3 flex-wrap">
      <select id="ledger-filter-type" onchange="filterLedger()" class="bg-white border border-slate-200 text-gray-700 rounded-lg px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-400">
        <option value="">All Transactions</option>
        <option value="payment">Payments Only</option>
        <option value="refund">Refunds Only</option>
      </select>
      <select id="ledger-filter-status" onchange="filterLedger()" class="bg-white border border-slate-200 text-gray-700 rounded-lg px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-400">
        <option value="">All Statuses</option>
        <option value="completed">Completed</option>
        <option value="pending">Pending</option>
      </select>
      <button onclick="refreshLedger()" class="text-xs bg-emerald-50 hover:bg-emerald-100 text-emerald-700 px-3 py-2 rounded-lg font-medium transition">↺ Refresh Ledger</button>
    </div>

    <!-- LEDGER TABLE -->
    <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="bg-slate-50 border-b border-slate-100 text-xs uppercase tracking-wide text-slate-500">
              <th class="px-5 py-3 text-left">Date</th>
              <th class="px-5 py-3 text-left">Order ID</th>
              <th class="px-5 py-3 text-left">Type</th>
              <th class="px-5 py-3 text-left">Payment Mode</th>
              <th class="px-5 py-3 text-left">Description</th>
              <th class="px-5 py-3 text-right">Amount</th>
              <th class="px-5 py-3 text-center">Status</th>
            </tr>
          </thead>
          <tbody id="ledger-tbody">
            <tr><td colspan="7" class="px-5 py-8 text-center text-gray-400 text-sm">Loading…</td></tr>
          </tbody>
        </table>
      </div>
    </div>

  </div>

</div>

<!-- ORDER DETAIL MODAL -->
<div id="od-backdrop" class="fixed inset-0 z-40 bg-black/60 hidden" onclick="closeModal()"></div>
<div id="od-modal" class="fixed inset-0 z-50 flex items-start justify-center p-4 pt-12 hidden overflow-y-auto">
  <div class="bg-white rounded-2xl shadow-2xl w-full max-w-xl mb-12" onclick="event.stopPropagation()">
    <div id="od-body"></div>
  </div>
</div>

<script>
  {constants}

  // ── Tab Navigation ────────────────────────────────────────────────────

  function switchTab(tab) {{
    // Hide all tabs
    document.getElementById('tab-content-inventory').classList.add('hidden');
    document.getElementById('tab-content-orders').classList.add('hidden');
    document.getElementById('tab-content-finance').classList.add('hidden');

    // Update button styles
    document.getElementById('tab-inventory').classList.remove('active');
    document.getElementById('tab-orders').classList.remove('active');
    document.getElementById('tab-finance').classList.remove('active');
    document.getElementById('tab-inventory').classList.add('inactive');
    document.getElementById('tab-orders').classList.add('inactive');
    document.getElementById('tab-finance').classList.add('inactive');

    // Show selected tab
    document.getElementById('tab-content-' + tab).classList.remove('hidden');
    document.getElementById('tab-' + tab).classList.add('active');
    document.getElementById('tab-' + tab).classList.remove('inactive');

    // Load data for the tab
    if (tab === 'orders') {{
      loadOrders();
    }} else if (tab === 'finance') {{
      loadFinanceLedger();
    }}
  }}

  // ── API & Toast ────────────────────────────────────────────────────────

  async function api(path, opts = {{}}) {{
    const res = await fetch('/api' + path, {{ headers: {{'Content-Type':'application/json'}}, ...opts }});
    if (res.status === 204) return null;
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || JSON.stringify(data));
    return data;
  }}

  function toast(msg, ok = true) {{
    const el = document.getElementById('toast');
    const inner = document.getElementById('toast-inner');
    inner.textContent = msg;
    inner.className = 'px-5 py-3 rounded-xl shadow-lg text-sm font-medium text-white min-w-[220px] ' + (ok ? 'bg-emerald-600' : 'bg-red-600');
    el.classList.remove('hidden');
    setTimeout(() => el.classList.add('hidden'), 3500);
  }}

  // ── File Upload ────────────────────────────────────────────────────────

  function updateFileLabel(input) {{
    document.getElementById('csv-filename').textContent = input.files.length ? '📎 ' + input.files[0].name : '';
  }}

  // ── Products ───────────────────────────────────────────────────────────

  function stockColor(s) {{
    if (s > 5) return 'border-emerald-300 bg-emerald-50 text-emerald-800';
    if (s > 0) return 'border-amber-300 bg-amber-50 text-amber-800';
    return 'border-red-300 bg-red-50 text-red-700';
  }}

  function stockControl(id, stock) {{
    return `<div class="flex items-center justify-center gap-1" id="sc-${{id}}">
      <button onclick="adjStock(${{id}},-1)" class="w-7 h-7 rounded-lg border border-slate-200 bg-white hover:bg-red-50 hover:border-red-300 text-gray-600 hover:text-red-600 font-bold flex items-center justify-center">−</button>
      <input id="si-${{id}}" type="number" min="0" value="${{stock}}"
        onchange="setStock(${{id}},this)" onkeydown="if(event.key==='Enter')this.blur()"
        class="w-14 text-center text-sm font-semibold border rounded-lg px-1 py-1 focus:outline-none focus:ring-2 focus:ring-emerald-400 ${{stockColor(stock)}}"
        title="Type value + Enter to set"/>
      <button onclick="adjStock(${{id}},1)" class="w-7 h-7 rounded-lg border border-slate-200 bg-white hover:bg-emerald-50 hover:border-emerald-300 text-gray-600 hover:text-emerald-600 font-bold flex items-center justify-center">+</button>
    </div>`;
  }}

  async function loadProducts() {{
    try {{
      const products = await api('/products/?merchant_id=' + encodeURIComponent(MERCHANT_ID));
      document.getElementById('product-count').textContent = products.length + ' item(s)';
      const tbody = document.getElementById('product-tbody');
      if (!products.length) {{
        tbody.innerHTML = '<tr><td colspan="5" class="px-5 py-8 text-center text-gray-400 text-sm">No products yet. Add one above.</td></tr>';
        return;
      }}
      tbody.innerHTML = products.map(p => `
        <tr class="tr-hover border-b border-slate-50 last:border-0" id="row-${{p.id}}">
          <td class="px-5 py-3 text-xs text-slate-400 font-mono">#${{p.id}}</td>
          <td class="px-5 py-3 font-medium text-gray-800">${{p.name}}</td>
          <td class="px-5 py-3 text-right font-medium text-gray-700">₹${{parseFloat(p.price).toFixed(2)}}</td>
          <td class="px-4 py-2.5 text-center">${{stockControl(p.id, p.stock)}}</td>
          <td class="px-5 py-3 text-center">
            <button onclick="delProduct(${{p.id}},'${{p.name.replace(/'/g,\"\\\\'\")}}')"
              class="text-xs text-red-400 hover:text-red-600 border border-red-100 hover:border-red-300 px-3 py-1.5 rounded-lg transition">🗑</button>
          </td>
        </tr>`).join('');
    }} catch(e) {{
      toast('Load error: ' + e.message, false);
    }}
  }}

  async function addProduct() {{
    const name  = document.getElementById('prod-name').value.trim();
    const price = parseFloat(document.getElementById('prod-price').value);
    const stock = parseInt(document.getElementById('prod-stock').value);
    if (!name)        {{ toast('Product name required.', false); return; }}
    if (isNaN(price)) {{ toast('Enter a valid price.', false); return; }}
    if (isNaN(stock)) {{ toast('Enter a valid stock qty.', false); return; }}
    try {{
      await api('/products/', {{ method:'POST', body: JSON.stringify({{ merchant_id: MERCHANT_ID, name, price, stock }}) }});
      document.getElementById('prod-name').value = document.getElementById('prod-price').value = document.getElementById('prod-stock').value = '';
      toast('Product added!');
      loadProducts();
    }} catch(e) {{ toast('Error: ' + e.message, false); }}
  }}

  async function uploadCSV() {{
    const fileInput = document.getElementById('csv-file');
    if (!fileInput.files.length) {{ toast('Select a CSV file first.', false); return; }}
    const form = new FormData();
    form.append('merchant_id', MERCHANT_ID);
    form.append('file', fileInput.files[0]);
    try {{
      const res = await fetch('/api/admin/upload-csv', {{ method:'POST', body: form }});
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || JSON.stringify(data));
      toast('Imported ' + data.imported + ' product(s)!');
      fileInput.value = '';
      document.getElementById('csv-filename').textContent = '';
      loadProducts();
    }} catch(e) {{ toast('Error: ' + e.message, false); }}
  }}

  async function adjStock(id, delta) {{
    try {{
      const r = await api('/products/' + id + '/stock?delta=' + delta, {{ method:'PATCH' }});
      updateStockUI(id, r.stock);
    }} catch(e) {{ toast('Error: ' + e.message, false); }}
  }}

  async function setStock(id, input) {{
    const val = parseInt(input.value);
    if (isNaN(val) || val < 0) {{ toast('Invalid stock value.', false); return; }}
    try {{
      const r = await api('/products/' + id + '/stock?value=' + val, {{ method:'PATCH' }});
      updateStockUI(id, r.stock);
      toast('Stock updated to ' + r.stock);
    }} catch(e) {{ toast('Error: ' + e.message, false); }}
  }}

  function updateStockUI(id, s) {{
    const input = document.getElementById('si-' + id);
    if (!input) return;
    input.value = s;
    const all = ['border-emerald-300','bg-emerald-50','text-emerald-800','border-amber-300','bg-amber-50','text-amber-800','border-red-300','bg-red-50','text-red-700'];
    all.forEach(c => input.classList.remove(c));
    stockColor(s).split(' ').forEach(c => input.classList.add(c));
    const row = document.getElementById('row-' + id);
    if (row) {{ row.style.background='#f0fdf4'; setTimeout(()=>{{row.style.background='';}},700); }}
  }}

  async function delProduct(id, name) {{
    if (!confirm('Remove "' + name + '"?')) return;
    try {{
      await api('/products/' + id, {{ method:'DELETE' }});
      toast('Removed.');
      loadProducts();
    }} catch(e) {{ toast('Error: ' + e.message, false); }}
  }}

  // ── Orders ──────────────────────────────────────────────────────────

  let _orders = [];
  let _activeOrderId = null;

  const PAY_BADGE = {{
    pending: 'bg-amber-100 text-amber-700',
    paid:    'bg-emerald-100 text-emerald-700',
    refunded: 'bg-blue-100 text-blue-700',
  }};
  const ORD_BADGE = {{
    new:              'bg-blue-100 text-blue-700',
    processing:       'bg-indigo-100 text-indigo-700',
    shipped:          'bg-amber-100 text-amber-800',
    delivered:        'bg-emerald-100 text-emerald-700',
    refund_initiated: 'bg-red-100 text-red-600',
  }};
  const ORD_LABEL = {{
    new: 'New', processing: 'Processing', shipped: 'Shipped',
    delivered: 'Delivered', refund_initiated: 'Refund Initiated',
  }};
  const PAY_MODE = {{
    upi: 'UPI', card: 'Card', net_banking: 'Net Banking', wallet: 'Wallet', cod: 'COD',
  }};

  function badge(cls, text) {{
    return `<span class="text-xs px-2 py-0.5 rounded-full font-medium ${{cls}}">${{text}}</span>`;
  }}

  function orderCard(o) {{
    const items = (o.items || []).map(i => `${{i.qty}}× ${{i.name}}`).join(', ');
    const date  = o.created_at
      ? new Date(o.created_at).toLocaleString('en-IN', {{ dateStyle:'medium', timeStyle:'short' }})
      : '';
    const payCls = PAY_BADGE[o.payment_status] ?? 'bg-gray-100 text-gray-600';
    const ordCls = ORD_BADGE[o.order_status]   ?? 'bg-gray-100 text-gray-600';
    const ordLbl = ORD_LABEL[o.order_status]   ?? (o.order_status || '');
    const modeLbl = PAY_MODE[o.payment_mode] || o.payment_mode || 'UPI';
    return `
      <div class="px-5 py-4 border-b border-slate-50 last:border-0 hover:bg-emerald-50/40 cursor-pointer transition-colors group"
           onclick="openModal('${{o.order_id}}')">
        <div class="flex items-start justify-between gap-4 flex-wrap">
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2 flex-wrap mb-1">
              <span class="font-mono font-semibold text-sm text-gray-800 group-hover:text-emerald-700 transition-colors">${{o.order_id}}</span>
              ${{badge(payCls, o.payment_status)}}
              ${{o.order_status ? badge(ordCls, ordLbl) : ''}}
              <span class="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-mono">${{modeLbl}}</span>
            </div>
            <p class="text-xs text-gray-500">📱 +${{o.user_phone}} · ${{date}}</p>
            <p class="text-xs text-gray-400 mt-0.5 truncate">🛒 ${{items}}</p>
          </div>
          <div class="text-right flex-shrink-0">
            <p class="font-bold text-gray-800">₹${{parseFloat(o.total_amount).toFixed(2)}}</p>
            <p class="text-xs text-gray-400 mt-0.5 group-hover:text-emerald-600 transition-colors">Tap to manage →</p>
          </div>
        </div>
      </div>`;
  }}

  async function loadOrders() {{
    try {{
      const orders = await api('/admin/finance/orders/' + encodeURIComponent(MERCHANT_ID));
      _orders = orders.sort((a, b) => b.id - a.id);
      document.getElementById('order-count').textContent = _orders.length + ' order(s)';
      const list = document.getElementById('orders-list');
      if (!_orders.length) {{
        list.innerHTML = `<div class="px-5 py-10 text-center">
          <div class="text-3xl mb-2">📬</div>
          <p class="text-gray-400 text-sm">No orders yet. Share your WhatsApp number to start receiving orders!</p>
        </div>`;
        return;
      }}
      list.innerHTML = _orders.map(orderCard).join('');
    }} catch(e) {{
      toast('Could not load orders: ' + e.message, false);
    }}
  }}

  // ── Order Detail Modal ────────────────────────────────────────────────

  function openModal(orderId) {{
    const o = _orders.find(x => x.order_id === orderId);
    if (!o) return;
    _activeOrderId = orderId;
    document.getElementById('od-body').innerHTML = renderModalContent(o);
    document.getElementById('od-backdrop').classList.remove('hidden');
    document.getElementById('od-modal').classList.remove('hidden');
    document.body.style.overflow = 'hidden';
  }}

  function closeModal() {{
    document.getElementById('od-backdrop').classList.add('hidden');
    document.getElementById('od-modal').classList.add('hidden');
    document.body.style.overflow = '';
    _activeOrderId = null;
  }}

  function renderModalContent(o) {{
    const date = o.created_at
      ? new Date(o.created_at).toLocaleString('en-IN', {{ dateStyle:'long', timeStyle:'short' }})
      : '';
    const payCls = PAY_BADGE[o.payment_status] ?? 'bg-gray-100 text-gray-600';
    const ordCls = ORD_BADGE[o.order_status]   ?? 'bg-gray-100 text-gray-600';
    const ordLbl = ORD_LABEL[o.order_status]   ?? (o.order_status || '');
    const modeLbl = PAY_MODE[o.payment_mode] || o.payment_mode || 'UPI';

    const itemRows = (o.items || []).map(i => {{
      const sub = (parseFloat(i.price) * i.qty).toFixed(2);
      return `<tr class="border-b border-slate-50 last:border-0">
        <td class="py-2 pr-3 text-sm text-gray-800">${{i.name}}</td>
        <td class="py-2 pr-3 text-sm text-center text-gray-600">${{i.qty}}</td>
        <td class="py-2 pr-3 text-sm text-right text-gray-500">₹${{parseFloat(i.price).toFixed(2)}}</td>
        <td class="py-2 text-sm text-right font-semibold text-gray-800">₹${{sub}}</td>
      </tr>`;
    }}).join('');

    const shippingInfo = (o.order_status === 'shipped' || o.order_status === 'delivered') && o.carrier_name
      ? `<div class="p-3 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-900 space-y-0.5">
           <p class="font-semibold mb-1">📦 Shipment Info</p>
           <p>Carrier: <strong>${{o.carrier_name}}</strong></p>
           <p>Tracking: <strong class="font-mono">${{o.tracking_number || '—'}}</strong></p>
         </div>`
      : '';

    let actionBtns = '';
    if (o.payment_status === 'pending') {{
      actionBtns += `<button onclick="doMarkPaid()" class="flex-1 bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold px-3 py-2.5 rounded-xl transition">✓ Mark Paid</button>`;
    }}
    if (o.order_status === 'processing') {{
      actionBtns += `<button onclick="showShippingForm()" class="flex-1 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold px-3 py-2.5 rounded-xl transition">📦 Mark Shipped</button>`;
    }}
    if (o.order_status === 'shipped') {{
      actionBtns += `<button onclick="doMarkDelivered()" class="flex-1 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold px-3 py-2.5 rounded-xl transition">✅ Mark Delivered</button>`;
    }}
    if (o.order_status !== 'refund_initiated' && o.order_status !== 'delivered') {{
      actionBtns += `<button onclick="doMarkRefund()" class="flex-1 border border-red-200 text-red-600 hover:bg-red-50 text-sm font-semibold px-3 py-2.5 rounded-xl transition">↩ Refund Initiated</button>`;
    }}

    return `
      <div class="p-5 border-b border-slate-100 flex items-start justify-between gap-3">
        <div>
          <p class="font-mono font-bold text-gray-900 text-lg leading-tight">${{o.order_id}}</p>
          <p class="text-xs text-gray-400 mt-0.5">${{date}}</p>
          <div class="flex flex-wrap gap-1.5 mt-2">
            ${{badge(payCls, o.payment_status)}}
            ${{o.order_status ? badge(ordCls, ordLbl) : ''}}
            <span class="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-mono">${{modeLbl}}</span>
          </div>
        </div>
        <button onclick="closeModal()" class="text-gray-400 hover:text-gray-700 text-2xl font-light leading-none mt-0.5 shrink-0">×</button>
      </div>
      <div class="p-5 space-y-5 overflow-y-auto max-h-[70vh]">

        <div>
          <p class="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Customer</p>
          <p class="text-sm text-gray-800 font-medium">📱 +${{o.user_phone}}</p>
        </div>

        <div>
          <p class="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Payment Info</p>
          <p class="text-sm text-gray-700"><strong>Mode:</strong> ${{modeLbl}}</p>
          <p class="text-sm text-gray-700"><strong>Status:</strong> ${{o.payment_status === 'pending' ? '⏳ Awaiting Payment' : '✓ Paid'}}</p>
          ${{o.paid_at ? `<p class="text-xs text-gray-500">Paid: ${{new Date(o.paid_at).toLocaleString('en-IN')}}</p>` : ''}}
        </div>

        <div>
          <p class="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Order Items</p>
          <div class="rounded-xl border border-slate-100 overflow-hidden">
            <table class="w-full">
              <thead class="bg-slate-50">
                <tr class="text-xs text-gray-400 border-b border-slate-100">
                  <th class="px-3 py-2 text-left font-medium">Item</th>
                  <th class="px-3 py-2 text-center font-medium">Qty</th>
                  <th class="px-3 py-2 text-right font-medium">Unit</th>
                  <th class="px-3 py-2 text-right font-medium">Subtotal</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-50">${{itemRows}}</tbody>
              <tfoot class="bg-slate-50 border-t border-slate-100">
                <tr>
                  <td colspan="3" class="px-3 py-2.5 text-sm font-bold text-gray-600 text-right">Total</td>
                  <td class="px-3 py-2.5 text-base font-bold text-emerald-700 text-right">₹${{parseFloat(o.total_amount).toFixed(2)}}</td>
                </tr>
              </tfoot>
            </table>
          </div>
        </div>

        <div>
          <p class="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Delivery Address</p>
          ${{o.delivery_address
            ? `<p class="text-sm text-gray-700 flex gap-2"><span>📍</span><span>${{o.delivery_address}}</span></p>`
            : '<p class="text-sm text-gray-400 italic">No address on record</p>'
          }}
        </div>

        ${{shippingInfo}}

        ${{actionBtns ? `<div>
          <p class="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Actions</p>
          <div class="flex flex-wrap gap-2" id="action-btns">${{actionBtns}}</div>
        </div>` : ''}}

        <div id="shipping-form" class="hidden p-4 bg-indigo-50 border border-indigo-200 rounded-2xl space-y-3">
          <p class="text-xs font-semibold text-indigo-700 uppercase tracking-wider">📦 Enter Shipping Details</p>
          <input id="sf-carrier" type="text" placeholder="Carrier name (e.g. Delhivery, DTDC, BlueDart)"
            class="w-full border border-indigo-200 rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400 bg-white"/>
          <input id="sf-tracking" type="text" placeholder="Tracking number"
            class="w-full border border-indigo-200 rounded-xl px-3 py-2.5 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-indigo-400 bg-white"/>
          <div class="flex gap-2">
            <button onclick="hideShippingForm()" class="flex-1 border border-indigo-200 text-indigo-600 text-sm px-4 py-2 rounded-xl hover:bg-white transition">Cancel</button>
            <button onclick="submitShipping()" class="flex-1 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold px-4 py-2 rounded-xl transition">Save & Mark Shipped</button>
          </div>
        </div>

      </div>`;
  }}

  function showShippingForm() {{
    document.getElementById('shipping-form').classList.remove('hidden');
    const ab = document.getElementById('action-btns');
    if (ab) ab.classList.add('hidden');
    setTimeout(() => document.getElementById('sf-carrier').focus(), 50);
  }}

  function hideShippingForm() {{
    document.getElementById('shipping-form').classList.add('hidden');
    const ab = document.getElementById('action-btns');
    if (ab) ab.classList.remove('hidden');
  }}

  async function updateStatus(orderId, payload) {{
    return await api('/orders/' + orderId + '/status', {{
      method: 'PATCH',
      body: JSON.stringify(payload),
    }});
  }}

  async function doMarkPaid() {{
    try {{
      const updated = await updateStatus(_activeOrderId, {{ status: 'paid', order_status: 'processing' }});
      toast('Payment confirmed — order is now Processing!');
      const idx = _orders.findIndex(o => o.order_id === _activeOrderId);
      if (idx !== -1) Object.assign(_orders[idx], updated);
      closeModal(); loadOrders();
    }} catch(e) {{ toast(e.message, false); }}
  }}

  async function submitShipping() {{
    const carrier  = document.getElementById('sf-carrier').value.trim();
    const tracking = document.getElementById('sf-tracking').value.trim();
    if (!carrier)  {{ toast('Enter a carrier name.', false); return; }}
    if (!tracking) {{ toast('Enter a tracking number.', false); return; }}
    try {{
      const updated = await updateStatus(_activeOrderId, {{
        order_status: 'shipped', carrier_name: carrier, tracking_number: tracking,
      }});
      toast('Shipped via ' + carrier + '!');
      const idx = _orders.findIndex(o => o.order_id === _activeOrderId);
      if (idx !== -1) Object.assign(_orders[idx], updated);
      closeModal(); loadOrders();
    }} catch(e) {{ toast(e.message, false); }}
  }}

  async function doMarkDelivered() {{
    try {{
      const updated = await updateStatus(_activeOrderId, {{ order_status: 'delivered' }});
      toast('Order marked as Delivered!');
      const idx = _orders.findIndex(o => o.order_id === _activeOrderId);
      if (idx !== -1) Object.assign(_orders[idx], updated);
      closeModal(); loadOrders();
    }} catch(e) {{ toast(e.message, false); }}
  }}

  async function doMarkRefund() {{
    if (!confirm('Mark this order as "Refund Initiated"? This will flag it on the finance ledger.')) return;
    try {{
      const updated = await updateStatus(_activeOrderId, {{ order_status: 'refund_initiated' }});
      toast('Refund Initiated for ' + _activeOrderId);
      const idx = _orders.findIndex(o => o.order_id === _activeOrderId);
      if (idx !== -1) Object.assign(_orders[idx], updated);
      closeModal(); loadOrders();
    }} catch(e) {{ toast(e.message, false); }}
  }}

  // ── Finance Ledger ──────────────────────────────────────────────────

  function formatPaymentMode(mode) {{
    const modes = {{
      'upi': '💳 UPI',
      'card': '🏦 Card',
      'net_banking': '🏛️ Net Banking',
      'wallet': '📱 Wallet',
      'cod': '🚚 COD',
      'bank_transfer': '🔄 Bank Transfer',
    }};
    return modes[mode] || mode;
  }}

  async function loadFinanceLedger() {{
    try {{
      const response = await api('/admin/finance/ledger/' + encodeURIComponent(MERCHANT_ID));
      const {{ summary, entries }} = response;

      // Update summary cards
      document.getElementById('total-revenue').textContent = '₹' + parseFloat(summary.total_revenue).toFixed(2);
      document.getElementById('total-refunded').textContent = '₹' + parseFloat(summary.total_refunded).toFixed(2);
      document.getElementById('pending-payments').textContent = '₹' + parseFloat(summary.pending_payments).toFixed(2);
      document.getElementById('net-settlement').textContent = '₹' + parseFloat(summary.net_settlement).toFixed(2);

      // Payment modes breakdown
      const modesGrid = document.getElementById('payment-modes-grid');
      if (Object.keys(summary.payment_modes).length) {{
        modesGrid.innerHTML = Object.entries(summary.payment_modes)
          .map(([mode, amount]) => `
            <div class="bg-slate-50 rounded-lg p-3 border border-slate-100 text-center">
              <p class="text-xs text-gray-500 mb-1">${{formatPaymentMode(mode)}}</p>
              <p class="text-sm font-bold text-gray-800">₹${{parseFloat(amount).toFixed(2)}}</p>
            </div>
          `).join('');
      }} else {{
        modesGrid.innerHTML = '<p class="text-xs text-gray-400 col-span-full text-center">No payment data yet</p>';
      }}

      // Ledger table
      const tbody = document.getElementById('ledger-tbody');
      if (!entries.length) {{
        tbody.innerHTML = '<tr><td colspan="7" class="px-5 py-8 text-center text-gray-400 text-sm">No transactions yet</td></tr>';
        return;
      }}

      tbody.innerHTML = entries.map(e => {{
        const date = new Date(e.created_at).toLocaleString('en-IN', {{ dateStyle: 'medium', timeStyle: 'short' }});
        const typeBadge = e.transaction_type === 'payment'
          ? '<span class="px-2 py-1 rounded-full text-xs bg-emerald-100 text-emerald-700 font-medium">💰 Payment</span>'
          : '<span class="px-2 py-1 rounded-full text-xs bg-red-100 text-red-700 font-medium">↩️ Refund</span>';
        const statusBadge = e.status === 'completed'
          ? '<span class="px-2 py-1 rounded-full text-xs bg-green-100 text-green-700 font-medium">✓ Completed</span>'
          : '<span class="px-2 py-1 rounded-full text-xs bg-amber-100 text-amber-700 font-medium">⏳ Pending</span>';

        return `
          <tr class="border-b border-slate-50 last:border-0 hover:bg-slate-50 transition">
            <td class="px-5 py-3 text-xs text-gray-600">${{date}}</td>
            <td class="px-5 py-3 text-xs font-mono text-gray-500">${{e.order_id || '—'}}</td>
            <td class="px-5 py-3">${{typeBadge}}</td>
            <td class="px-5 py-3 text-xs font-medium text-gray-700">${{formatPaymentMode(e.payment_mode) || '—'}}</td>
            <td class="px-5 py-3 text-xs text-gray-600">${{e.description}}</td>
            <td class="px-5 py-3 text-right font-bold ${{e.transaction_type === 'payment' ? 'text-emerald-700' : 'text-red-600'}}">
              ${{e.transaction_type === 'payment' ? '+' : '−'}}₹${{parseFloat(e.amount).toFixed(2)}}
            </td>
            <td class="px-5 py-3 text-center">${{statusBadge}}</td>
          </tr>
        `;
      }}).join('');
    }} catch (e) {{
      toast('Failed to load ledger: ' + e.message, false);
    }}
  }}

  async function filterLedger() {{
    await loadFinanceLedger();
  }}

  async function refreshLedger() {{
    await loadFinanceLedger();
  }}

  document.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeModal(); }});

  async function refreshAll() {{
    await Promise.all([loadProducts(), loadOrders(), loadFinanceLedger()]);
  }}

  refreshAll();
</script>
</body>
</html>"""

# ============================================================================
# SUPER-ADMIN HUB  —  /api/super-admin/root-control?key=SECRET
# Shows ALL merchants and ALL inventory. Protected by ADMIN_SECRET_KEY.
# ============================================================================

SUPER_ADMIN_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>Super-Admin · Root Control</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    .tr-hover:hover td { background:#f8fafc; }
    .modal-wrap { transition: opacity .2s; }
  </style>
</head>
<body class="bg-slate-950 min-h-screen font-sans text-gray-100">

<!-- HEADER -->
<header class="bg-slate-900 border-b border-slate-700 sticky top-0 z-10">
  <div class="max-w-7xl mx-auto px-6 py-3 flex items-center gap-3">
    <div class="w-9 h-9 rounded-xl bg-red-600 flex items-center justify-center text-white text-lg">🛡</div>
    <div>
      <h1 class="font-bold text-base text-white leading-tight">Super-Admin · Root Control</h1>
      <p class="text-xs text-slate-400">Global merchant registry &amp; inventory management</p>
    </div>
    <div class="ml-auto flex items-center gap-2">
      <span class="w-2 h-2 rounded-full bg-red-500 animate-pulse"></span>
      <span class="text-xs text-slate-400">Restricted</span>
      <button onclick="refreshAll()" class="ml-3 text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 px-3 py-1.5 rounded-lg font-medium transition">↺ Refresh All</button>
    </div>
  </div>
</header>

<div class="max-w-7xl mx-auto px-6 py-6 space-y-8">

  <!-- TOAST -->
  <div id="toast" class="fixed top-5 right-5 z-50 hidden">
    <div id="toast-inner" class="px-5 py-3 rounded-xl shadow-lg text-sm font-medium text-white min-w-[240px]"></div>
  </div>

  <!-- ADD MERCHANT -->
  <section class="bg-slate-900 rounded-2xl border border-slate-700 overflow-hidden">
    <div class="bg-gradient-to-r from-red-700 to-rose-700 px-5 py-4 flex items-center justify-between">
      <div>
        <h2 class="text-white font-semibold">Register New Merchant</h2>
        <p class="text-red-200 text-xs mt-0.5">Add a business to the global registry</p>
      </div>
      <button onclick="toggleAddMerchant()" id="toggle-add" class="text-xs bg-white/20 hover:bg-white/30 text-white px-3 py-1.5 rounded-lg transition">+ Expand</button>
    </div>
    <div id="add-merchant-form" class="hidden p-5">
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div class="sm:col-span-2">
          <label class="block text-xs text-slate-400 mb-1">Meta Phone Number ID <span class="text-red-400">*</span></label>
          <input id="m-pid" placeholder="e.g. 1132741096588272" class="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500"/>
        </div>
        <div>
          <label class="block text-xs text-slate-400 mb-1">Business Name <span class="text-red-400">*</span></label>
          <input id="m-name" placeholder="e.g. Zara Boutique" class="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500"/>
        </div>
        <div>
          <label class="block text-xs text-slate-400 mb-1">UPI VPA <span class="text-red-400">*</span></label>
          <input id="m-upi" placeholder="e.g. business@okhdfcbank" class="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500"/>
        </div>
        <div class="sm:col-span-2">
          <label class="block text-xs text-slate-400 mb-1">WhatsApp Business Account ID (optional)</label>
          <input id="m-waba" placeholder="e.g. 1008516044874589" class="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500"/>
        </div>
      </div>
      <button onclick="addMerchant()" class="mt-4 bg-red-600 hover:bg-red-700 text-white text-sm font-medium px-5 py-2.5 rounded-lg transition">Register Merchant</button>
    </div>
  </section>

  <!-- MERCHANT REGISTRY -->
  <section>
    <div class="flex items-center justify-between mb-3">
      <h2 class="text-base font-semibold text-slate-200">Global Merchant Registry</h2>
      <span id="merchant-count" class="text-xs text-slate-500"></span>
    </div>
    <div class="bg-slate-900 rounded-2xl border border-slate-700 overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="bg-slate-800 border-b border-slate-700 text-xs uppercase tracking-wide text-slate-400">
              <th class="px-5 py-3 text-left">Phone Number ID</th>
              <th class="px-5 py-3 text-left">Business Name</th>
              <th class="px-5 py-3 text-left">UPI VPA</th>
              <th class="px-5 py-3 text-left">WABA ID</th>
              <th class="px-5 py-3 text-center">Products</th>
              <th class="px-5 py-3 text-center">Actions</th>
            </tr>
          </thead>
          <tbody id="merchant-tbody">
            <tr><td colspan="6" class="px-5 py-8 text-center text-slate-500 text-sm">Loading…</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- INVENTORY -->
  <section class="grid grid-cols-1 lg:grid-cols-2 gap-6">
    <!-- Add Product -->
    <div class="bg-slate-900 rounded-2xl border border-slate-700 overflow-hidden">
      <div class="bg-gradient-to-r from-blue-700 to-indigo-700 px-5 py-4">
        <h2 class="text-white font-semibold">Add Product</h2>
        <p class="text-blue-200 text-xs mt-0.5">Add an item to any merchant's catalog</p>
      </div>
      <div class="p-5 space-y-3">
        <select id="prod-merchant" class="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500">
          <option value="">Select merchant…</option>
        </select>
        <input id="prod-name" placeholder="Product name" class="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500"/>
        <div class="grid grid-cols-2 gap-3">
          <input id="prod-price" type="number" min="0" step="0.01" placeholder="Price (Rs.)" class="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500"/>
          <input id="prod-stock" type="number" min="0" placeholder="Stock" class="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500"/>
        </div>
        <button onclick="addProduct()" class="w-full bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-4 py-2.5 rounded-lg transition">+ Add Product</button>
      </div>
    </div>
    <!-- CSV Upload -->
    <div class="bg-slate-900 rounded-2xl border border-slate-700 overflow-hidden">
      <div class="bg-gradient-to-r from-violet-700 to-purple-800 px-5 py-4">
        <h2 class="text-white font-semibold">Bulk CSV Upload</h2>
        <p class="text-violet-200 text-xs mt-0.5">Import product list for any merchant</p>
      </div>
      <div class="p-5 space-y-3">
        <select id="csv-merchant" class="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-violet-500">
          <option value="">Select merchant…</option>
        </select>
        <label class="flex flex-col items-center justify-center w-full h-24 border-2 border-dashed border-slate-600 rounded-xl cursor-pointer hover:border-violet-500 hover:bg-violet-900/20 transition">
          <p class="text-sm text-slate-400">📄 Click to select <span class="text-violet-400">.csv file</span></p>
          <p class="text-xs text-slate-500">Columns: name, price, stock</p>
          <input id="csv-file" type="file" accept=".csv" class="hidden" onchange="updateFileLabel(this)"/>
        </label>
        <p id="csv-filename" class="text-xs text-slate-500 text-center"></p>
        <button onclick="uploadCSV()" class="w-full bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium px-4 py-2.5 rounded-lg transition">↑ Import CSV</button>
      </div>
    </div>
  </section>

  <!-- PRODUCT TABLE -->
  <section>
    <div class="flex items-center justify-between mb-3">
      <h2 class="text-base font-semibold text-slate-200">Global Product Inventory</h2>
      <div class="flex items-center gap-3">
        <select id="prod-filter" onchange="loadProducts()" class="bg-slate-800 border border-slate-600 text-slate-200 rounded-lg px-3 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-500">
          <option value="">All merchants</option>
        </select>
        <span id="product-count" class="text-xs text-slate-500"></span>
      </div>
    </div>
    <div class="bg-slate-900 rounded-2xl border border-slate-700 overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="bg-slate-800 border-b border-slate-700 text-xs uppercase tracking-wide text-slate-400">
              <th class="px-5 py-3 text-left">ID</th>
              <th class="px-5 py-3 text-left">Product</th>
              <th class="px-5 py-3 text-left">Merchant</th>
              <th class="px-5 py-3 text-right">Price</th>
              <th class="px-5 py-3 text-center">Stock</th>
              <th class="px-5 py-3 text-center">Remove</th>
            </tr>
          </thead>
          <tbody id="product-tbody">
            <tr><td colspan="6" class="px-5 py-8 text-center text-slate-500 text-sm">Loading…</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>

</div>

<!-- MERCHANT EDIT MODAL -->
<div id="modal-backdrop" class="fixed inset-0 bg-black/60 z-40 hidden" onclick="closeModal()"></div>
<div id="modal" class="fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-50 w-full max-w-lg hidden">
  <div class="bg-slate-900 border border-slate-600 rounded-2xl shadow-2xl overflow-hidden">
    <div class="bg-gradient-to-r from-red-700 to-rose-700 px-6 py-4 flex items-center justify-between">
      <div>
        <h3 class="text-white font-bold text-base">Edit Merchant Profile</h3>
        <p id="modal-phone-label" class="text-red-200 text-xs mt-0.5 font-mono"></p>
      </div>
      <button onclick="closeModal()" class="text-white/70 hover:text-white text-xl font-light">✕</button>
    </div>
    <div class="p-6 space-y-4">
      <input type="hidden" id="modal-phone-id"/>
      <div>
        <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wide mb-1.5">Business Name</label>
        <input id="modal-business-name" type="text" class="w-full bg-slate-800 border border-slate-600 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500"/>
      </div>
      <div>
        <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wide mb-1.5">UPI VPA</label>
        <input id="modal-upi-vpa" type="text" class="w-full bg-slate-800 border border-slate-600 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500"/>
      </div>
      <div>
        <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wide mb-1.5">WABA ID</label>
        <input id="modal-waba-id" type="text" class="w-full bg-slate-800 border border-slate-600 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-red-500"/>
      </div>
    </div>
    <div class="px-6 pb-6 flex gap-3">
      <button onclick="closeModal()" class="flex-1 border border-slate-600 text-slate-300 text-sm font-medium px-4 py-2.5 rounded-xl hover:bg-slate-800 transition">Cancel</button>
      <button onclick="saveMerchant()" class="flex-1 bg-red-600 hover:bg-red-700 text-white text-sm font-bold px-4 py-2.5 rounded-xl transition">Save Changes</button>
    </div>
  </div>
</div>

<script>
  let _merchants = [];

  async function api(path, opts = {}) {
    const res = await fetch('/api' + path, { headers: {'Content-Type':'application/json'}, ...opts });
    if (res.status === 204) return null;
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || JSON.stringify(data));
    return data;
  }

  function toast(msg, ok = true) {
    const el = document.getElementById('toast');
    const inner = document.getElementById('toast-inner');
    inner.textContent = msg;
    inner.className = 'px-5 py-3 rounded-xl shadow-lg text-sm font-medium text-white min-w-[240px] ' + (ok ? 'bg-emerald-600' : 'bg-red-600');
    el.classList.remove('hidden');
    setTimeout(() => el.classList.add('hidden'), 3500);
  }

  function updateFileLabel(input) {
    document.getElementById('csv-filename').textContent = input.files.length ? '📎 ' + input.files[0].name : '';
  }

  function toggleAddMerchant() {
    const form = document.getElementById('add-merchant-form');
    const btn  = document.getElementById('toggle-add');
    const hidden = form.classList.toggle('hidden');
    btn.textContent = hidden ? '+ Expand' : '− Collapse';
  }

  function stockColor(s) {
    if (s > 5) return 'border-emerald-400 bg-emerald-900/40 text-emerald-300';
    if (s > 0) return 'border-amber-400 bg-amber-900/40 text-amber-300';
    return 'border-red-400 bg-red-900/40 text-red-300';
  }

  function stockControl(id, stock) {
    return `<div class="flex items-center justify-center gap-1" id="sc-${id}">
      <button onclick="adjStock(${id},-1)" class="w-7 h-7 rounded-lg border border-slate-600 bg-slate-800 hover:bg-red-900 hover:border-red-500 text-slate-300 hover:text-red-400 font-bold flex items-center justify-center">−</button>
      <input id="si-${id}" type="number" min="0" value="${stock}"
        onchange="setStock(${id},this)" onkeydown="if(event.key==='Enter')this.blur()"
        class="w-14 text-center text-sm font-semibold border rounded-lg px-1 py-1 bg-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500 ${stockColor(stock)}"/>
      <button onclick="adjStock(${id},1)" class="w-7 h-7 rounded-lg border border-slate-600 bg-slate-800 hover:bg-emerald-900 hover:border-emerald-500 text-slate-300 hover:text-emerald-400 font-bold flex items-center justify-center">+</button>
    </div>`;
  }

  async function loadMerchants() {
    _merchants = await api('/merchants/');
    const productCounts = {};
    try {
      const all = await api('/products/');
      all.forEach(p => { productCounts[p.merchant_id] = (productCounts[p.merchant_id] || 0) + 1; });
    } catch(_) {}

    ['prod-merchant','csv-merchant','prod-filter'].forEach(id => {
      const sel = document.getElementById(id);
      const prev = sel.value;
      sel.innerHTML = id === 'prod-filter' ? '<option value="">All merchants</option>' : '<option value="">Select merchant…</option>';
      _merchants.forEach(m => {
        const o = document.createElement('option');
        o.value = m.phone_number_id; o.textContent = m.business_name;
        sel.appendChild(o);
      });
      sel.value = prev;
    });

    document.getElementById('merchant-count').textContent = _merchants.length + ' merchant(s)';
    const tbody = document.getElementById('merchant-tbody');
    if (!_merchants.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="px-5 py-8 text-center text-slate-500 text-sm">No merchants registered.</td></tr>';
      return;
    }
    tbody.innerHTML = _merchants.map(m => `
      <tr class="tr-hover border-b border-slate-800 last:border-0">
        <td class="px-5 py-3 font-mono text-xs text-slate-400">${m.phone_number_id}</td>
        <td class="px-5 py-3 font-semibold text-white">
          <a href="/api/admin/${m.phone_number_id}/dashboard" target="_blank"
             class="hover:text-emerald-400 transition" title="Open merchant dashboard">
            ${m.business_name} ↗
          </a>
        </td>
        <td class="px-5 py-3 font-mono text-xs text-slate-400">${m.upi_vpa}</td>
        <td class="px-5 py-3 text-xs text-slate-500">${m.whatsapp_business_account_id || '—'}</td>
        <td class="px-5 py-3 text-center">
          <span class="px-2 py-0.5 rounded-full text-xs font-medium bg-blue-900/50 text-blue-300">
            ${productCounts[m.phone_number_id] || 0}
          </span>
        </td>
        <td class="px-5 py-3 text-center flex items-center justify-center gap-2">
          <button onclick='openEditModal(${JSON.stringify(m)})'
            class="text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-600 px-3 py-1.5 rounded-lg font-medium transition">
            ✏️ Edit
          </button>
          <button onclick="delMerchant('${m.phone_number_id}','${m.business_name.replace(/'/g,"\\'")}')"
            class="text-xs text-red-400 hover:text-red-300 border border-red-900 hover:border-red-600 px-3 py-1.5 rounded-lg transition">
            🗑
          </button>
        </td>
      </tr>`).join('');
  }

  async function loadProducts() {
    const filter = document.getElementById('prod-filter').value;
    const products = await api('/products/' + (filter ? '?merchant_id=' + encodeURIComponent(filter) : ''));
    const merchantMap = {};
    _merchants.forEach(m => { merchantMap[m.phone_number_id] = m.business_name; });
    document.getElementById('product-count').textContent = products.length + ' product(s)';
    const tbody = document.getElementById('product-tbody');
    if (!products.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="px-5 py-8 text-center text-slate-500 text-sm">No products found.</td></tr>';
      return;
    }
    tbody.innerHTML = products.map(p => `
      <tr class="tr-hover border-b border-slate-800 last:border-0" id="row-${p.id}">
        <td class="px-5 py-3 text-xs text-slate-500 font-mono">#${p.id}</td>
        <td class="px-5 py-3 font-medium text-white">${p.name}</td>
        <td class="px-5 py-3 text-xs text-slate-400">${merchantMap[p.merchant_id] || p.merchant_id}</td>
        <td class="px-5 py-3 text-right font-medium text-slate-200">₹${parseFloat(p.price).toFixed(2)}</td>
        <td class="px-4 py-2.5 text-center">${stockControl(p.id, p.stock)}</td>
        <td class="px-5 py-3 text-center">
          <button onclick="delProduct(${p.id},'${p.name.replace(/'/g,"\\'")}')"
            class="text-xs text-red-400 hover:text-red-300 border border-red-900 hover:border-red-600 px-3 py-1.5 rounded-lg transition">🗑</button>
        </td>
      </tr>`).join('');
  }

  async function refreshAll() { await loadMerchants(); await loadProducts(); }

  async function addMerchant() {
    const payload = {
      phone_number_id: document.getElementById('m-pid').value.trim(),
      business_name:   document.getElementById('m-name').value.trim(),
      upi_vpa:         document.getElementById('m-upi').value.trim(),
      whatsapp_business_account_id: document.getElementById('m-waba').value.trim() || null,
    };
    if (!payload.phone_number_id || !payload.business_name || !payload.upi_vpa) {
      toast('Phone Number ID, Business Name, and UPI VPA are required.', false); return;
    }
    try {
      await api('/merchants/', { method:'POST', body: JSON.stringify(payload) });
      ['m-pid','m-name','m-upi','m-waba'].forEach(id => document.getElementById(id).value = '');
      toast('Merchant registered!');
      await loadMerchants();
    } catch(e) { toast('Error: ' + e.message, false); }
  }

  async function delMerchant(id, name) {
    if (!confirm('Delete merchant "' + name + '" and ALL their products/orders? This cannot be undone.')) return;
    try {
      await api('/merchants/' + encodeURIComponent(id), { method:'DELETE' });
      toast('Merchant deleted.');
      await refreshAll();
    } catch(e) { toast('Error: ' + e.message, false); }
  }

  async function addProduct() {
    const merchant_id = document.getElementById('prod-merchant').value;
    const name  = document.getElementById('prod-name').value.trim();
    const price = parseFloat(document.getElementById('prod-price').value);
    const stock = parseInt(document.getElementById('prod-stock').value);
    if (!merchant_id) { toast('Select a merchant.', false); return; }
    if (!name)        { toast('Product name required.', false); return; }
    if (isNaN(price)) { toast('Invalid price.', false); return; }
    if (isNaN(stock)) { toast('Invalid stock.', false); return; }
    try {
      await api('/products/', { method:'POST', body: JSON.stringify({ merchant_id, name, price, stock }) });
      document.getElementById('prod-name').value = document.getElementById('prod-price').value = document.getElementById('prod-stock').value = '';
      toast('Product added!');
      await loadMerchants(); await loadProducts();
    } catch(e) { toast('Error: ' + e.message, false); }
  }

  async function uploadCSV() {
    const merchant_id = document.getElementById('csv-merchant').value;
    const fileInput   = document.getElementById('csv-file');
    if (!merchant_id)            { toast('Select a merchant.', false); return; }
    if (!fileInput.files.length) { toast('Select a CSV file.', false); return; }
    const form = new FormData();
    form.append('merchant_id', merchant_id);
    form.append('file', fileInput.files[0]);
    try {
      const res = await fetch('/api/admin/upload-csv', { method:'POST', body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || JSON.stringify(data));
      toast('Imported ' + data.imported + ' product(s)!');
      fileInput.value = '';
      document.getElementById('csv-filename').textContent = '';
      await loadMerchants(); await loadProducts();
    } catch(e) { toast('Error: ' + e.message, false); }
  }

  async function adjStock(id, delta) {
    try {
      const r = await api('/products/' + id + '/stock?delta=' + delta, { method:'PATCH' });
      updateStockUI(id, r.stock);
    } catch(e) { toast('Error: ' + e.message, false); }
  }

  async function setStock(id, input) {
    const val = parseInt(input.value);
    if (isNaN(val) || val < 0) { toast('Invalid value.', false); return; }
    try {
      const r = await api('/products/' + id + '/stock?value=' + val, { method:'PATCH' });
      updateStockUI(id, r.stock);
      toast('Stock → ' + r.stock);
    } catch(e) { toast('Error: ' + e.message, false); }
  }

  function updateStockUI(id, s) {
    const input = document.getElementById('si-' + id);
    if (!input) return;
    input.value = s;
    const dark  = ['border-emerald-400','bg-emerald-900/40','text-emerald-300',
                   'border-amber-400','bg-amber-900/40','text-amber-300',
                   'border-red-400','bg-red-900/40','text-red-300'];
    dark.forEach(c => input.classList.remove(c));
    stockColor(s).split(' ').forEach(c => input.classList.add(c));
    const row = document.getElementById('row-' + id);
    if (row) { row.style.background='#14532d33'; setTimeout(()=>{row.style.background='';},700); }
  }

  async function delProduct(id, name) {
    if (!confirm('Remove "' + name + '"?')) return;
    try {
      await api('/products/' + id, { method:'DELETE' });
      toast('Removed.');
      await loadMerchants(); await loadProducts();
    } catch(e) { toast('Error: ' + e.message, false); }
  }

  function openEditModal(m) {
    document.getElementById('modal-phone-id').value      = m.phone_number_id;
    document.getElementById('modal-phone-label').textContent = 'ID: ' + m.phone_number_id;
    document.getElementById('modal-business-name').value = m.business_name;
    document.getElementById('modal-upi-vpa').value       = m.upi_vpa;
    document.getElementById('modal-waba-id').value       = m.whatsapp_business_account_id || '';
    document.getElementById('modal-backdrop').classList.remove('hidden');
    document.getElementById('modal').classList.remove('hidden');
  }

  function closeModal() {
    document.getElementById('modal-backdrop').classList.add('hidden');
    document.getElementById('modal').classList.add('hidden');
  }

  async function saveMerchant() {
    const phone_number_id = document.getElementById('modal-phone-id').value;
    const business_name   = document.getElementById('modal-business-name').value.trim();
    const upi_vpa         = document.getElementById('modal-upi-vpa').value.trim();
    const waba_id         = document.getElementById('modal-waba-id').value.trim();
    if (!business_name || !upi_vpa) { toast('Name and UPI VPA required.', false); return; }
    try {
      await api('/merchants/' + encodeURIComponent(phone_number_id), {
        method: 'PATCH',
        body: JSON.stringify({ phone_number_id, business_name, upi_vpa, whatsapp_business_account_id: waba_id || null }),
      });
      toast('Profile updated!');
      closeModal();
      await loadMerchants();
    } catch(e) { toast('Error: ' + e.message, false); }
  }

  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

  (async () => { await loadMerchants(); await loadProducts(); })();
</script>
</body>
</html>"""

# ============================================================================
# Routes
# ============================================================================

@router.get("/admin/{phone_number_id}/dashboard", response_class=HTMLResponse, include_in_schema=False)
def merchant_dashboard(phone_number_id: str, db: Session = Depends(get_db)):
    merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == phone_number_id
    ).first()
    if not merchant:
        return HTMLResponse(
            f"""<html><body style="font-family:sans-serif;padding:2rem;background:#fff8f8">
            <h2 style="color:#b91c1c">404 — Merchant Not Found</h2>
            <p>No merchant is registered with Phone Number ID <code>{phone_number_id}</code>.</p>
            </body></html>""",
            status_code=404,
        )
    return HTMLResponse(content=_merchant_dashboard_html(merchant))


@router.get("/super-admin/root-control", response_class=HTMLResponse, include_in_schema=False)
def super_admin_hub(key: str = ""):
    """Super-admin dashboard with global merchant and inventory management."""
    secret = os.getenv("ADMIN_SECRET_KEY", "")
    if not secret:
        return HTMLResponse(
            """<html><body style="font-family:sans-serif;padding:2rem;background:#0f0f0f;color:#fff">
            <h2 style="color:#f87171">⚠ ADMIN_SECRET_KEY not set</h2>
            <p>Add <code>ADMIN_SECRET_KEY</code> to your Replit Secrets panel, then restart the server.</p>
            </body></html>""",
            status_code=503,
        )
    if key != secret:
        return HTMLResponse(
            """<html><body style="font-family:sans-serif;padding:2rem;background:#0f0f0f;color:#fff">
            <h2 style="color:#f87171">403 — Forbidden</h2>
            <p>Invalid or missing key. Access denied.</p>
            </body></html>""",
            status_code=403,
        )
    return HTMLResponse(content=SUPER_ADMIN_HTML)


# ============================================================================
# Finance Ledger API Endpoints
# ============================================================================

@router.get("/admin/finance/ledger/{merchant_id}")
def get_finance_ledger(
    merchant_id: str,
    db: Session = Depends(get_db),
    transaction_type: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """Get complete finance ledger for a merchant."""
    merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == merchant_id
    ).first()
    if not merchant:
        raise HTTPException(status_code=404, detail=f"Merchant '{merchant_id}' not found")

    query = db.query(models.FinanceLedger).filter(
        models.FinanceLedger.merchant_id == merchant_id
    )

    if transaction_type:
        query = query.filter(models.FinanceLedger.transaction_type == transaction_type)
    if status:
        query = query.filter(models.FinanceLedger.status == status)

    entries = query.order_by(models.FinanceLedger.created_at.desc()).offset(offset).limit(limit).all()

    all_entries = db.query(models.FinanceLedger).filter(
        models.FinanceLedger.merchant_id == merchant_id
    ).all()

    total_revenue = sum(
        float(e.amount) for e in all_entries 
        if e.transaction_type == "payment" and e.status == "completed"
    )
    total_refunded = sum(
        float(e.amount) for e in all_entries 
        if e.transaction_type == "refund" and e.status == "completed"
    )
    pending_payments = sum(
        float(e.amount) for e in all_entries 
        if e.transaction_type == "payment" and e.status == "pending"
    )
    
    payment_modes = {}
    for entry in all_entries:
        if entry.payment_mode and entry.transaction_type == "payment" and entry.status == "completed":
            payment_modes[entry.payment_mode] = payment_modes.get(entry.payment_mode, 0) + float(entry.amount)

    refund_count = len([e for e in all_entries if e.transaction_type == "refund"])

    summary = {
        "total_revenue": f"{total_revenue:.2f}",
        "total_refunded": f"{total_refunded:.2f}",
        "pending_payments": f"{pending_payments:.2f}",
        "net_settlement": f"{total_revenue - total_refunded:.2f}",
        "transaction_count": len(entries),
        "refund_count": refund_count,
        "payment_modes": payment_modes,
    }

    return {
        "summary": summary,
        "entries": [
            {
                "id": e.id,
                "merchant_id": e.merchant_id,
                "order_id": e.order_id,
                "transaction_type": e.transaction_type,
                "description": e.description,
                "amount": str(e.amount),
                "payment_mode": e.payment_mode,
                "status": e.status,
                "reference_id": e.reference_id,
                "created_at": e.created_at,
                "processed_at": e.processed_at,
            }
            for e in entries
        ],
        "period": "all-time",
    }


@router.get("/admin/finance/orders/{merchant_id}")
def get_merchant_orders_with_payments(
    merchant_id: str,
    db: Session = Depends(get_db),
):
    """Get all orders for a merchant with payment mode and financial status."""
    merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == merchant_id
    ).first()
    if not merchant:
        raise HTTPException(status_code=404, detail=f"Merchant '{merchant_id}' not found")

    orders = db.query(models.Order).filter(
        models.Order.merchant_id == merchant_id
    ).order_by(models.Order.created_at.desc()).all()

    return [
        {
            "id": o.id,
            "order_id": o.order_id,
            "user_phone": o.user_phone,
            "items": o.items,
            "total_amount": str(o.total_amount),
            "payment_status": o.payment_status,
            "payment_mode": o.payment_mode,
            "order_status": o.order_status,
            "delivery_address": o.delivery_address,
            "carrier_name": o.carrier_name,
            "tracking_number": o.tracking_number,
            "paid_at": o.paid_at,
            "created_at": o.created_at,
        }
        for o in orders
    ]


# ============================================================================
# Order Status Update with Finance Ledger Integration
# ============================================================================

@router.patch("/orders/{order_id}/status", tags=["orders"])
def update_order_status(
    order_id: str,
    db: Session = Depends(get_db),
    status: str | None = None,
    order_status: str | None = None,
    payment_mode: str | None = None,
    carrier_name: str | None = None,
    tracking_number: str | None = None,
    refund_reason: str | None = None,
):
    """Update order status and automatically create finance ledger entries."""
    order = db.query(models.Order).filter(models.Order.order_id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail=f"Order '{order_id}' not found")

    # Update payment status and create ledger entry if marked as paid
    if status == "paid":
        order.payment_status = "paid"
        order.paid_at = datetime.utcnow()
        
        # Create revenue entry in ledger
        ledger_entry = models.FinanceLedger(
            merchant_id=order.merchant_id,
            order_id=order.order_id,
            transaction_type="payment",
            description=f"Payment received for order {order.order_id}",
            amount=order.total_amount,
            payment_mode=order.payment_mode,
            status="completed",
            processed_at=datetime.utcnow(),
        )
        db.add(ledger_entry)

    # Update order status
    if order_status:
        order.order_status = order_status

        # If refund initiated, create ledger entry
        if order_status == "refund_initiated":
            refund_amt = order.total_amount
            order.refund_amount = refund_amt
            order.refund_reason = refund_reason or "Customer requested refund"
            
            refund_entry = models.FinanceLedger(
                merchant_id=order.merchant_id,
                order_id=order.order_id,
                transaction_type="refund",
                description=f"Refund initiated for order {order.order_id}: {order.refund_reason}",
                amount=refund_amt,
                payment_mode=order.payment_mode,
                status="pending",
            )
            db.add(refund_entry)

        # If refund completed
        if order_status == "refund_completed":
            order.payment_status = "refunded"
            
            refund_entry = db.query(models.FinanceLedger).filter(
                models.FinanceLedger.order_id == order.order_id,
                models.FinanceLedger.transaction_type == "refund",
            ).first()
            if refund_entry:
                refund_entry.status = "completed"
                refund_entry.processed_at = datetime.utcnow()

    # Update shipping info
    if carrier_name:
        order.carrier_name = carrier_name
    if tracking_number:
        order.tracking_number = tracking_number

    db.commit()
    db.refresh(order)

    return {
        "order_id": order.order_id,
        "payment_status": order.payment_status,
        "order_status": order.order_status,
        "carrier_name": order.carrier_name,
        "tracking_number": order.tracking_number,
        "total_amount": str(order.total_amount),
        "paid_at": order.paid_at,
    }


# ============================================================================
# Shared API endpoints
# ============================================================================

@router.post("/admin/upload-csv", tags=["admin"])
async def upload_csv(
    merchant_id: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == merchant_id
    ).first()
    if not merchant:
        raise HTTPException(status_code=404, detail=f"Merchant '{merchant_id}' not found.")
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted.")

    content = await file.read()
    text    = content.decode("utf-8-sig").strip()
    reader  = csv.DictReader(io.StringIO(text))

    required = {"name", "price", "stock"}
    if not reader.fieldnames or not required.issubset({f.strip().lower() for f in reader.fieldnames}):
        raise HTTPException(
            status_code=422,
            detail=f"CSV must contain columns: name, price, stock. Got: {reader.fieldnames}",
        )

    imported, errors = 0, []
    for i, row in enumerate(reader, start=2):
        row  = {k.strip().lower(): v.strip() for k, v in row.items()}
        name = row.get("name", "").strip()
        if not name:
            errors.append(f"Row {i}: missing name — skipped")
            continue
        try:
            price = float(row.get("price", "0"))
            stock = int(float(row.get("stock", "0")))
        except ValueError:
            errors.append(f"Row {i}: invalid price/stock — skipped")
            continue
        db.add(models.Product(merchant_id=merchant_id, name=name, price=price, stock=stock))
        imported += 1

    db.commit()
    return {"imported": imported, "merchant": merchant.business_name, "errors": errors}