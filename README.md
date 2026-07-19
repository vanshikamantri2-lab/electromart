# ElectroMart — Electronics Retail Management System

A single-screen retail app built with **Python + NiceGUI**: a customer
storefront on the left, a live admin dashboard on the right, in a
black-and-white premium theme. Both panels scroll independently, and
changes on one side (a checkout, a price/stock edit) instantly refresh
the other — no page reload.

**Stack:** NiceGUI (FastAPI + Uvicorn under the hood) · SQLAlchemy · SQLite ·
Plotly

---

## Project structure

```
electromart_nicegui/
├── app.py          # entry point — black/white split-screen layout, wiring
├── customer.py     # customer storefront UI (search, filters, cart, checkout)
├── admin.py        # admin dashboard UI (KPIs, charts, inventory table)
├── database.py     # SQLAlchemy engine/session + demo data seeding
├── models.py       # SQLAlchemy models: Product, Customer, Order, OrderItem
├── services.py     # business logic: pricing/discounts, CRUD, dashboard stats
└── requirements.txt
```

Nothing in `customer.py` or `admin.py` talks to the database directly —
they only call functions in `services.py`. That keeps the UI layer thin
and the business logic (and its discount rules) independently testable.

---

## How to run it in VS Code

**1. Unzip and open the folder**
Extract `electromart_nicegui.zip`, then in VS Code:
`File → Open Folder…` → select the `electromart_nicegui` folder (the one
with `app.py` in it).

**2. Open a terminal**
`` Ctrl + ` `` or `Terminal → New Terminal`.

**3. Create a virtual environment** *(recommended)*
```powershell
python -m venv venv
venv\Scripts\activate
```
On macOS/Linux: `source venv/bin/activate`

**4. Install dependencies**
```powershell
pip install -r requirements.txt
```

**5. Run the app**
```powershell
python app.py
```
NiceGUI will start a local server and open your browser automatically at:
`http://127.0.0.1:8080`

On first run, `database.py` creates `electromart.db` (SQLite) and seeds it
with ~120 products across 15 categories, 40 demo customers, and 30 days of
order history — so the dashboard has data immediately.

To stop the server: click the terminal and press `Ctrl + C`.

---

## Using the app

**Left — Customer Store**
- Search bar + category dropdown filter the product grid live.
- Every product card shows image, name, brand, price, MRP (struck through),
  discount badge, stock, rating, Flash Sale / Trending badges.
- The `−` / `+` stepper sets quantity; the line below the price updates
  instantly to show the quantity discount, final price, and savings.
- **Add to Cart** adds the line to a running cart summary at the top.
  **Checkout** places the order(s), decrements stock, and refreshes the
  admin dashboard automatically.

**Right — Admin Dashboard**
- KPI cards: total revenue, total orders, inventory value, product count,
  customer count, low-stock count.
- Revenue (30-day) line chart and Sales-by-category bar chart, both Plotly,
  styled for the dark theme.
- Inventory table: edit **Price** and **Stock** inline, then hit **Save**.
  Saving pushes the change straight to the customer storefront (badges,
  stock counts, and prices update without a refresh).

### Discount logic (in `services.py`)
```
Buy 1 or more units of a product  → 5% off
Buy 2 or more units of a product  → 10% off
```
This lives entirely in `services.discount_for_quantity()` — change the
`DISCOUNT_TIERS` list there to adjust thresholds/percentages; both the
storefront preview and the checkout total read from the same function, so
there's no risk of them disagreeing.

---

## Scaling notes

- **Swap the database**: set the `ELECTROMART_DB_URL` environment variable
  (e.g. `postgresql://user:pass@host/db`) before running — `database.py`
  picks it up automatically; no other file changes.
- **Reseed demo data**: delete `electromart.db`, or run
  `python -c "from database import init_db; init_db(reseed=True)"`.
- **Deploy**: NiceGUI runs on Uvicorn/FastAPI, so it deploys like any ASGI
  app (Gunicorn + Uvicorn workers behind Nginx, or a container). For the
  ~1-lakh-visits/day scale mentioned in the brief, move off SQLite to
  Postgres first — SQLite's single-writer model is the first bottleneck.
