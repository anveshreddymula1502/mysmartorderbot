import csv
import io
from fastapi import APIRouter, Depends, File, Form, UploadFile, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from typing import Optional
from database import get_db
import models

router = APIRouter()

# ---------------------------------------------------------------------------
# Admin HTML Dashboard
# ---------------------------------------------------------------------------

ADMIN_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Admin Dashboard — WhatsApp Ordering Agent</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    .modal-backdrop { transition: opacity 0.2s; }
    .modal-card    { transition: transform 0.2s, opacity 0.2s; }
    .table-row:hover td { background: #f8fafc; }
    .badge-pending { background:#fef3c7; color:#92400e; }
    .badge-paid    { background:#d1fae5; color:#065f46; }
    .badge-oos     { background:#fee2e2; color:#991b1b; }
  </style>
</head>
<body class="bg-slate-50 min-h-screen font-sans text-gray-800">

<!-- ── HEADER ─────────────────────────────────────────────────────────── -->
<header class="bg-white border-b border-slate-200 shadow-sm sticky top-0 z-10">
  <div class="max-w-7xl mx-auto px-6 py-3 flex items-center gap-3">
    <div class="w-9 h-9 rounded-xl bg-emerald-500 flex items-center justify-center text-white text-lg">🛠</div>
    <div>
      <h1 class="font-bold text-base text-gray-900 leading-tight">Admin Dashboard</h1>
      <p class="text-xs text-gray-400">WhatsApp Ordering Agent · Merchant &amp; Inventory Management</p>
    </div>
    <div class="ml-auto flex items-center gap-2">
      <span id="status-dot" class="w-2 h-2 rounded-full bg-emerald-500 inline-block animate-pulse"></span>
      <span class="text-xs text-gray-400">Live</span>
      <button onclick="refreshAll()" class="ml-3 text-xs bg-emerald-50 hover:bg-emerald-100 text-emerald-700 px-3 py-1.5 rounded-lg font-medium transition">↺ Refresh All</button>
    </div>
  </div>
</header>

<div class="max-w-7xl mx-auto px-6 py-6 space-y-8">

  <!-- ── TOAST ────────────────────────────────────────────────────────── -->
  <div id="toast" class="fixed top-5 right-5 z-50 hidden">
    <div id="toast-inner" class="px-5 py-3 rounded-xl shadow-lg text-sm font-medium text-white min-w-[240px]"></div>
  </div>

  <!-- ── MERCHANTS ─────────────────────────────────────────────────────── -->
  <section>
    <div class="flex items-center justify-between mb-3">
      <h2 class="text-base font-semibold text-gray-700">Registered Merchants</h2>
      <span id="merchant-count" class="text-xs text-gray-400"></span>
    </div>
    <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="bg-slate-50 border-b border-slate-100 text-xs uppercase tracking-wide text-slate-500">
              <th class="px-5 py-3 text-left">Phone Number ID</th>
              <th class="px-5 py-3 text-left">Business Name</th>
              <th class="px-5 py-3 text-left">UPI VPA</th>
              <th class="px-5 py-3 text-left">WABA ID</th>
              <th class="px-5 py-3 text-center">Products</th>
              <th class="px-5 py-3 text-center">Actions</th>
            </tr>
          </thead>
          <tbody id="merchant-tbody">
            <tr><td colspan="6" class="px-5 py-8 text-center text-gray-400 text-sm">Loading…</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- ── INVENTORY MANAGEMENT ──────────────────────────────────────────── -->
  <section class="grid grid-cols-1 lg:grid-cols-2 gap-6">

    <!-- Manual Add Product -->
    <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div class="bg-gradient-to-r from-blue-500 to-indigo-500 px-5 py-4">
        <h2 class="text-white font-semibold">Add Single Product</h2>
        <p class="text-blue-100 text-xs mt-0.5">Add an item directly to any merchant's catalog</p>
      </div>
      <div class="p-5 space-y-3">
        <div>
          <label class="block text-xs font-medium text-slate-500 mb-1">Merchant</label>
          <select id="prod-merchant" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400">
            <option value="">Select merchant…</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-medium text-slate-500 mb-1">Product Name</label>
          <input id="prod-name" type="text" placeholder="e.g. Premium Silk Saree" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400" />
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="block text-xs font-medium text-slate-500 mb-1">Price (Rs.)</label>
            <input id="prod-price" type="number" min="0" step="0.01" placeholder="0.00" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400" />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-500 mb-1">Stock Qty</label>
            <input id="prod-stock" type="number" min="0" placeholder="0" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400" />
          </div>
        </div>
        <button onclick="addProduct()" class="w-full bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-4 py-2.5 rounded-lg transition">
          + Add Product
        </button>
      </div>
    </div>

    <!-- CSV Upload -->
    <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div class="bg-gradient-to-r from-violet-500 to-purple-600 px-5 py-4">
        <h2 class="text-white font-semibold">Bulk Upload via CSV</h2>
        <p class="text-violet-100 text-xs mt-0.5">Upload a product list for any merchant at once</p>
      </div>
      <div class="p-5 space-y-4">
        <div>
          <label class="block text-xs font-medium text-slate-500 mb-1">Merchant</label>
          <select id="csv-merchant" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-violet-400">
            <option value="">Select merchant…</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-medium text-slate-500 mb-1">CSV File</label>
          <label class="flex flex-col items-center justify-center w-full h-32 border-2 border-dashed border-slate-200 rounded-xl cursor-pointer hover:border-violet-300 hover:bg-violet-50 transition" id="csv-drop">
            <div class="text-center">
              <div class="text-2xl mb-1">📄</div>
              <p class="text-sm text-slate-500">Click to select <span class="font-medium text-violet-600">.csv file</span></p>
              <p class="text-xs text-slate-400 mt-0.5">Columns: name, price, stock</p>
            </div>
            <input id="csv-file" type="file" accept=".csv" class="hidden" onchange="updateFileLabel(this)" />
          </label>
          <p id="csv-filename" class="text-xs text-slate-400 mt-1 text-center"></p>
        </div>
        <div class="bg-slate-50 rounded-lg p-3 text-xs text-slate-500 font-mono space-y-0.5">
          <p class="font-semibold text-slate-600 mb-1">Expected CSV format:</p>
          <p>name,price,stock</p>
          <p>Premium Silk Saree,1499.00,5</p>
          <p>Handmade Leather Bag,799.00,3</p>
        </div>
        <button onclick="uploadCSV()" class="w-full bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium px-4 py-2.5 rounded-lg transition">
          ↑ Upload &amp; Import CSV
        </button>
      </div>
    </div>
  </section>

  <!-- ── PRODUCTS TABLE ────────────────────────────────────────────────── -->
  <section>
    <div class="flex items-center justify-between mb-3">
      <h2 class="text-base font-semibold text-gray-700">Current Product Inventory</h2>
      <div class="flex items-center gap-3">
        <select id="prod-filter" onchange="loadProducts()" class="border border-slate-200 rounded-lg px-3 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-400">
          <option value="">All merchants</option>
        </select>
        <span id="product-count" class="text-xs text-gray-400"></span>
      </div>
    </div>
    <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="bg-slate-50 border-b border-slate-100 text-xs uppercase tracking-wide text-slate-500">
              <th class="px-5 py-3 text-left">ID</th>
              <th class="px-5 py-3 text-left">Product Name</th>
              <th class="px-5 py-3 text-left">Merchant</th>
              <th class="px-5 py-3 text-right">Price</th>
              <th class="px-5 py-3 text-center">Stock</th>
              <th class="px-5 py-3 text-center">Actions</th>
            </tr>
          </thead>
          <tbody id="product-tbody">
            <tr><td colspan="6" class="px-5 py-8 text-center text-gray-400 text-sm">Loading…</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>

</div>

<!-- ── MERCHANT EDIT MODAL ───────────────────────────────────────────────── -->
<div id="modal-backdrop" class="fixed inset-0 bg-black/40 z-40 hidden modal-backdrop" onclick="closeModal()"></div>
<div id="modal" class="fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-50 w-full max-w-lg hidden modal-card">
  <div class="bg-white rounded-2xl shadow-2xl overflow-hidden">
    <div class="bg-gradient-to-r from-emerald-500 to-teal-500 px-6 py-4 flex items-center justify-between">
      <div>
        <h3 class="text-white font-bold text-base">Edit Merchant Profile</h3>
        <p id="modal-phone-label" class="text-emerald-100 text-xs mt-0.5 font-mono"></p>
      </div>
      <button onclick="closeModal()" class="text-white/70 hover:text-white text-xl font-light leading-none">✕</button>
    </div>
    <div class="p-6 space-y-4">
      <input type="hidden" id="modal-phone-id" />
      <div>
        <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5">Business Name</label>
        <input id="modal-business-name" type="text" class="w-full border border-slate-200 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-400" placeholder="e.g. Zara Boutique" />
      </div>
      <div>
        <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5">UPI VPA (Payment Handle)</label>
        <input id="modal-upi-vpa" type="text" class="w-full border border-slate-200 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-400" placeholder="e.g. business@okhdfcbank" />
      </div>
      <div>
        <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5">WhatsApp Business Account ID</label>
        <input id="modal-waba-id" type="text" class="w-full border border-slate-200 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-400" placeholder="e.g. 1008516044874589" />
      </div>
    </div>
    <div class="px-6 pb-6 flex gap-3">
      <button onclick="closeModal()" class="flex-1 border border-slate-200 text-slate-600 text-sm font-medium px-4 py-2.5 rounded-xl hover:bg-slate-50 transition">
        Cancel
      </button>
      <button onclick="saveMerchant()" class="flex-1 bg-emerald-500 hover:bg-emerald-600 text-white text-sm font-bold px-4 py-2.5 rounded-xl transition">
        Save Changes
      </button>
    </div>
  </div>
</div>

<script>
  let _merchants = [];
  let _products  = [];

  // ── Helpers ────────────────────────────────────────────────────────────

  async function api(path, opts = {}) {
    const res = await fetch('/api' + path, {
      headers: { 'Content-Type': 'application/json' },
      ...opts,
    });
    if (res.status === 204) return null;
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || JSON.stringify(data));
    return data;
  }

  function toast(msg, ok = true) {
    const el = document.getElementById('toast');
    const inner = document.getElementById('toast-inner');
    inner.textContent = msg;
    inner.className = 'px-5 py-3 rounded-xl shadow-lg text-sm font-medium text-white min-w-[240px] '
      + (ok ? 'bg-emerald-600' : 'bg-red-600');
    el.classList.remove('hidden');
    setTimeout(() => el.classList.add('hidden'), 3500);
  }

  function updateFileLabel(input) {
    const label = document.getElementById('csv-filename');
    label.textContent = input.files.length ? '📎 ' + input.files[0].name : '';
  }

  function stockColor(stock) {
    if (stock > 5) return 'border-emerald-300 bg-emerald-50 text-emerald-800';
    if (stock > 0) return 'border-amber-300 bg-amber-50 text-amber-800';
    return 'border-red-300 bg-red-50 text-red-700';
  }

  function stockControl(id, stock) {
    return `
      <div class="flex items-center justify-center gap-1" id="stock-ctrl-${id}">
        <button onclick="adjustStock(${id}, -1)"
          class="w-7 h-7 rounded-lg border border-slate-200 bg-white hover:bg-red-50 hover:border-red-300 text-gray-600 hover:text-red-600 text-base font-bold flex items-center justify-center transition select-none"
          title="Decrease by 1">−</button>
        <input
          id="stock-input-${id}"
          type="number"
          min="0"
          value="${stock}"
          onchange="setStock(${id}, this)"
          onkeydown="if(event.key==='Enter') this.blur()"
          class="w-14 text-center text-sm font-semibold border rounded-lg px-1 py-1 focus:outline-none focus:ring-2 focus:ring-emerald-400 ${stockColor(stock)}"
          title="Type a value and press Enter or click away to set"
        />
        <button onclick="adjustStock(${id}, +1)"
          class="w-7 h-7 rounded-lg border border-slate-200 bg-white hover:bg-emerald-50 hover:border-emerald-300 text-gray-600 hover:text-emerald-600 text-base font-bold flex items-center justify-center transition select-none"
          title="Increase by 1">+</button>
      </div>`;
  }

  // ── Data loaders ───────────────────────────────────────────────────────

  async function loadMerchants() {
    try {
      _merchants = await api('/merchants/');
    } catch(e) {
      _merchants = [];
    }
    // update dropdowns
    ['prod-merchant', 'csv-merchant', 'prod-filter'].forEach(id => {
      const sel = document.getElementById(id);
      const prev = sel.value;
      sel.innerHTML = id === 'prod-filter'
        ? '<option value="">All merchants</option>'
        : '<option value="">Select merchant…</option>';
      _merchants.forEach(m => {
        const opt = document.createElement('option');
        opt.value = m.phone_number_id;
        opt.textContent = m.business_name;
        sel.appendChild(opt);
      });
      sel.value = prev;
    });

    document.getElementById('merchant-count').textContent = _merchants.length + ' merchant(s)';

    const tbody = document.getElementById('merchant-tbody');
    if (!_merchants.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="px-5 py-8 text-center text-gray-400 text-sm">No merchants found.</td></tr>';
      return;
    }

    const productCounts = {};
    _products.forEach(p => { productCounts[p.merchant_id] = (productCounts[p.merchant_id] || 0) + 1; });

    tbody.innerHTML = _merchants.map(m => `
      <tr class="table-row border-b border-slate-50 last:border-0">
        <td class="px-5 py-3 font-mono text-xs text-slate-500">${m.phone_number_id}</td>
        <td class="px-5 py-3 font-semibold text-gray-800">${m.business_name}</td>
        <td class="px-5 py-3 font-mono text-xs text-slate-500">${m.upi_vpa}</td>
        <td class="px-5 py-3 text-xs text-slate-400">${m.whatsapp_business_account_id || '<span class="italic">—</span>'}</td>
        <td class="px-5 py-3 text-center">
          <span class="px-2 py-0.5 rounded-full text-xs font-medium bg-blue-50 text-blue-600">
            ${productCounts[m.phone_number_id] || 0}
          </span>
        </td>
        <td class="px-5 py-3 text-center">
          <button onclick='openEditModal(${JSON.stringify(m)})'
            class="text-xs bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200 px-3 py-1.5 rounded-lg font-medium transition">
            ✏️ Edit Profile
          </button>
        </td>
      </tr>
    `).join('');
  }

  async function loadProducts() {
    const filter = document.getElementById('prod-filter').value;
    try {
      _products = await api('/products/' + (filter ? '?merchant_id=' + encodeURIComponent(filter) : ''));
    } catch(e) {
      _products = [];
    }

    document.getElementById('product-count').textContent = _products.length + ' product(s)';

    const merchantMap = {};
    _merchants.forEach(m => { merchantMap[m.phone_number_id] = m.business_name; });

    const tbody = document.getElementById('product-tbody');
    if (!_products.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="px-5 py-8 text-center text-gray-400 text-sm">No products found.</td></tr>';
      return;
    }

    tbody.innerHTML = _products.map(p => `
      <tr class="table-row border-b border-slate-50 last:border-0" id="row-${p.id}">
        <td class="px-5 py-3 text-xs text-slate-400 font-mono">#${p.id}</td>
        <td class="px-5 py-3 font-medium text-gray-800">${p.name}</td>
        <td class="px-5 py-3 text-xs text-slate-500">${merchantMap[p.merchant_id] || p.merchant_id}</td>
        <td class="px-5 py-3 text-right font-medium text-gray-700">₹${parseFloat(p.price).toFixed(2)}</td>
        <td class="px-4 py-2.5 text-center">${stockControl(p.id, p.stock)}</td>
        <td class="px-5 py-3 text-center">
          <button onclick="deleteProduct(${p.id}, '${p.name.replace(/'/g, "\\'")}')"
            class="text-xs text-red-400 hover:text-red-600 border border-red-100 hover:border-red-300 px-3 py-1.5 rounded-lg transition">
            🗑 Remove
          </button>
        </td>
      </tr>
    `).join('');
  }

  async function refreshAll() {
    await loadMerchants();
    await loadProducts();
    loadMerchants(); // re-render merchant table with updated product counts
  }

  // ── Add single product ─────────────────────────────────────────────────

  async function addProduct() {
    const merchant_id = document.getElementById('prod-merchant').value;
    const name  = document.getElementById('prod-name').value.trim();
    const price = parseFloat(document.getElementById('prod-price').value);
    const stock = parseInt(document.getElementById('prod-stock').value);

    if (!merchant_id) { toast('Select a merchant first.', false); return; }
    if (!name)        { toast('Product name is required.', false); return; }
    if (isNaN(price)) { toast('Enter a valid price.', false); return; }
    if (isNaN(stock)) { toast('Enter a valid stock quantity.', false); return; }

    try {
      await api('/products/', { method: 'POST', body: JSON.stringify({ merchant_id, name, price, stock }) });
      document.getElementById('prod-name').value  = '';
      document.getElementById('prod-price').value = '';
      document.getElementById('prod-stock').value = '';
      toast('Product added successfully!');
      await loadProducts();
      await loadMerchants();
    } catch(e) {
      toast('Error: ' + e.message, false);
    }
  }

  // ── CSV upload ──────────────────────────────────────────────────────────

  async function uploadCSV() {
    const merchant_id = document.getElementById('csv-merchant').value;
    const fileInput   = document.getElementById('csv-file');

    if (!merchant_id)          { toast('Select a merchant first.', false); return; }
    if (!fileInput.files.length) { toast('Choose a CSV file first.', false); return; }

    const form = new FormData();
    form.append('merchant_id', merchant_id);
    form.append('file', fileInput.files[0]);

    try {
      const res = await fetch('/api/admin/upload-csv', { method: 'POST', body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || JSON.stringify(data));
      toast(`Imported ${data.imported} product(s) successfully!`);
      fileInput.value = '';
      document.getElementById('csv-filename').textContent = '';
      await loadProducts();
      await loadMerchants();
    } catch(e) {
      toast('Error: ' + e.message, false);
    }
  }

  // ── Stock adjustment ────────────────────────────────────────────────────

  async function adjustStock(id, delta) {
    const input = document.getElementById('stock-input-' + id);
    if (!input) return;
    try {
      const res = await api('/products/' + id + '/stock?delta=' + delta, { method: 'PATCH' });
      updateStockUI(id, res.stock);
    } catch(e) {
      toast('Stock update failed: ' + e.message, false);
    }
  }

  async function setStock(id, inputEl) {
    const val = parseInt(inputEl.value);
    if (isNaN(val) || val < 0) {
      toast('Stock must be a non-negative number.', false);
      inputEl.value = inputEl.dataset.prev ?? 0;
      return;
    }
    try {
      const res = await api('/products/' + id + '/stock?value=' + val, { method: 'PATCH' });
      updateStockUI(id, res.stock);
      toast('Stock set to ' + res.stock + ' for "' + res.name + '"');
    } catch(e) {
      toast('Stock update failed: ' + e.message, false);
    }
  }

  function updateStockUI(id, newStock) {
    const input = document.getElementById('stock-input-' + id);
    if (!input) return;
    input.value = newStock;
    input.dataset.prev = newStock;
    // Re-apply color classes
    const allColors = ['border-emerald-300','bg-emerald-50','text-emerald-800',
                       'border-amber-300','bg-amber-50','text-amber-800',
                       'border-red-300','bg-red-50','text-red-700'];
    allColors.forEach(c => input.classList.remove(c));
    stockColor(newStock).split(' ').forEach(c => input.classList.add(c));
    // Flash the row green briefly
    const row = document.getElementById('row-' + id);
    if (row) {
      row.style.background = '#f0fdf4';
      setTimeout(() => { row.style.background = ''; }, 800);
    }
    // Update the product count in merchant table (re-render not needed, count unchanged)
  }

  // ── Delete product ──────────────────────────────────────────────────────

  async function deleteProduct(id, name) {
    if (!confirm('Remove "' + name + '" from inventory?')) return;
    try {
      await api('/products/' + id, { method: 'DELETE' });
      toast('Product removed.');
      await loadProducts();
      await loadMerchants();
    } catch(e) {
      toast('Error: ' + e.message, false);
    }
  }

  // ── Edit modal ──────────────────────────────────────────────────────────

  function openEditModal(merchant) {
    document.getElementById('modal-phone-id').value       = merchant.phone_number_id;
    document.getElementById('modal-phone-label').textContent = 'ID: ' + merchant.phone_number_id;
    document.getElementById('modal-business-name').value  = merchant.business_name;
    document.getElementById('modal-upi-vpa').value        = merchant.upi_vpa;
    document.getElementById('modal-waba-id').value        = merchant.whatsapp_business_account_id || '';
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

    if (!business_name) { toast('Business name cannot be empty.', false); return; }
    if (!upi_vpa)       { toast('UPI VPA cannot be empty.', false);       return; }

    try {
      await api('/merchants/' + encodeURIComponent(phone_number_id), {
        method: 'PATCH',
        body: JSON.stringify({
          phone_number_id,
          business_name,
          upi_vpa,
          whatsapp_business_account_id: waba_id || null,
        }),
      });
      toast('Merchant profile updated!');
      closeModal();
      await loadMerchants();
      await loadProducts();
    } catch(e) {
      toast('Error: ' + e.message, false);
    }
  }

  // ── Keyboard shortcuts ─────────────────────────────────────────────────
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

  // ── Init ───────────────────────────────────────────────────────────────
  (async () => {
    await loadMerchants();
    await loadProducts();
    await loadMerchants(); // re-render with product counts populated
  })();
</script>
</body>
</html>
"""


@router.get("/admin/upload-catalog", response_class=HTMLResponse, include_in_schema=False)
def admin_dashboard():
    return HTMLResponse(content=ADMIN_HTML)


# ---------------------------------------------------------------------------
# CSV Bulk Upload endpoint
# ---------------------------------------------------------------------------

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
    text = content.decode("utf-8-sig").strip()  # strip BOM if present

    reader = csv.DictReader(io.StringIO(text))
    required = {"name", "price", "stock"}
    if not reader.fieldnames or not required.issubset({f.strip().lower() for f in reader.fieldnames}):
        raise HTTPException(
            status_code=422,
            detail=f"CSV must contain columns: name, price, stock. Got: {reader.fieldnames}",
        )

    imported = 0
    errors = []
    for i, row in enumerate(reader, start=2):
        row = {k.strip().lower(): v.strip() for k, v in row.items()}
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

        product = models.Product(
            merchant_id=merchant_id,
            name=name,
            price=price,
            stock=stock,
        )
        db.add(product)
        imported += 1

    db.commit()
    return {
        "imported": imported,
        "merchant": merchant.business_name,
        "errors": errors,
    }
