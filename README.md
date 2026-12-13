# Jayalakshmi Silks — Customer Experience Portal

A multi-showroom customer feedback and service-recovery portal.

## First release
- Customer feedback landing page for Palarivattom.
- 1–5 star experience rating capture (analytics event only).
- Google review link available to every customer, independent of rating.
- WhatsApp customer-care link available to every customer.
- Showroom-specific URLs and campaign/QR attribution.
- Clear distinction between link clicks and confirmed complaint submissions.
- Future dashboard for visits, ratings, review clicks, support clicks and resolution SLAs.

## Customer-facing route
- Palarivattom: `/palarivattom`
- Portal base: `/`

## Local preview
Open `frontend/index.html` in a browser. The first version is a static frontend prototype; analytics persistence and dashboard APIs are not yet connected.

## Configuration
Edit `frontend/config.js` to set the verified Google review URL, showroom details and WhatsApp number.

## Important measurement rules
- A page visit is not automatically a QR scan.
- A WhatsApp click is not a complaint submission.
- A Google review-link click is not proof that a review was published.
- A rating selection is feedback data, not a public-review filter.
- Do not route customers to different public-review destinations based on their rating.

## Planned architecture
1. Customer frontend: responsive static web app.
2. API: event collection and feedback/complaint records.
3. Database: showroom, campaign, event, feedback and case records.
4. Admin dashboard: filters, status workflow, SLA reporting and exports.
5. Deployment: Docker Compose behind the existing reverse proxy.

## Initial showroom
| Slug | Showroom |
|---|---|
| `palarivattom` | Jayalakshmi Silks Palarivattom |

## Customer care
WhatsApp: `+91 97450 64646`

The 24-hour response promise should be published only while the customer-care team can consistently meet it.
