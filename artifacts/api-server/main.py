import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import Base, engine
from routes import webhook, merchants, products, orders, admin

app = FastAPI(
    title="WhatsApp Ordering Agent API",
    description="Multi-tenant backend for automated WhatsApp ordering for small Indian businesses",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure tables exist (idempotent — does nothing if already created)
Base.metadata.create_all(bind=engine)

# All routes served under /api since the proxy does NOT strip the prefix
app.include_router(webhook.router, prefix="/api", tags=["webhook"])
app.include_router(merchants.router, prefix="/api/merchants", tags=["merchants"])
app.include_router(products.router, prefix="/api/products", tags=["products"])
app.include_router(orders.router, prefix="/api/orders", tags=["orders"])
app.include_router(admin.router, prefix="/api", tags=["admin"])


@app.get("/api/healthz", tags=["health"])
def health():
    return {"status": "ok"}
