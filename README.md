# HMart — Electronics Retail Management System

A modern, split-screen electronics retail app built with **Python + NiceGUI**.
Left side: customer storefront. Right side: admin dashboard. Both scroll
independently, and admin edits (price/stock/discount) push to the customer
view automatically.

---

## 1. Requirements

- Python **3.10+**
- pip

## 2. Setup (VS Code / any terminal)

```bash
# 1. unzip the project, then cd into it
cd hmart

# 2. (recommended) create a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. install dependencies
pip install -r requirements.txt

# 4. run the app
python app.py
```

Then open **http://localhost:8080** in your browser.

The SQLite database (`hmart.db`) and the demo catalogue (15 categories,
~40 products, 250 demo customers) are created automatically on first run.
Delete `hmart.db` any time to reset the demo data.

## 3. Project structure

```
hmart/
├── app.py         # entry point: layout, independent-scroll panes, ui.run()
├── database.py    # SQLAlchemy engine/session config
├── models.py      # ORM models: Category, Product, Customer, Order, OrderItem
├── services.py    # business logic: pricing/discount engine, CRUD, analytics
├── customer.py    # customer storefront UI (left pane)
├── admin.py       # admin dashboard UI (right pane)
├── requirements.txt
└── README.md
```

Each file has one job, so extending the system later (e.g. adding a
`payments.py` or splitting `admin.py` into `admin_products.py` /
`admin_analytics.py`) is a matter of adding new modules rather than editing
existing ones.

## 4. Feature summary

**Customer store (left)**
- Search bar (name/brand)
- Category filter chips (15 categories: Laptops, Keyboards, Mouse, CPUs,
  Monitors, Pendrives, SSDs, Speakers, Headphones, Smartwatches, Software
  Licenses, Accessories, Graphics Cards, RAM, Webcams)
- Product cards: image (icon), name, brand, price, original price, discount
  badge, stock status, quantity selector, Add to Cart
- Flash Sale / Trending badges
- Live cart with per-item and grand-total price breakdown: original price,
  discount, final price, savings
- Dynamic **bulk discount engine**: 10+ units → 5% off, 20+ units → 10% off
  (see `services.BULK_DISCOUNT_TIERS` — easy to extend with more tiers)

**Admin dashboard (right)**
- KPI cards: Total Revenue, Total Orders, Inventory Value, Products, Customers
- Revenue line chart (last 14 days, Plotly)
- Sales-by-category bar chart (Plotly)
- Product management table with an **Edit** dialog: update price, MRP,
  stock, Flash Sale / Trending flags → Save
- Saved changes are pushed to every connected customer view within ~2
  seconds via a lightweight polling signal (`GLOBAL_REFRESH_SIGNAL`)

**Independent scrolling**: the two panes are plain `ui.column` elements
each set to `height:100vh; overflow-y:auto`, inside a non-scrolling parent
row — scrolling one never affects the other.

## 5. How "real-time" updates work

NiceGUI's UI runs per-connection Python closures, so there's no shared
front-end state by default. This project uses a tiny in-memory
`{"tick": int}` dictionary (`GLOBAL_REFRESH_SIGNAL` in `app.py`) that:

1. The admin dashboard increments every time a product is saved.
2. Every customer browser polls (`ui.timer`) every 2 seconds and re-renders
   its product grid/cart if the tick has changed.

This is intentionally simple for a single-process demo. For production,
replace the polling with a proper pub/sub layer (see Scaling section).

## 6. Scaling notes (₹20L budget, ~1,00,000 customers/day)

The code is modular specifically so these upgrades are additive, not
rewrites:

| Concern | Dev setup (this repo) | Production upgrade path |
|---|---|---|
| Database | SQLite (`database.py`) | Swap `DATABASE_URL` to managed PostgreSQL (e.g. AWS RDS / Azure Database), add connection pooling (`pool_size`, `max_overflow`) |
| App server | NiceGUI's built-in Uvicorn (`ui.run`) | Run behind Gunicorn + multiple Uvicorn workers, behind Nginx/HAProxy for load balancing across 2–4 small VMs |
| Real-time sync | In-memory tick + polling | Redis pub/sub or a message queue (Redis Streams/RabbitMQ) so all workers see updates instantly, not just one process |
| Caching | None | Redis cache for the product catalogue (read-heavy, changes only on admin edits) to cut DB load dramatically |
| Static assets | Emoji "images" (zero network cost, keeps the page light) | Move to a CDN (CloudFront/Cloudflare) once real product photos are added |
| Sessions/cart | In-memory per browser tab | Move cart state to Redis keyed by session ID so carts survive server restarts/scale-out |
| Observability | — | Add structured logging + a dashboard (Grafana/Prometheus) for request latency, DB query time, error rates |
| Cost control | — | With ~1L users/day and a ₹20L budget, 2–3 small cloud VMs (₹15–25k/month) + managed Postgres (₹10–20k/month) + CDN (pay-as-you-go) comfortably fits within the budget for the first 6–12 months; re-evaluate as traffic grows |

Because all data access goes through `services.py` (never directly through
NiceGUI callbacks), none of the above changes require touching
`customer.py` or `admin.py`.

## 7. Extending the discount engine

`services.BULK_DISCOUNT_TIERS` is a simple list of `(quantity_threshold,
discount_fraction)` tuples, evaluated highest-first:

```python
BULK_DISCOUNT_TIERS = [
    (20, 0.10),  # 20+ units -> 10% off
    (10, 0.05),  # 10+ units -> 5% off
]
```

Add more tiers (e.g. `(50, 0.15)`) and the storefront + cart automatically
pick them up — no UI changes needed.
