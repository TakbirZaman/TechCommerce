# Pricing Recommendation — TechCommerce v1.0.0

A recommendation with reasoning, not a decision. Final pricing is yours; this
file exists so the numbers are defensible rather than guessed.

---

## 1. What sets the price

| Factor | This product | Effect on price |
|---|---|---|
| Working scope | Full storefront + admin + payments + invoices + smart tools + RBAC | **+** |
| Backend depth | 100+ documented endpoints, spec engine, audit logging, migrations | **+** |
| Smart features | AI search, advisor, PC builder, comparison — all real code, no API keys | **+** |
| Quality evidence | 229 tests, clean lint, clean-install verification, no leaked internals | **+** |
| Documentation | Install, deploy, user manual, FAQ, changelog, API docs | **+** |
| Stack popularity | FastAPI + Next.js is a mainstream, hireable stack | **+** |
| Licence | MIT — broad commercial rights | **+** |
| Market saturation | Envato/CodeCanyon has many generic e-commerce scripts | **−** |
| No brand | New seller, no reviews/history | **−** |
| Demo data is synthetic | Buyers must supply their own catalog | **−** |
| Missing email/SMTP | One documented gap | **−** |
| Single-tenant | Not a SaaS | **−** |

**Positioning:** a *specialised tech-retail* platform, not a general store script.
The PC builder, spec engine and comparison engine are the differentiators; price
on those, not on "another shop template."

---

## 2. Recommended list prices

| Channel | Recommended | Rationale |
|---|---|---|
| **Gumroad — standard licence** | **$79** | Impulse-friendly for a solo dev/agency buyer; high enough to signal real work |
| **Gumroad — extended/client licence** | **$149** | Covers agency client work; the higher tier is where agencies actually buy |
| **Codester — regular** | **$69** | Codester buyers expect a slightly lower entry price than Gumroad |
| **Codester — extended** | **$139** | Matches their tiering convention |
| **AppSumo (if accepted)** | **$59 lifetime**, capped | AppSumo requires a lifetime-deal model and heavy discounting; only worth it for volume |
| **Fiverr / Upwork** | **$250–$600 per install** | Service pricing, not product pricing — installation + configuration + branding |
| **Direct / your own site** | **$99** | Highest margin, no platform fee, use as the anchor price |

### Launch ladder (recommended)

| Window | Price | Purpose |
|---|---|---|
| Week 1–2 | $59 | First 10 sales → reviews and social proof |
| Week 3–8 | $79 | Standard price |
| Ongoing | $79 standard / $149 extended | Anchor |
| Promotions | $49 on 24-hour flash sales | Never leave it discounted permanently |

Rationale for starting at $59: with zero reviews, conversion on a $79 script is
noticeably lower than on $59. The first ten genuine reviews are worth more than
the $200 you would lose on the discount.

---

## 3. Revenue expectations (planning numbers, not promises)

Assume realistic marketplace traffic for a new seller without an audience.

| Scenario | Units/month | Price | Gross | After fees (~15–30%) |
|---|---|---|---|---|
| Lean | 2 | $79 | $158 | ~$115 |
| Base | 6 | $79 | $474 | ~$350 |
| Good | 15 | $79 | $1,185 | ~$880 |
| Base + 1 install job | 6 + 1 | $79 + $350 | $824 | ~$650 |

Platform fee assumptions: Gumroad ≈ 10% + processing; Codester ≈ 30% author
share; Fiverr/Upwork ≈ 20% / 10%. AppSumo takes a large revenue share — treat it
as a volume play only.

**Break-even:** the work already exists, so any sale is margin. The real cost is
maintenance and support time; budget 1–2 hours per sale in the first month, then
declining.

---

## 4. What to charge extra for

| Add-on | Price | Effort |
|---|---|---|
| Installation + configuration on buyer's server | $150 | 1–2 h |
| Custom branding (logo, colours, copy) | $100 | 1–2 h |
| Catalog import (up to 500 products) | $200 | 2–4 h |
| Payment gateway go-live assistance (one gateway) | $250 | 2–4 h |
| SMTP/email integration | $150 | 1–2 h |
| Deployment to a specific host (Render/VPS) | $200 | 1–2 h |
| 30-day support retainer | $99/mo | ongoing |

Do **not** bundle installation into the base price — it destroys the margin that
funds support.

---

## 5. Discount rules

- Never discount below **$49**; below that the product reads as low quality.
- Never run a permanent discount — it trains buyers to wait.
- Bundle discount with your other products: 2 for 25% off.
- Give a free licence to 2–3 developers in exchange for a genuine, public review
  (disclose it as such).

---

## 6. Before you set the price — required confirmations

1. **Screenshots exist.** A listing without screenshots converts at a fraction
   of one with them (`SCREENSHOTS-CHECKLIST.md`).
2. **Demo honesty.** The listing must state that the catalog data is synthetic.
   Overclaiming real customers/orders is both a refund magnet and a legal risk.
3. **Support policy.** Decide your response window (e.g. "within 3 business
   days") and put it on the listing.
4. **Refund policy.** Follow the chosen marketplace's policy; do not invent a
   stricter one.

---

## 7. Price summary card (copy into the listing)

| Tier | Price | Includes |
|---|---|---|
| Standard | **$79** | Full source, docs, MIT licence, one production deployment |
| Extended | **$149** | Standard + use in unlimited client projects |
| Installation service | **$150** | We deploy and configure it on your server |

**Launch offer:** $59 for the first 10 buyers.

> These numbers are recommendations. Confirm or override them before publishing
> — pricing is a business decision, and I have not published anything.