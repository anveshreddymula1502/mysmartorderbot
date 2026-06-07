import uuid
import re
from urllib.parse import quote
from fastapi import APIRouter, Depends, Request, Query
from sqlalchemy.orm import Session
from database import get_db
import models

router = APIRouter()

VERIFY_TOKEN = "whatsapp_agent_token"

# ---------------------------------------------------------------------------
# In-memory session store  key: (user_phone, merchant_id: str)
# ---------------------------------------------------------------------------
_sessions: dict = {}


def _session_key(user_phone: str, merchant_id: str) -> tuple:
    return (user_phone, merchant_id)


def _get_session(user_phone: str, merchant_id: str) -> dict:
    key = _session_key(user_phone, merchant_id)
    if key not in _sessions:
        _sessions[key] = {
            "state": "idle",            # idle | awaiting_qty | awaiting_address
            "awaiting_product_id": None,
            "cart": [],
            "pending_cart": [],         # locked cart items waiting for address
            "pending_total": 0.0,       # locked total waiting for address
        }
    return _sessions[key]


def _clear_session(user_phone: str, merchant_id: str):
    _sessions.pop(_session_key(user_phone, merchant_id), None)


def _cart_summary(cart: list, prefix: str = "Your cart:") -> str:
    if not cart:
        return "Your cart is empty."
    lines = [f"{prefix}\n"]
    total = 0.0
    for item in cart:
        subtotal = float(item["price"]) * item["qty"]
        total += subtotal
        lines.append(f"  {item['qty']}x {item['name']} — Rs.{subtotal:.2f}")
    lines.append(f"\nTotal: Rs.{total:.2f}")
    return "\n".join(lines)


def generate_upi_link(upi_vpa: str, business_name: str, amount: float, order_id: str) -> str:
    encoded_name = quote(business_name)
    return f"upi://pay?pa={upi_vpa}&pn={encoded_name}&am={amount:.2f}&tn={order_id}&cu=INR"


def _find_product(query: str, merchant_id: str, db: Session):
    products = (
        db.query(models.Product)
        .filter(models.Product.merchant_id == merchant_id)
        .all()
    )
    query = query.lower().strip()
    for p in products:
        if query in p.name.lower() or p.name.lower() in query:
            return p
    query_tokens = set(query.split())
    for p in products:
        name_tokens = set(p.name.lower().split())
        if query_tokens & name_tokens:
            return p
    return None


def _parse_order_intent(text: str):
    ORDER_KW = r"(?:order|buy|add|i want|get me|give me|purchase|want)"
    m = re.match(rf"^{ORDER_KW}\s+(\d+)\s+(.+)", text, re.I)
    if m:
        return int(m.group(1)), m.group(2).strip()
    m = re.match(rf"^{ORDER_KW}\s+(.+?)\s+x?(\d+)$", text, re.I)
    if m:
        return int(m.group(2)), m.group(1).strip()
    m = re.match(rf"^{ORDER_KW}\s+(.+)", text, re.I)
    if m:
        return None, m.group(1).strip()
    return None, None


