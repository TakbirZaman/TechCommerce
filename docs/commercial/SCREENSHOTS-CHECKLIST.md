# Screenshots Checklist — TechCommerce v1.0.0

Screenshots are the single biggest conversion factor on a marketplace listing,
and the easiest thing to get wrong (empty dashboards, fake data that does not
match claims). This checklist is a shot list with the exact state each shot
needs.

**Status: none captured yet.** They require a running stack and your approval of
the final images.

---

## 1. Preparation (do once)

```bash
# clean, seeded, realistic state
rm -f techcommerce.db
python -m scripts.seed
python -m uvicorn main:app --port 8000

# second terminal
cd frontend && npm run dev
```

- Browser: Chrome or Edge, **1440×900** viewport (captures nicely at 1280×720
  after scaling)
- Zoom: 100 %
- Use a **clean profile** — no extensions, no bookmarks bar
- Seed the sourced catalog (python -m scripts.seed) before shooting product pages
- Sign in as admin for admin shots, and use a separate window for storefront shots
- Hide personal data: no real email addresses in the customer list, no real
  order names. The seeded demo data is already synthetic — keep it that way.

---

## 2. Required shots (7 storefront + 6 admin = 13)

### Storefront

| # | Shot | URL | State to set up | What the image must prove |
|---|---|---|---|---|
| 1 | **Home / hero** | `/` | Default load, scroll to top | Product cards render with images, prices in ৳, navigation intact |
| 2 | **Product listing + filters** | `/products` | Pick a populated category (e.g. Laptops); apply one filter | Filters visible, grid populated, pagination control present |
| 3 | **AI search** | `/search` | Query: `gaming laptop under 100000 for university` | Interpretation chips + several results — this is the headline feature |
| 4 | **Product detail** | `/products/<a real slug>` | A product with specs and reviews | Spec table, price, stock badge, reviews, add-to-cart |
| 5 | **PC Builder** | `/pc-builder` | Select CPU + motherboard + RAM + GPU | Compatibility/power panel with a real verdict |
| 6 | **Comparison** | `/compare` | Add 3 comparable products | Side-by-side table with the winner highlighted |
| 7 | **Cart / checkout with coupon** | `/checkout` | Add an item, enter `TECH10` | Discount line applied, total correct — proves the coupon fix |

### Admin

| # | Shot | URL | State to set up | What the image must prove |
|---|---|---|---|---|
| 8 | **Dashboard** | `/admin` | Signed in as admin, seeded orders | Revenue chart, orders-by-status, top products, low-stock |
| 9 | **Product management** | `/admin/products` | List view, one row highlighted | CRUD controls, search, stock values |
| 10 | **Order detail** | `/admin/orders` → open an order | An order with items | Line items, totals, payment status, status control |
| 11 | **Coupons** | `/admin/coupons` | Coupon list with `TECH10` visible | Constraints visible (min order, usage limit, expiry) |
| 12 | **Delivery zones** | `/admin/delivery` | Zone list | City/area, charge, estimated days |
| 13 | **Invoice PDF** | `/api/v1/invoices/<order>/generate` then download | A real generated invoice | A genuine, rendered PDF page — not a placeholder |

**Optional extras (add if they look good):**
- Mobile viewport of the product page (proves responsive design)
- `/api/v1/.../docs` Swagger page (proves 100+ endpoints)
- Terminal showing `229 passed` and `ruff check .` → clean (proves quality claims)

---

## 3. Capture rules

- **Never** show a placeholder, lorem ipsum, or an empty chart. If a screen is
  empty, seed more data before shooting.
- **Never** fabricate a screenshot with mockups or design tools. Marketplace
  reviewers compare screenshots to the actual install; mismatches get items
  rejected and refunded.
- **Never** show real customer data. Use the bundled sourced catalog only.
- **Do** show prices, stock counts and order numbers — real-looking detail sells.
- **Do** keep the same theme/zoom across all shots so the set looks like one
  product.
- Annotate 2–3 images with a short callout (e.g. "AI parses natural language →
  structured filters"). Keep annotations to one line; do not obscure the UI.

---

## 4. Technical specs per platform

| Platform | Minimum | Recommended | Notes |
|---|---|---|---|
| Gumroad | 1280×720 | 1600×900 | first image = cover, shows in cards |
| Codester | 590×300 thumb | 1280×720 | needs a cover image per item |
| Fiverr | 1280×769 | 1280×769 | gig gallery images, max 3 videos |
| Upwork | 1000×750 | 1280×720 | portfolio entries |

Safe formula: capture at 1440×900, export at **1600×900** (16:9), PNG, under
2 MB each.

---

## 5. Editing checklist

- [ ] Crop browser chrome consistently (either all with chrome or all without)
- [ ] Remove personal tabs/bookmarks
- [ ] Check no real email addresses or names are visible
- [ ] Contrast check: text legible at thumbnail size
- [ ] File names ordered: `01-home.png` … `13-invoice.png`
- [ ] Cover image: title + one-line value prop, no clutter
- [ ] No claim on an image that the feature list does not support

---

## 6. Where each shot gets used

| Shot | Gumroad | Codester | Fiverr | Upwork | Docs |
|---|---|---|---|---|---|
| 1 Home | cover | cover | gallery 1 | portfolio | README |
| 3 AI search | ✔ | ✔ | gallery 2 | ✔ | search docs |
| 5 PC Builder | ✔ | ✔ | gallery 3 | ✔ | builder docs |
| 7 Coupon checkout | ✔ | ✔ | ✔ | ✔ | commerce docs |
| 8 Dashboard | ✔ | ✔ | ✔ | ✔ | admin docs |
| 13 Invoice | ✔ | ✔ | — | ✔ | invoice docs |

---

## 7. What I need from you to proceed

1. **Approval to run the stack locally** (I can start the API and frontend, seed
   the demo catalog, and capture the images with a headless browser).
2. **Confirmation of the demo store name** shown in the header, if the default
   is not what you want listed.
3. **Approval of the final image set** before it goes anywhere public.

Until then, the shot list above is ready to execute — no guesswork left.