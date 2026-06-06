import { useState, useEffect, useRef } from "react";

const API = "/api";

type Merchant = {
  phone_number_id: string;
  business_name: string;
  upi_vpa: string;
  whatsapp_business_account_id?: string;
};
type Product = { id: number; name: string; price: number; stock: number; merchant_id: string };
type Order = {
  id: number;
  order_id: string;
  user_phone: string;
  items: { name: string; price: number; qty: number }[];
  total_amount: number;
  payment_status: string;
  order_status?: string;
  merchant_id: string;
  delivery_address?: string;
  carrier_name?: string;
  tracking_number?: string;
  created_at: string;
};
type ChatMessage = { from: "customer" | "agent"; text: string; time: string };

function now() {
  return new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
}

async function apiFetch(path: string, opts?: RequestInit) {
  const res = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) throw new Error(await res.text());
  if (res.status === 204) return null;
  return res.json();
}

// ─── Setup Tab ─────────────────────────────────────────────────────────────────

function SetupTab() {
  const [merchants, setMerchants] = useState<Merchant[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [mForm, setMForm] = useState({
    phone_number_id: "",
    business_name: "",
    upi_vpa: "",
    whatsapp_business_account_id: "",
  });
  const [pForm, setPForm] = useState({ name: "", price: "", stock: "", merchant_id: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    const [m, p] = await Promise.all([apiFetch("/merchants/"), apiFetch("/products/")]);
    setMerchants(m);
    setProducts(p);
  };

  useEffect(() => { load(); }, []);

  const addMerchant = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await apiFetch("/merchants/", { method: "POST", body: JSON.stringify(mForm) });
      setMForm({ phone_number_id: "", business_name: "", upi_vpa: "", whatsapp_business_account_id: "" });
      await load();
    } catch (err: any) { setError(err.message); }
    setBusy(false);
  };

  const addProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await apiFetch("/products/", {
        method: "POST",
        body: JSON.stringify({
          ...pForm,
          price: parseFloat(pForm.price),
          stock: parseInt(pForm.stock),
        }),
      });
      setPForm({ name: "", price: "", stock: "", merchant_id: "" });
      await load();
    } catch (err: any) { setError(err.message); }
    setBusy(false);
  };

  const delMerchant = async (phoneNumberId: string) => {
    await apiFetch(`/merchants/${phoneNumberId}`, { method: "DELETE" });
    await load();
  };

  const delProduct = async (id: number) => {
    await apiFetch(`/products/${id}`, { method: "DELETE" });
    await load();
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Merchants */}
      <div>
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
          <div className="bg-gradient-to-r from-emerald-500 to-teal-500 px-5 py-4">
            <h3 className="text-white font-semibold text-base">Merchants</h3>
            <p className="text-emerald-100 text-xs mt-0.5">Businesses using your ordering agent</p>
          </div>
          <form onSubmit={addMerchant} className="p-5 space-y-3 border-b border-gray-100">
            <div className="grid grid-cols-1 gap-3">
              <div>
                <input
                  className="input-field"
                  placeholder="Meta Phone Number ID (e.g. 1132741096588272)"
                  value={mForm.phone_number_id}
                  onChange={e => setMForm(f => ({ ...f, phone_number_id: e.target.value }))}
                  required
                />
                <p className="text-xs text-gray-400 mt-1 ml-1">
                  Meta Developers → WhatsApp → API Setup → Phone Number ID
                </p>
              </div>
              <input
                className="input-field"
                placeholder="Business name (e.g. Zara Boutique)"
                value={mForm.business_name}
                onChange={e => setMForm(f => ({ ...f, business_name: e.target.value }))}
                required
              />
              <input
                className="input-field"
                placeholder="UPI VPA (e.g. business@okhdfcbank)"
                value={mForm.upi_vpa}
                onChange={e => setMForm(f => ({ ...f, upi_vpa: e.target.value }))}
                required
              />
              <input
                className="input-field"
                placeholder="WhatsApp Business Account ID (optional)"
                value={mForm.whatsapp_business_account_id}
                onChange={e => setMForm(f => ({ ...f, whatsapp_business_account_id: e.target.value }))}
              />
            </div>
            <button type="submit" disabled={busy} className="w-full btn-primary">
              {busy ? "Adding..." : "+ Add Merchant"}
            </button>
          </form>
          <div className="divide-y divide-gray-50">
            {merchants.length === 0 && (
              <p className="text-center text-gray-400 text-sm py-6">No merchants yet. Add one above.</p>
            )}
            {merchants.map(m => (
              <div key={m.phone_number_id} className="flex items-start justify-between px-5 py-3 hover:bg-gray-50">
                <div className="min-w-0 flex-1 mr-3">
                  <p className="font-medium text-gray-800 text-sm">{m.business_name}</p>
                  <p className="text-xs text-gray-400 mt-0.5">{m.upi_vpa}</p>
                  <div className="flex flex-wrap gap-1.5 mt-1.5">
                    <span className="inline-flex items-center gap-1 text-xs bg-emerald-50 text-emerald-700 border border-emerald-100 px-2 py-0.5 rounded-full font-mono">
                      ID: {m.phone_number_id}
                    </span>
                    {m.whatsapp_business_account_id && (
                      <span className="inline-flex items-center gap-1 text-xs bg-blue-50 text-blue-600 border border-blue-100 px-2 py-0.5 rounded-full font-mono">
                        WABA: {m.whatsapp_business_account_id}
                      </span>
                    )}
                  </div>
                </div>
                <button
                  onClick={() => delMerchant(m.phone_number_id)}
                  className="text-red-400 hover:text-red-600 text-xs px-2 py-1 rounded hover:bg-red-50 transition-colors flex-shrink-0"
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Products */}
      <div>
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
          <div className="bg-gradient-to-r from-blue-500 to-indigo-500 px-5 py-4">
            <h3 className="text-white font-semibold text-base">Products / Menu</h3>
            <p className="text-blue-100 text-xs mt-0.5">Items customers can order</p>
          </div>
          <form onSubmit={addProduct} className="p-5 space-y-3 border-b border-gray-100">
            {merchants.length === 0 ? (
              <p className="text-xs text-amber-600 bg-amber-50 px-3 py-2 rounded-lg">
                Add a merchant first before adding products.
              </p>
            ) : (
              <>
                <select
                  className="input-field"
                  value={pForm.merchant_id}
                  onChange={e => setPForm(f => ({ ...f, merchant_id: e.target.value }))}
                  required
                >
                  <option value="">Select merchant</option>
                  {merchants.map(m => (
                    <option key={m.phone_number_id} value={m.phone_number_id}>{m.business_name}</option>
                  ))}
                </select>
                <input
                  className="input-field"
                  placeholder="Product name (e.g. Premium Silk Saree)"
                  value={pForm.name}
                  onChange={e => setPForm(f => ({ ...f, name: e.target.value }))}
                  required
                />
                <div className="grid grid-cols-2 gap-3">
                  <input
                    className="input-field"
                    placeholder="Price (Rs.)"
                    type="number"
                    min="0"
                    step="0.01"
                    value={pForm.price}
                    onChange={e => setPForm(f => ({ ...f, price: e.target.value }))}
                    required
                  />
                  <input
                    className="input-field"
                    placeholder="Stock qty"
                    type="number"
                    min="0"
                    value={pForm.stock}
                    onChange={e => setPForm(f => ({ ...f, stock: e.target.value }))}
                    required
                  />
                </div>
                <button type="submit" disabled={busy} className="w-full btn-primary bg-blue-600 hover:bg-blue-700">
                  {busy ? "Adding..." : "+ Add Product"}
                </button>
              </>
            )}
          </form>
          <div className="divide-y divide-gray-50">
            {products.length === 0 && (
              <p className="text-center text-gray-400 text-sm py-6">No products yet.</p>
            )}
            {products.map(p => {
              const merchant = merchants.find(m => m.phone_number_id === p.merchant_id);
              return (
                <div key={p.id} className="flex items-center justify-between px-5 py-3 hover:bg-gray-50">
                  <div>
                    <p className="font-medium text-gray-800 text-sm">{p.name}</p>
                    <p className="text-xs text-gray-400">
                      Rs.{Number(p.price).toFixed(2)} · Stock: {p.stock} · {merchant?.business_name ?? "?"}
                    </p>
                  </div>
                  <button
                    onClick={() => delProduct(p.id)}
                    className="text-red-400 hover:text-red-600 text-xs px-2 py-1 rounded hover:bg-red-50 transition-colors"
                  >
                    Remove
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {error && (
        <div className="lg:col-span-2 text-red-600 bg-red-50 border border-red-200 rounded-xl px-4 py-3 text-sm">
          Error: {error}
        </div>
      )}
    </div>
  );
}

// ─── Test Tab ──────────────────────────────────────────────────────────────────

function TestTab() {
  const [merchants, setMerchants] = useState<Merchant[]>([]);
  const [selectedMerchant, setSelectedMerchant] = useState<string>("");
  const [fromPhone, setFromPhone] = useState("919876543210");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [rawPayload, setRawPayload] = useState(false);
  const [payloadText, setPayloadText] = useState("");
  const chatRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    apiFetch("/merchants/").then(setMerchants);
  }, []);

  useEffect(() => {
    if (chatRef.current) {
      chatRef.current.scrollTop = chatRef.current.scrollHeight;
    }
  }, [messages]);

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() && !rawPayload) return;
    if (!selectedMerchant) return;

    let payload: Record<string, unknown>;
    let displayText = input.trim();

    if (rawPayload) {
      try {
        payload = JSON.parse(payloadText);
        displayText = payloadText;
      } catch {
        alert("Invalid JSON payload");
        return;
      }
    } else {
      payload = {
        message: input.trim(),
        from_phone: fromPhone,
        phone_number_id: selectedMerchant,
      };
    }

    setSending(true);
    setMessages(prev => [...prev, { from: "customer", text: displayText, time: now() }]);
    setInput("");

    try {
      const res = await apiFetch("/webhook", { method: "POST", body: JSON.stringify(payload) });
      if (res?.reply) {
        setMessages(prev => [...prev, { from: "agent", text: res.reply, time: now() }]);
      } else {
        setMessages(prev => [...prev, {
          from: "agent",
          text: `[${res?.status ?? "unknown"}] ${res?.detail ?? ""}`,
          time: now(),
        }]);
      }
    } catch (err: any) {
      setMessages(prev => [...prev, { from: "agent", text: `Error: ${err.message}`, time: now() }]);
    }
    setSending(false);
  };

  const activeMerchant = merchants.find(m => m.phone_number_id === selectedMerchant);
  const quickMessages = ["hi", "products", "order saree", "order 2 bag", "cart", "checkout", "clear cart", "help"];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
      <div className="lg:col-span-2 space-y-4">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-4">
          <h3 className="font-semibold text-gray-700 text-sm">Simulation Settings</h3>

          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1.5">Merchant</label>
            {merchants.length === 0 ? (
              <p className="text-xs text-amber-600 bg-amber-50 px-3 py-2 rounded-lg">
                No merchants found. Go to Setup tab first.
              </p>
            ) : (
              <select
                className="input-field"
                value={selectedMerchant}
                onChange={e => setSelectedMerchant(e.target.value)}
              >
                <option value="">Select a merchant</option>
                {merchants.map(m => (
                  <option key={m.phone_number_id} value={m.phone_number_id}>
                    {m.business_name}
                  </option>
                ))}
              </select>
            )}
            {activeMerchant && (
              <p className="text-xs text-gray-400 mt-1.5 ml-1 font-mono">
                ID: {activeMerchant.phone_number_id} · UPI: {activeMerchant.upi_vpa}
              </p>
            )}
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1.5">Customer Phone (simulated)</label>
            <input
              className="input-field"
              value={fromPhone}
              onChange={e => setFromPhone(e.target.value)}
              placeholder="919876543210"
            />
          </div>

          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="raw"
              checked={rawPayload}
              onChange={e => setRawPayload(e.target.checked)}
              className="rounded"
            />
            <label htmlFor="raw" className="text-xs text-gray-600">
              Send raw JSON (Meta webhook format)
            </label>
          </div>

          {rawPayload && (
            <textarea
              className="input-field font-mono text-xs h-32 resize-none"
              value={payloadText}
              onChange={e => setPayloadText(e.target.value)}
              placeholder={`{\n  "object": "whatsapp_business_account",\n  "entry": [...]\n}`}
            />
          )}

          <div>
            <p className="text-xs font-medium text-gray-500 mb-2">Quick test messages</p>
            <div className="flex flex-wrap gap-2">
              {quickMessages.map(msg => (
                <button
                  key={msg}
                  type="button"
                  onClick={() => setInput(msg)}
                  className="text-xs bg-gray-100 hover:bg-emerald-100 hover:text-emerald-700 text-gray-600 px-3 py-1.5 rounded-full transition-colors"
                >
                  {msg}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="bg-blue-50 border border-blue-100 rounded-xl p-4">
          <p className="text-xs font-semibold text-blue-700 mb-1">Webhook Verify Token</p>
          <code className="text-xs text-blue-600 font-mono break-all">whatsapp_agent_token</code>
          <p className="text-xs text-blue-500 mt-2">
            Set this in Meta Developers → WhatsApp → Configuration → Webhook.
          </p>
        </div>
      </div>

      {/* WhatsApp simulator */}
      <div className="lg:col-span-3">
        <div
          className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden flex flex-col"
          style={{ height: "580px" }}
        >
          <div className="bg-emerald-600 px-4 py-3 flex items-center gap-3">
            <div className="w-9 h-9 rounded-full bg-emerald-400 flex items-center justify-center text-white font-bold text-sm flex-shrink-0">
              {activeMerchant?.business_name?.[0] ?? "?"}
            </div>
            <div>
              <p className="text-white font-semibold text-sm leading-tight">
                {activeMerchant?.business_name ?? "Select a merchant"}
              </p>
              <p className="text-emerald-200 text-xs">WhatsApp Business</p>
            </div>
          </div>

          <div
            ref={chatRef}
            className="flex-1 overflow-y-auto px-4 py-4 space-y-3"
            style={{
              backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%2325d366' fill-opacity='0.04'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`,
              backgroundColor: "#e5ddd5",
            }}
          >
            {messages.length === 0 && (
              <div className="flex items-center justify-center h-full">
                <div className="text-center text-gray-400">
                  <div className="text-4xl mb-2">💬</div>
                  <p className="text-sm">Type a message to test your agent</p>
                  <p className="text-xs mt-1">Try "hi" or "products"</p>
                </div>
              </div>
            )}
            {messages.map((msg, i) => (
              <div key={i} className={`flex ${msg.from === "customer" ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-xs rounded-2xl px-4 py-2.5 shadow-sm ${
                    msg.from === "customer"
                      ? "bg-emerald-500 text-white rounded-br-md"
                      : "bg-white text-gray-800 rounded-bl-md"
                  }`}
                >
                  <pre
                    className={`text-sm whitespace-pre-wrap font-sans leading-relaxed ${
                      msg.from === "customer" ? "text-white" : "text-gray-800"
                    }`}
                  >
                    {msg.text}
                  </pre>
                  {msg.from === "agent" && msg.text.includes("upi://") && (() => {
                    const match = msg.text.match(/upi:\/\/[^\s\n)]+/);
                    if (!match) return null;
                    return (
                      <a
                        href={match[0]}
                        className="mt-2 flex items-center gap-1.5 bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs px-3 py-2 rounded-lg font-medium hover:bg-emerald-100 transition-colors"
                      >
                        <span>💳</span>
                        <span>Open UPI Payment</span>
                      </a>
                    );
                  })()}
                  <p className={`text-xs mt-1 text-right ${msg.from === "customer" ? "text-emerald-200" : "text-gray-400"}`}>
                    {msg.time}
                  </p>
                </div>
              </div>
            ))}
            {sending && (
              <div className="flex justify-start">
                <div className="bg-white rounded-2xl rounded-bl-md px-4 py-2.5 shadow-sm">
                  <div className="flex gap-1 items-center h-5">
                    <span className="w-2 h-2 rounded-full bg-gray-300 animate-bounce" style={{ animationDelay: "0ms" }} />
                    <span className="w-2 h-2 rounded-full bg-gray-300 animate-bounce" style={{ animationDelay: "150ms" }} />
                    <span className="w-2 h-2 rounded-full bg-gray-300 animate-bounce" style={{ animationDelay: "300ms" }} />
                  </div>
                </div>
              </div>
            )}
          </div>

          <form
            onSubmit={sendMessage}
            className="bg-gray-50 border-t border-gray-100 px-3 py-3 flex items-center gap-2"
          >
            <input
              className="flex-1 bg-white border border-gray-200 rounded-full px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-400 focus:border-transparent"
              placeholder={selectedMerchant ? "Type a message..." : "Select a merchant first"}
              value={rawPayload ? "" : input}
              onChange={e => setInput(e.target.value)}
              disabled={!selectedMerchant || rawPayload}
            />
            <button
              type="submit"
              disabled={sending || !selectedMerchant}
              className="w-10 h-10 rounded-full bg-emerald-500 hover:bg-emerald-600 disabled:bg-gray-300 text-white flex items-center justify-center transition-colors flex-shrink-0"
            >
              <svg viewBox="0 0 24 24" fill="currentColor" className="w-5 h-5">
                <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z" />
              </svg>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

// ─── Orders Tab ────────────────────────────────────────────────────────────────

function OrdersTab() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [merchants, setMerchants] = useState<Merchant[]>([]);
  const [filter, setFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    const [o, m] = await Promise.all([
      apiFetch(`/orders/${filter ? `?merchant_id=${encodeURIComponent(filter)}` : ""}`),
      apiFetch("/merchants/"),
    ]);
    setOrders(o);
    setMerchants(m);
    setLoading(false);
  };

  useEffect(() => { load(); }, [filter]);

  const statusColor: Record<string, string> = {
    pending: "bg-amber-100 text-amber-700",
    paid: "bg-emerald-100 text-emerald-700",
    failed: "bg-red-100 text-red-700",
  };

  const orderStatusColor: Record<string, string> = {
    new: "bg-blue-100 text-blue-700",
    processing: "bg-indigo-100 text-indigo-700",
    shipped: "bg-amber-100 text-amber-800",
    delivered: "bg-emerald-100 text-emerald-700",
    refund_initiated: "bg-red-100 text-red-600",
  };

  const orderStatusLabel: Record<string, string> = {
    new: "New", processing: "Processing", shipped: "Shipped",
    delivered: "Delivered", refund_initiated: "Refund Initiated",
  };

  const markPaid = async (orderId: string) => {
    await apiFetch(`/orders/${orderId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: "paid", order_status: "processing" }),
    });
    await load();
  };

  return (
    <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
      <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between gap-4 flex-wrap">
        <div>
          <h3 className="font-semibold text-gray-800">All Orders</h3>
          <p className="text-xs text-gray-400 mt-0.5">{orders.length} total orders</p>
        </div>
        <div className="flex items-center gap-3">
          <select
            className="input-field text-sm py-1.5"
            value={filter}
            onChange={e => setFilter(e.target.value)}
          >
            <option value="">All merchants</option>
            {merchants.map(m => (
              <option key={m.phone_number_id} value={m.phone_number_id}>
                {m.business_name}
              </option>
            ))}
          </select>
          <button
            onClick={load}
            className="text-sm text-emerald-600 hover:text-emerald-700 font-medium px-3 py-1.5 bg-emerald-50 rounded-lg"
          >
            Refresh
          </button>
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-gray-400 text-sm">Loading orders...</div>
      ) : orders.length === 0 ? (
        <div className="py-16 text-center">
          <div className="text-4xl mb-2">📦</div>
          <p className="text-gray-400 text-sm">No orders yet. Test your agent!</p>
        </div>
      ) : (
        <div className="divide-y divide-gray-50">
          {orders.map(order => {
            const merchant = merchants.find(m => m.phone_number_id === order.merchant_id);
            const upiLink = merchant
              ? `upi://pay?pa=${encodeURIComponent(merchant.upi_vpa)}&pn=${encodeURIComponent(merchant.business_name)}&am=${Number(order.total_amount).toFixed(2)}&tn=${order.order_id}&cu=INR`
              : null;
            return (
              <div key={order.id} className="px-5 py-4 hover:bg-gray-50">
                <div className="flex items-start justify-between gap-4 flex-wrap">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono font-semibold text-gray-800 text-sm">{order.order_id}</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${statusColor[order.payment_status] ?? "bg-gray-100 text-gray-600"}`}>
                        {order.payment_status}
                      </span>
                      {order.order_status && (
                        <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${orderStatusColor[order.order_status] ?? "bg-gray-100 text-gray-600"}`}>
                          {orderStatusLabel[order.order_status] ?? order.order_status}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-gray-500 mt-1">
                      From: +{order.user_phone} · {merchant?.business_name ?? "Unknown merchant"}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {order.items.map((item, i) => (
                        <span key={i} className="text-xs bg-gray-100 text-gray-600 px-2 py-1 rounded">
                          {item.name} × {item.qty}
                        </span>
                      ))}
                    </div>
                    {order.delivery_address && (
                      <p className="mt-2 text-xs text-gray-500 flex items-start gap-1">
                        <span>📍</span>
                        <span>{order.delivery_address}</span>
                      </p>
                    )}
                  </div>
                  <div className="text-right flex-shrink-0">
                    <p className="font-bold text-gray-800">₹{Number(order.total_amount).toFixed(2)}</p>
                    <p className="text-xs text-gray-400 mt-0.5">
                      {order.created_at ? new Date(order.created_at).toLocaleString("en-IN") : ""}
                    </p>
                    <div className="flex gap-2 mt-2 justify-end">
                      {upiLink && (
                        <a
                          href={upiLink}
                          className="text-xs bg-emerald-500 text-white px-3 py-1.5 rounded-lg hover:bg-emerald-600 transition-colors"
                        >
                          Pay UPI
                        </a>
                      )}
                      {order.payment_status === "pending" && (
                        <button
                          onClick={() => markPaid(order.order_id)}
                          className="text-xs border border-emerald-300 text-emerald-700 px-3 py-1.5 rounded-lg hover:bg-emerald-50 transition-colors"
                        >
                          Mark Paid
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

// ─── Main Dashboard ─────────────────────────────────────────────────────────────

type Tab = "setup" | "test" | "orders";

export default function Dashboard() {
  const [tab, setTab] = useState<Tab>("setup");

  const tabs: { id: Tab; label: string; icon: string }[] = [
    { id: "setup", label: "Setup", icon: "⚙️" },
    { id: "test", label: "Test Agent", icon: "💬" },
    { id: "orders", label: "Orders", icon: "📦" },
  ];

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="bg-white border-b border-gray-100 shadow-sm">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-emerald-500 rounded-xl flex items-center justify-center">
              <svg viewBox="0 0 24 24" fill="white" className="w-6 h-6">
                <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413z" />
              </svg>
            </div>
            <div>
              <h1 className="text-lg font-bold text-gray-900">WhatsApp Ordering Agent</h1>
              <p className="text-xs text-gray-500">Multi-tenant · phone_number_id routing</p>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6">
        <div className="bg-gradient-to-r from-emerald-500 to-teal-600 rounded-2xl p-5 mb-6 text-white">
          <h2 className="font-semibold text-base mb-3">Getting Started</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {[
              { step: "1", title: "Add a merchant", desc: "Paste the Meta Phone Number ID, business name, and UPI VPA" },
              { step: "2", title: "Add products", desc: "Add items with price and stock levels to the merchant's catalog" },
              { step: "3", title: "Test the agent", desc: "Simulate WhatsApp messages and verify the UPI link is generated" },
            ].map(s => (
              <div key={s.step} className="flex items-start gap-3">
                <span className="w-7 h-7 bg-white/20 rounded-full flex items-center justify-center text-sm font-bold flex-shrink-0">
                  {s.step}
                </span>
                <div>
                  <p className="font-medium text-sm">{s.title}</p>
                  <p className="text-emerald-100 text-xs mt-0.5">{s.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="flex gap-1 bg-white border border-gray-100 rounded-xl p-1 mb-6 shadow-sm w-fit">
          {tabs.map(t => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                tab === t.id
                  ? "bg-emerald-500 text-white shadow-sm"
                  : "text-gray-500 hover:text-gray-700 hover:bg-gray-50"
              }`}
            >
              <span>{t.icon}</span>
              <span>{t.label}</span>
            </button>
          ))}
        </div>

        {tab === "setup" && <SetupTab />}
        {tab === "test" && <TestTab />}
        {tab === "orders" && <OrdersTab />}
      </div>
    </div>
  );
}
