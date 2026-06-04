# WhatsApp Ordering Agent

A multi-tenant backend for an automated WhatsApp End-to-End Ordering Agent for small Indian businesses, with a mock testing dashboard.

## Run & Operate

- `pnpm --filter @workspace/dashboard run dev` — run the testing dashboard (preview at `/`)
- API server runs Python FastAPI via uvicorn at port 8080 (preview at `/api`)
- `pnpm run typecheck` — full typecheck across all packages
- Required env: `DATABASE_URL` — Postgres connection string (auto-set by Replit DB)

## Stack

- pnpm workspaces, Node.js 24, TypeScript 5.9
- **Backend**: Python 3 + FastAPI + SQLAlchemy (ORM) + psycopg2
- **Frontend**: React + Vite + Tailwind CSS
- DB: PostgreSQL (Replit managed)
- Build: esbuild (CJS bundle for Node packages)

## Where things live

- `artifacts/api-server/main.py` — FastAPI app entry point
- `artifacts/api-server/models.py` — SQLAlchemy ORM models (Merchant, Product, Order)
- `artifacts/api-server/routes/webhook.py` — WhatsApp message parser + UPI link generator
- `artifacts/api-server/routes/merchants.py` — Merchant CRUD endpoints
- `artifacts/api-server/routes/products.py` — Product CRUD endpoints
- `artifacts/api-server/routes/orders.py` — Order listing + status update
- `artifacts/dashboard/src/pages/Dashboard.tsx` — Testing dashboard UI
- `lib/db/src/schema/` — Drizzle schema (Node.js packages only)

## Architecture decisions

- Python FastAPI replaces the default Node.js api-server because the user explicitly requested it; the artifact.toml dev command runs uvicorn directly.
- All FastAPI routes are prefixed with `/api` because the reverse proxy does NOT strip the path prefix.
- The webhook accepts two formats: (1) simplified test format `{message, from_phone, merchant_id}` for the dashboard, and (2) the full Meta WhatsApp Cloud API format.
- UPI links follow the standard schema: `upi://pay?pa={upi_id}&pn={merchant_name}&am={amount}&tn={order_id}&cu=INR`
- Webhook verify token is `whatsapp_agent_token` — set this in the Meta WhatsApp Business dashboard.

## Product

- **Setup tab**: Add merchants (business name, UPI ID, phone) and their products (name, price, stock).
- **Test Agent tab**: Simulate incoming WhatsApp messages in a WhatsApp-style chat UI. Select a merchant, type a message, get the agent's reply including a clickable UPI payment link.
- **Orders tab**: View all placed orders with their payment status; mark orders as paid.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/healthz` | Health check |
| GET/POST | `/api/webhook` | WhatsApp webhook (GET=verify, POST=receive) |
| GET/POST | `/api/merchants/` | List / create merchants |
| DELETE | `/api/merchants/{id}` | Delete merchant |
| GET/POST | `/api/products/` | List / create products |
| DELETE | `/api/products/{id}` | Delete product |
| GET | `/api/orders/` | List orders |
| PATCH | `/api/orders/{order_id}/status` | Update payment status |

## Gotchas

- FastAPI auto-documents at `/api/docs` (Swagger UI) — useful for direct API testing.
- The webhook verify token is `whatsapp_agent_token` — hardcoded for now.
- Python packages are installed via `pip install -r requirements.txt` on each server start (quiet mode, fast after first run).
- DB tables are created by SQLAlchemy `Base.metadata.create_all()` on startup (idempotent).

## User preferences

- Backend must be Python + FastAPI (not Node.js/Express).
- PostgreSQL database for persistence.
- UPI link format: `upi://pay?pa={upi_id}&pn={name}&am={amount}&tn={order_id}&cu=INR`

## Pointers

- See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details
