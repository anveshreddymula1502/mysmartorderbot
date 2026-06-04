import uuid
import re
from urllib.parse import quote
from fastapi import APIRouter, Depends, Request, Query
from sqlalchemy.orm import Session
from database import get_db
import models

router = APIRouter()

VERIFY_TOKEN = "whatsapp_agent_token"


def generate_upi_link(upi_id: str, merchant_name: str, amount: float, order_id: str) -> str:
    encoded_name = quote(merchant_name)
    return f"upi://pay?pa={upi_id}&pn={encoded_name}&am={amount:.2f}&tn={order_id}&cu=INR"


def parse_and_respond(body: str, merchant_id: int, user_phone: str, db: Session) -> str:
    body_lower = body.lower().strip()

    # --- List products ---
    if any(kw in body_lower for kw in ["products", "menu", "list", "items", "what do you have", "catalogue"]):
        products = (
            db.query(models.Product)
            .filter(models.Product.merchant_id == merchant_id, models.Product.stock > 0)
            .all()
        )
        if not products:
            return "Sorry, no products are available right now."
        lines = ["Here are the available products:\n"]
        for p in products:
            lines.append(f"• {p.name} — Rs.{p.price:.2f} (Stock: {p.stock})")
        lines.append("\nTo order, type: *order [product name]*")
        return "\n".join(lines)

    # --- Place an order ---
    order_match = re.search(
        r"(?:order|buy|i want|get me|give me|purchase)\s+(.+)", body_lower
    )
    if order_match:
        product_query = order_match.group(1).strip()
        products = (
            db.query(models.Product)
            .filter(models.Product.merchant_id == merchant_id, models.Product.stock > 0)
            .all()
        )

        matched = None
        for p in products:
            if product_query in p.name.lower() or p.name.lower() in product_query:
                matched = p
                break

        if not matched:
            return (
                f"Sorry, I couldn't find '{product_query}' in our menu.\n"
                "Type *products* to see what's available."
            )

        merchant = db.query(models.Merchant).filter(models.Merchant.id == merchant_id).first()
        if not merchant:
            return "Something went wrong. Please try again."

        order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        items = [{"name": matched.name, "price": matched.price, "qty": 1}]

        order = models.Order(
            order_id=order_id,
            user_phone=user_phone,
            items=items,
            total_amount=matched.price,
            payment_status="pending",
            merchant_id=merchant_id,
        )
        db.add(order)
        matched.stock -= 1
        db.commit()

        upi_link = generate_upi_link(
            merchant.upi_id, merchant.merchant_name, matched.price, order_id
        )

        return (
            f"Order confirmed!\n\n"
            f"{matched.name} x 1\n"
            f"Total: Rs.{matched.price:.2f}\n"
            f"Order ID: {order_id}\n\n"
            f"Pay now using UPI:\n"
            f"{upi_link}\n\n"
            f"(Tap the link to open your UPI app)"
        )

    # --- Greeting / help ---
    if any(kw in body_lower for kw in ["hi", "hello", "hey", "start", "help", "namaste"]):
        return (
            "Welcome! I'm your WhatsApp ordering assistant.\n\n"
            "You can:\n"
            "Type *products* to see our menu\n"
            "Type *order [product name]* to place an order\n\n"
            "How can I help you today?"
        )

    return (
        "I didn't understand that. Try:\n"
        "*products* — to see our menu\n"
        "*order [product name]* — to place an order\n"
        "*help* — for assistance"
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
        # --- Simple test format: {"message": "...", "from_phone": "...", "merchant_id": 1} ---
        if "message" in body and "merchant_id" in body:
            message_text = body["message"]
            user_phone = body.get("from_phone", body.get("from", "919999999999"))
            merchant_id = int(body["merchant_id"])
            reply = parse_and_respond(message_text, merchant_id, user_phone, db)
            return {"reply": reply, "status": "success"}

        # --- Meta WhatsApp Cloud API format ---
        if body.get("object") == "whatsapp_business_account":
            for entry in body.get("entry", []):
                for change in entry.get("changes", []):
                    value = change.get("value", {})
                    for msg in value.get("messages", []):
                        if msg.get("type") == "text":
                            message_text = msg["text"]["body"]
                            user_phone = msg["from"]
                            merchant = db.query(models.Merchant).first()
                            if not merchant:
                                return {"status": "error", "detail": "No merchants configured"}
                            reply = parse_and_respond(message_text, merchant.id, user_phone, db)
                            return {"reply": reply, "status": "success"}
            return {"status": "ignored", "detail": "No text messages found"}

        return {"status": "ignored", "detail": "Unrecognised payload format"}

    except Exception as e:
        return {"status": "error", "detail": str(e)}