def parse_and_respond(body: str, merchant_id: str, user_phone: str, db: Session) -> str:
    text = body.strip()
    text_lower = text.lower()
    session = _get_session(user_phone, merchant_id)

    # ── 1. Clear / cancel — always honoured ──────────────────────────────
    if any(kw in text_lower for kw in ["clear cart", "cancel", "start over", "reset"]):
        _clear_session(user_phone, merchant_id)
        return "Order cancelled. Type *products* to see our menu."

    # ── 2. Awaiting delivery address ─────────────────────────────────────
    if session["state"] == "awaiting_address":
        # Let user review locked cart
        if any(kw in text_lower for kw in ["cart", "my order", "what i ordered", "summary"]):
            pending = session["pending_cart"]
            return (
                _cart_summary(pending, "Locked order summary:")
                + f"\n\nTotal: Rs.{session['pending_total']:.2f}"
                + "\n\n📍 Please send your *full delivery address* (with PIN code) to confirm."
            )

        # Treat anything else as the delivery address
        delivery_address = text.strip()
        if len(delivery_address) < 10:
            return (
                "That address looks too short 🤔\n\n"
                "Please send your *complete delivery address* including:\n"
                "  • Flat/House No. & Street\n"
                "  • Area / Locality\n"
                "  • City & PIN code"
            )

        merchant = db.query(models.Merchant).filter(
            models.Merchant.phone_number_id == merchant_id
        ).first()
        if not merchant:
            _clear_session(user_phone, merchant_id)
            return "Something went wrong. Please type *hi* to start again."

        pending_cart  = session["pending_cart"]
        pending_total = session["pending_total"]

        # Final stock check before committing
        for item in pending_cart:
            product = db.query(models.Product).filter(
                models.Product.id == item["product_id"]
            ).first()
            if not product or product.stock < item["qty"]:
                _clear_session(user_phone, merchant_id)
                return (
                    f"⚠️ Sorry — stock changed while we waited.\n"
                    f"Type *products* to see updated availability and start a fresh order."
                )

        order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        items_snapshot = [
            {
                "product_id": i["product_id"],
                "name": i["name"],
                "price": float(i["price"]),
                "qty": i["qty"],
            }
            for i in pending_cart
        ]

        order = models.Order(
            order_id=order_id,
            user_phone=user_phone,
            items=items_snapshot,
            total_amount=pending_total,
            payment_status="pending",
            merchant_id=merchant_id,
            delivery_address=delivery_address,
        )
        db.add(order)
        db.commit()

        upi_link = generate_upi_link(
            merchant.upi_vpa, merchant.business_name, pending_total, order_id
        )
        _clear_session(user_phone, merchant_id)

        cart_lines = "\n".join(
            f"  {i['qty']}x {i['name']} — Rs.{float(i['price']) * i['qty']:.2f}"
            for i in items_snapshot
        )
        return (
            f"✅ Hooray!!\n"
            f"Please complete the payment to confirm your order\n"
            f"{cart_lines}\n\n"
            f"Total: Rs.{pending_total:.2f}\n"
            f"Order ID: {order_id}\n"
            f"📍 Deliver to: {delivery_address}\n\n"
            f"Pay now:\n"
            f"{upi_link}\n\n"
            f"(Tap the link to open your UPI app. We'll dispatch after payment is confirmed.)"
        )

    # ── 3. Show cart ──────────────────────────────────────────────────────
    if any(kw in text_lower for kw in ["cart", "my order", "what i ordered"]):
        summary = _cart_summary(session["cart"])
        if session["cart"]:
            summary += "\n\nType *checkout* to pay, or *add [product]* for more."
        return summary

    # ── 4. Checkout — lock cart and ask for address ───────────────────────
    if any(kw in text_lower for kw in ["checkout", "pay", "confirm order", "place order", "done"]):
        if not session["cart"]:
            return "Your cart is empty. Type *products* to see our menu."

        # Validate stock at lock time
        for item in session["cart"]:
            product = db.query(models.Product).filter(
                models.Product.id == item["product_id"]
            ).first()
            if not product:
                return f"Product '{item['name']}' is no longer available. Type *clear cart* to start over."
            if product.stock < item["qty"]:
                return (
                    f"⚠️ Sorry, only {product.stock} unit(s) of *{product.name}* left.\n"
                    "Type *cart* to review, or *clear cart* to start over."
                )

        total = sum(float(i["price"]) * i["qty"] for i in session["cart"])

        # Lock cart into session and switch state
        session["pending_cart"]  = list(session["cart"])
        session["pending_total"] = total
        session["cart"]          = []
        session["state"]         = "awaiting_address"

        cart_lines = "\n".join(
            f"  {i['qty']}x {i['name']} — Rs.{float(i['price']) * i['qty']:.2f}"
            for i in session["pending_cart"]
        )
        return (
            f"🛒 Almost there! Below is the cart summary:\n"
            f"{cart_lines}\n\n"
            f"Total: Rs.{total:.2f}\n\n"
            f"📍 Please reply with your *full delivery address*, including PIN code, to proceed with payment."
        )

    # ── 5. Awaiting quantity ──────────────────────────────────────────────
    if session["state"] == "awaiting_qty":
        qty_match = re.match(r"^\d+$", text.strip())
        if qty_match:
            qty = int(text.strip())
            if qty <= 0:
                return "Please enter a quantity greater than 0."

            product_id = session["awaiting_product_id"]
            product = db.query(models.Product).filter(models.Product.id == product_id).first()
            if not product:
                session["state"] = "idle"
                session["awaiting_product_id"] = None
                return "That product is no longer available. Type *products* to see the menu."

            if product.stock < qty:
                return f"Sorry, only {product.stock} unit(s) of *{product.name}* available."

            existing = next((c for c in session["cart"] if c["product_id"] == product.id), None)
            if existing:
                existing["qty"] += qty
            else:
                session["cart"].append({
                    "product_id": product.id,
                    "name": product.name,
                    "price": float(product.price),
                    "qty": qty,
                })

            session["state"] = "idle"
            session["awaiting_product_id"] = None

            cart_total = sum(float(c["price"]) * c["qty"] for c in session["cart"])
            return (
                f"Added {qty}x *{product.name}* to cart (Rs.{float(product.price) * qty:.2f}).\n\n"
                f"Cart total: Rs.{cart_total:.2f}\n\n"
                "Type *add [product]* for more, *cart* to review, or *checkout* to pay."
            )

    # ── 6. List products ──────────────────────────────────────────────────
    if any(kw in text_lower for kw in ["products", "menu", "list", "items", "catalogue", "what do you"]):
        products = (
            db.query(models.Product)
            .filter(models.Product.merchant_id == merchant_id)
            .all()
        )
        if not products:
            return "Sorry, no products are available right now."
        lines = ["Our menu:\n"]
        for p in products:
            stock_label = f"Stock: {p.stock}" if p.stock > 0 else "❌ Out of stock"
            lines.append(f"  *{p.name}* — Rs.{float(p.price):.2f} ({stock_label})")
        lines.append("\nType *order [product]* or *order [qty] [product]* to add to cart.")
        return "\n".join(lines)

    # ── 7. Order intent ───────────────────────────────────────────────────
    qty, product_name = _parse_order_intent(text_lower)
    if product_name is not None:
        product = _find_product(product_name, merchant_id, db)
        if not product:
            return (
                f"Sorry, I couldn't find *{product_name}* in our menu.\n"
                "Type *products* to see what's available."
            )
        if product.stock <= 0:
            return f"Sorry, *{product.name}* is currently out of stock."

        if qty is not None:
            if qty <= 0:
                return "Please provide a quantity greater than 0."
            if product.stock < qty:
                return f"Sorry, only {product.stock} unit(s) of *{product.name}* available."

            existing = next((c for c in session["cart"] if c["product_id"] == product.id), None)
            if existing:
                existing["qty"] += qty
            else:
                session["cart"].append({
                    "product_id": product.id,
                    "name": product.name,
                    "price": float(product.price),
                    "qty": qty,
                })

            cart_total = sum(float(c["price"]) * c["qty"] for c in session["cart"])
            return (
                f"Added {qty}x *{product.name}* to cart (Rs.{float(product.price) * qty:.2f}).\n\n"
                f"Cart total: Rs.{cart_total:.2f}\n\n"
                "Type *add [product]* for more, *cart* to review, or *checkout* to pay."
            )
        else:
            session["state"] = "awaiting_qty"
            session["awaiting_product_id"] = product.id
            return (
                f"How many *{product.name}* would you like?\n"
                f"(Rs.{float(product.price):.2f} each · {product.stock} in stock)\n\n"
                "Reply with a number."
            )

    # ── 8. Greeting / help ────────────────────────────────────────────────
    if re.search(r'\b(hi|hello|hey|start|help|namaste)\b', text_lower):
        return (
            "👋 Welcome! I'm your WhatsApp ordering assistant.\n\n"
            "Commands:\n"
            "  *products* — see our full menu\n"
            "  *order [product]* — add an item to cart\n"
            "  *order [qty] [product]* — add with quantity\n"
            "  *cart* — view your current cart\n"
            "  *checkout* — confirm order & get payment link\n"
            "  *cancel* — clear cart and start over\n\n"
            "How can I help you today?"
        )

    return (
        "I didn't understand that. Try:\n"
        "  *products* — see our menu\n"
        "  *order [product]* — add an item\n"
        "  *cart* — view cart\n"
        "  *checkout* — pay\n"
        "  *help* — see all commands"
    )


