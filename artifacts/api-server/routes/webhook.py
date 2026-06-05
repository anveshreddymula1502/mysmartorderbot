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
# In-memory session store (per user + merchant)
# Each session:  {state, awaiting_product_id, awaiting_product_name,
#                awaiting_product_price, cart}
# cart item:     {product_id, name, price, qty}
# ---------------------------------------------------------------------------
_sessions: dict = {}


def _session_key(user_phone: str, merchant_id: int) -> tuple:
    return (user_phone, merchant_id)


def _get_session(user_phone: str, merchant_id: int) -> dict:
    key = _session_key(user_phone, merchant_id)
    if key not in _sessions:
        _sessions[key] = {
            "state": "idle",
            "awaiting_product_id": None,
            "awaiting_product_name": None,
            "awaiting_product_price": None,
            "cart": [],
        }
    return _sessions[key]


def _clear_session(user_phone: str, merchant_id: int):
    _sessions.pop(_session_key(user_phone, merchant_id), None)


def _cart_summary(cart: list) -> str:
    if not cart:
        return "Your cart is empty."
    lines = ["Your cart:\n"]
    total = 0.0
    for item in cart:
        subtotal = item["price"] * item["qty"]
        total += subtotal
        lines.append(f"  {item['qty']}x {item['name']} — Rs.{subtotal:.2f}")
    lines.append(f"\nTotal: Rs.{total:.2f}")
    lines.append("\nType *checkout* to pay, *add [product]* to add more, or *clear cart* to start over.")
    return "\n".join(lines)


def generate_upi_link(upi_id: str, merchant_name: str, amount: float, order_id: str) -> str:
    encoded_name = quote(merchant_name)
    return f"upi://pay?pa={upi_id}&pn={encoded_name}&am={amount:.2f}&tn={order_id}&cu=INR"


def _find_product(query: str, merchant_id: int, db: Session) -> "models.Product | None":
    """Fuzzy match a product by name (in-stock products only)."""
    products = (
        db.query(models.Product)
        .filter(models.Product.merchant_id == merchant_id)
        .all()
    )
    query = query.lower().strip()
    # exact substring match first
    for p in products:
        if query in p.name.lower() or p.name.lower() in query:
            return p
    # token overlap
    query_tokens = set(query.split())
    for p in products:
        name_tokens = set(p.name.lower().split())
        if query_tokens & name_tokens:
            return p
    return None


def _parse_order_intent(text: str):
    """
    Try to extract (qty, product_name) from a text like:
      'order 2 rice', 'buy rice 3', 'order rice', 'add 1 dal'
    Returns (qty_or_None, product_name_or_None)
    """
    ORDER_KW = r"(?:order|buy|add|i want|get me|give me|purchase|want)"
    # 'order 2 rice'
    m = re.match(rf"^{ORDER_KW}\s+(\d+)\s+(.+)", text, re.I)
    if m:
        return int(m.group(1)), m.group(2).strip()
    # 'order rice 2'
    m = re.match(rf"^{ORDER_KW}\s+(.+?)\s+x?(\d+)$", text, re.I)
    if m:
        return int(m.group(2)), m.group(1).strip()
    # 'order rice'
    m = re.match(rf"^{ORDER_KW}\s+(.+)", text, re.I)
    if m:
        return None, m.group(1).strip()
    return None, None


