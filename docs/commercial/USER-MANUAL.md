# User Manual — TechCommerce

**Version 1.0.0**

Two audiences are covered: **store customers** (shoppers) and **store staff**
(the admin panel). Screens are named by their URL so you can find them quickly.

---

## Part 1 — For shoppers

### 1. Finding products

| Where | What it does |
|---|---|
| `/` | Home page: featured categories, popular products, search bar |
| `/products` | Full catalog with category/brand filters, price range, sorting, pagination |
| `/search` | AI search — type naturally, e.g. *"gaming laptop under 100000 for university"* |
| `/products/[slug]` | Product detail: specs table, images, reviews, stock, add to cart |

**Tips**
- Search understands **BDT budgets** (`under 100k`, `৳50,000`), use cases
  (`gaming`, `video editing`, `programming`), brands (`asus`, `samsung`) and
  specs (`rtx 4070`, `16gb ram`, `1tb ssd`).
- If nothing matches, the search silently falls back to normal keyword search —
  you never get an empty dead end.
- The product card shows **In Stock** / **Out of Stock**; the add-to-cart button
  is disabled for out-of-stock items.

### 2. Smart tools

**AI Advisor — `/advisor`**
Describe what you need in plain words. The advisor returns real catalog
products with reasons, never invented items.

**Compare — `/compare`**
Add 2–4 products; you get a side-by-side spec table, price row and a winner
recommendation.

**PC Builder — `/pc-builder`**
Pick a processor, motherboard, RAM, GPU, storage, PSU and case. The builder
checks compatibility (socket, form factor, power headroom), estimates wattage
and warns about bottlenecks.

### 3. Cart and checkout

1. **Cart** (`/cart`) — change quantity or remove items. Your cart is tied to a
   session cookie, so it survives a page reload. Browsers that block cookies:
   the API also accepts an `X-Session-ID` header.
2. **Checkout** (`/checkout`) — two choices:
   - **Guest checkout**: name, email, phone, address, city, area. No account
     needed.
   - **Account checkout**: log in first and the details prefill.
3. **Coupon** — enter a code in the discount field. Seeded demo codes:

   | Code | Effect | Condition |
   |---|---|---|
   | `TECH10` | 10% off | — |
   | `WELCOME500` | ৳500 off | order ≥ ৳5,000 |
   | `GAMING15` | 15% off | order ≥ ৳2,000, max ৳3,000 |
   | `FREESHIP` | ৳120 off | order ≥ ৳1,500 |
   | `FESTIVE20` | 20% off | order ≥ ৳10,000, max ৳5,000 |

   A bad or expired code returns a clear error and **does not** break checkout.
4. **Payment** — cash on delivery, or bKash / Nagad / SSLCommerz when the store
   owner has configured gateway credentials. If they are not configured you get
   a message saying so, before any order is charged.
5. **Confirmation** — you receive an order number like `TC2026000049`.

### 4. After ordering

- **Track order** (`/track-order`) — enter the order number **and** the email
  used at checkout.
- **Invoice** — a PDF invoice is generated per order and downloadable from the
  order page.
- **Account** (`/account`) — orders and profile for logged-in customers.

---

## Part 2 — For store staff (admin panel)

Sign in at **`/admin/login`**. Every admin action is written to an audit log.

### 1. Dashboard — `/admin`

- Revenue chart (last 30 days, zero-filled so gaps are visible)
- Orders by status (pending / processing / shipped / delivered / cancelled)
- Top products, low-stock alerts, recent orders

### 2. Products — `/admin/products`

- Create / edit / delete products
- Fields: name, slug, SKU, brand, category, price, compare-at price, stock,
  description, specs, active/featured flags
- **Images**: upload is limited to 5 MB and validated by both MIME type and
  file signature — a renamed `.exe` or a `.jpg` containing HTML is rejected.
- Search inside the product list; results paginate.

### 3. Orders — `/admin/orders`

- Filter by status, search by order number or customer
- Open an order to see line items, totals, payment status and address
- Update status; only legal transitions are accepted (an order cannot jump from
  *pending* to *delivered*)

### 4. Coupons — `/admin/coupons`

Create percentage or flat-amount codes with minimum order, maximum discount
cap, usage limit, start date and expiry. Expired or exhausted codes stop
working automatically.

### 5. Delivery zones — `/admin/delivery`

City + area with a charge and an estimated delivery time. Checkout uses the
matching zone; unmatched areas fall back to the default charge.

### 6. Customers — `/admin/customers`

List accounts, activate/deactivate, and reset a password. Passwords are bcrypt
hashed and never returned by the API.

### 7. Roles and staff (RBAC) — `/admin`

Assign roles (`admin`, `employee`, …) and permissions. Employees see the
`/api/v1/employee/*` endpoints (order queue, stock restock requests) rather than
full admin rights. Requests created by staff are reviewed by an admin at
`/admin` → operational requests.

### 8. Invoices and notifications

- Invoices: `POST /api/v1/invoices/{order_number}/generate` produces a PDF;
  `GET /api/v1/invoices/{order_number}` downloads it.
- Notifications: order events create rows visible to staff and customers.

---

## Part 3 — Common tasks

| I want to… | Do this |
|---|---|
| Add a new brand | `/admin` → Brands → Create, then set it on products |
| Add a category | `/admin` → Categories → Create (slug is used in URLs) |
| Bulk import products | `python scripts/import_products.py` or `scripts/scrape_bd.py` (needs `requirements-optional.txt`) |
| Change my admin password | `/admin/customers` → your account → reset password |
| See why a request failed | server log (tracebacks stay server-side, not in the browser) |
| Reset the catalog | `python -m scripts.seed` after deleting `techcommerce.db` |

---

## Part 4 — Roles and permissions summary

| Capability | Customer | Employee | Admin |
|---|---|---|---|
| Browse / search / buy | ✔ | ✔ | ✔ |
| Track own order | ✔ | ✔ | ✔ |
| View order queue | — | ✔ | ✔ |
| Update order status | — | ✔ (assigned queue) | ✔ (all) |
| Restock requests | — | ✔ (create) | ✔ (approve) |
| Products / brands / coupons | — | — | ✔ |
| Analytics / customers / RBAC | — | — | ✔ |

---

## Part 5 — Error messages you may see

| Message | Meaning | What to do |
|---|---|---|
| `Internal server error` | server-side failure | retry; if persistent, check server logs (details are logged there) |
| `Invalid coupon code` | code typo or inactive | check spelling and the coupon's active window |
| `Minimum order amount is X` | coupon threshold | add items or use another code |
| `Coupon has expired` | past `expires_at` | use a current code |
| `Coupon usage limit reached` | code exhausted | issue a new code in the admin panel |
| `Insufficient stock` | quantity above available stock | reduce quantity |
| `Product not found` | item was deactivated or deleted | browse the catalog again |
| `SSLCommerz is not configured` | no gateway credentials | pay by cash on delivery, or ask the owner to configure the gateway |
| 401 / 403 in the admin panel | not signed in / not an admin | sign in at `/admin/login` with an admin account |

---

## Part 6 — Support and limits of this version

This product ships as a **single-tenant storefront platform**. Known limits you
should expect:

- Password-reset emails are not delivered out of the box — the reset token is
  generated but you must connect an SMTP/transactional-email provider.
- Rate limiting is per process, so it is effective on a single API instance.
- The bundled catalog is sourced (90 real listings with verified photos) with zero stock; set real inventory before selling.
- Payment gateways need your own merchant credentials and a sandbox test before
  going live.