# ---------------------------------------------------------------------------
# Webhook endpoints
# ---------------------------------------------------------------------------

@router.get("/webhook")
def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == VERIFY_TOKEN:
        return int(hub_challenge)
    return {"error": "Verification failed", "received_token": hub_verify_token}


@router.post("/webhook")
async def receive_webhook(request: Request, db: Session = Depends(get_db)):
    try:
        body = await request.json()
    except Exception:
        return {"status": "error", "detail": "Invalid JSON body"}

    try:
        # ── Dashboard test format ─────────────────────────────────────────
        if "message" in body and ("phone_number_id" in body or "merchant_id" in body):
            message_text = body["message"]
            user_phone   = body.get("from_phone", body.get("from", "919999999999"))
            merchant_id  = str(body.get("phone_number_id", body.get("merchant_id", "")))

            merchant = db.query(models.Merchant).filter(
                models.Merchant.phone_number_id == merchant_id
            ).first()
            if not merchant:
                return {
                    "status": "error",
                    "detail": f"No merchant found for phone_number_id '{merchant_id}'.",
                }

            reply = parse_and_respond(message_text, merchant_id, user_phone, db)
            return {"reply": reply, "status": "success", "merchant": merchant.business_name}

        # ── Meta WhatsApp Cloud API format ────────────────────────────────
        if body.get("object") == "whatsapp_business_account":
            for entry in body.get("entry", []):
                for change in entry.get("changes", []):
                    value    = change.get("value", {})
                    metadata = value.get("metadata", {})
                    phone_number_id = metadata.get("phone_number_id", "")

                    if not phone_number_id:
                        return {"status": "error", "detail": "Missing phone_number_id in webhook metadata."}

                    merchant = db.query(models.Merchant).filter(
                        models.Merchant.phone_number_id == phone_number_id
                    ).first()
                    if not merchant:
                        return {
                            "status": "error",
                            "detail": (
                                f"No merchant for phone_number_id '{phone_number_id}'. "
                                "Add this ID to the merchant profile in the dashboard."
                            ),
                        }

                    for msg in value.get("messages", []):
                        if msg.get("type") == "text":
                            reply = parse_and_respond(
                                msg["text"]["body"], phone_number_id, msg["from"], db
                            )
                            return {
                                "reply": reply,
                                "status": "success",
                                "merchant": merchant.business_name,
                            }

            return {"status": "ignored", "detail": "No text messages found"}

        return {"status": "ignored", "detail": "Unrecognised payload format"}

    except Exception as e:
        return {"status": "error", "detail": str(e)}