def parse_and_respond(body: str, merchant_id: int, user_phone: str, db: Session) -> str:
    text = body.strip()
    text_lower = text.lower()
    session = _get_session(user_phone, merchant_id)

    # ── Clear / cancel ────────────────────────────────────────────────────
    if any(kw in text_lower for kw in ["clear cart", "cancel", "start over", "reset"]):
        _clear_session(user_phone, merchant_id)
        return "Cart cleared. Type *products* to see our menu."

    # ── Show cart ─────────────────────────────────────────────────────────
    if any(kw in text_lower for kw in ["cart", "my order", "what i ordered"]):
        return _cart_summary(session["cart"])

    # ── Checkout / pay ────────────────────────────────────────────────────
    if any(kw in text_lower for kw in ["checkout", "pay", "confirm order", "place order", "done"]):
        if not session["cart"]:
            return "Your cart is empty. Type *products* to see our menu."

        merchant = db.query(models.Merchant).filter(models.Merchant.id == merchant_id).first()
        if not merchant:
            return "Something went wrong. Please try again."

        # Validate stock (but don't deduct — stock is deducted only on payment)
        for item in session["cart"]:
            product = db.query(models.Product).filter(models.Product.id == item["product_id"]).first()
            if not product:
                return f"Product '{item['name']}' is no longer available. Type *clear cart* and try again."
            if product.stock < item["qty"]:
                return (
                    f"Sorry, we only have {product.stock} unit(s) of {product.name} in stock.\n"
                    "Type *cart* to review, or *clear cart* to start over."
                )

        total = sum(i["price"] * i["qty"] for i in session["cart"])
        order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        items_snapshot = [
            {"product_id": i["product_id"], "name": i["name"], "price": i["price"], "qty": i["qty"]}
            for i in session["cart"]
        ]

        order = models.Order(
            order_id=order_id,
            user_phone=user_phone,
            items=items_snapshot,
            total_amount=total,
            payment_status="pending",
            merchant_id=merchant_id,
        )
        db.add(order)
        db.commit()

        upi_link = generate_upi_link(merchant.upi_id, merchant.merchant_name, total, order_id)
        _clear_session(user_phone, merchant_id)

        cart_lines = "\n".join(
            f"  {i['qty']}x {i['name']} — Rs.{i['price'] * i['qty']:.2f}"
            for i in items_snapshot
        )
        return (
            f"Order confirmed!\n\n"
            f"{cart_lines}\n\n"
            f"Total: Rs.{total:.2f}\n"
            f"Order ID: {order_id}\n\n"
            f"Pay now using UPI:\n"
            f"{upi_link}\n\n"
            f"(Tap the link to open your UPI app. Stock will be reserved once payment is confirmed.)"
        )

    # ── Awaiting quantity response ─────────────────────────────────────────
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
                return (
                    f"Sorry, only {product.stock} unit(s) of {product.name} available.\n"
                    "Please enter a smaller quantity."
                )

            # Add to cart (merge if already present)
            existing = next((c for c in session["cart"] if c["product_id"] == product.id), None)
            if existing:
                existing["qty"] += qty
            else:
                session["cart"].append({
                    "product_id": product.id,
                    "name": product.name,
                    "price": product.price,
                    "qty": qty,
                })

            session["state"] = "idle"
            session["awaiting_product_id"] = None

            cart_total = sum(c["price"] * c["qty"] for c in session["cart"])
            return (
                f"Added {qty}x {product.name} to your cart (Rs.{product.price * qty:.2f}).\n\n"
                f"Cart total: Rs.{cart_total:.2f}\n\n"
                "Type *add [product]* to add more items, *cart* to review, or *checkout* to pay."
            )

    # ── List products ─────────────────────────────────────────────────────
    if any(kw in text_lower for kw in ["products", "menu", "list", "items", "what do you have", "catalogue"]):
        products = (
            db.query(models.Product)
            .filter(models.Product.merchant_id == merchant_id)
            .all()
        )
        if not products:
            return "Sorry, no products are available right now."
        lines = ["Available products:\n"]
        for p in products:
            stock_label = f"Stock: {p.stock}" if p.stock > 0 else "Out of stock"
            lines.append(f"  {p.name} — Rs.{p.price:.2f} ({stock_label})")
        lines.append("\nType *order [product name]* or *order [qty] [product]* to add to cart.")
        return "\n".join(lines)

    # ── Order intent ──────────────────────────────────────────────────────
    qty, product_name = _parse_order_intent(text_lower)
    if product_name is not None:
        product = _find_product(product_name, merchant_id, db)
        if not product:
            return (
                f"Sorry, I couldn't find '{product_name}' in our menu.\n"
                "Type *products* to see what's available."
            )
        if product.stock <= 0:
            return f"Sorry, {product.name} is currently out of stock."

        if qty is not None:
            # Qty provided inline — add to cart directly
            if qty <= 0:
                return "Please provide a quantity greater than 0."
            if product.stock < qty:
                return f"Sorry, only {product.stock} unit(s) of {product.name} available."

            existing = next((c for c in session["cart"] if c["product_id"] == product.id), None)
            if existing:
                existing["qty"] += qty
            else:
                session["cart"].append({
                    "product_id": product.id,
                    "name": product.name,
                    "price": product.price,
                    "qty": qty,
                })

            cart_total = sum(c["price"] * c["qty"] for c in session["cart"])
            return (
                f"Added {qty}x {product.name} to your cart (Rs.{product.price * qty:.2f}).\n\n"
                f"Cart total: Rs.{cart_total:.2f}\n\n"
                "Type *add [product]* to add more items, *cart* to review, or *checkout* to pay."
            )
        else:
            # Ask for quantity
            session["state"] = "awaiting_qty"
            session["awaiting_product_id"] = product.id
            return (
                f"How many *{product.name}* would you like?\n"
                f"(Rs.{product.price:.2f} each · {product.stock} in stock)\n\n"
                "Reply with a number."
            )

    # ── Greeting / help ───────────────────────────────────────────────────
    if any(kw in text_lower for kw in ["hi", "hello", "hey", "start", "help", "namaste"]):
        return (
            "Welcome! I'm your WhatsApp ordering assistant.\n\n"
            "Commands:\n"
            "  *products* — see our full menu\n"
            "  *order [product]* — add an item to cart\n"
            "  *order [qty] [product]* — add with quantity (e.g. order 2 rice)\n"
            "  *cart* — view your current cart\n"
            "  *checkout* — place order and get UPI payment link\n"
            "  *clear cart* — start over\n\n"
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
        # Simple test format: {"message": "...", "from_phone": "...", "merchant_id": 1}
        if "message" in body and "merchant_id" in body:
            message_text = body["message"]
            user_phone = body.get("from_phone", body.get("from", "919999999999"))
            merchant_id = int(body["merchant_id"])
            reply = parse_and_respond(message_text, merchant_id, user_phone, db)
            return {"reply": reply, "status": "success"}

        # Meta WhatsApp Cloud API format
        if body.get("object") == "whatsapp_business_account":
            for entry in body.get("entry", []):
                for change in entry.get("changes", []):
                    value = change.get("value", {})
                    metadata = value.get("metadata", {})
                    phone_number_id = metadata.get("phone_number_id", "")

                    if not phone_number_id:
                        return {
                            "status": "error",
                            "detail": "Missing phone_number_id in webhook metadata. Cannot identify merchant.",
                        }

                    merchant = (
                        db.query(models.Merchant)
                        .filter(models.Merchant.phone_number_id == phone_number_id)
                        .first()
                    )
                    if not merchant:
                        return {
                            "status": "error",
                            "detail": (
                                f"No merchant registered for phone_number_id '{phone_number_id}'. "
                                "Add this ID to the merchant's profile in the dashboard."
                            ),
                        }

                    for msg in value.get("messages", []):
                        if msg.get("type") == "text":
                            message_text = msg["text"]["body"]
                            user_phone = msg["from"]
                            reply = parse_and_respond(message_text, merchant.id, user_phone, db)
                            return {
                                "reply": reply,
                                "status": "success",
                                "merchant": merchant.merchant_name,
                            }

            return {"status": "ignored", "detail": "No text messages found"}

        return {"status": "ignored", "detail": "Unrecognised payload format"}

    except Exception as e:
        return {"status": "error", "detail": str(e)}
