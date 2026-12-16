# Analytics event contract

Production browser events are stored in the PostgreSQL `events` table through `POST /api/events`. This is server-side event counting, not unique visitor analytics.

## Recorded events

| Event | Meaning | Does not prove |
|---|---|---|
| `page_view` | Customer portal page loaded | Unique person or verified QR scan |
| `rating_selected` | Customer selected 1–5 stars | Submitted complaint or public review |
| `google_review_click` | Google review destination opened/clicked | Review published |
| `whatsapp_support_click` | WhatsApp support link clicked | Message sent or complaint submitted |
| `feedback_submitted` | Feedback form submitted and stored | Case resolved |

Feedback submission also creates a corresponding record in the PostgreSQL `feedback` table with a reference number. The admin dashboard reports stored cases separately from outbound link clicks.

## Attribution

Capture `showroom`, `source`, `campaign`, and `qr` from URL parameters. Use a distinct QR token per showroom/location/campaign. Do not label every visit as a QR scan.

## Dashboard reporting

The admin dashboard supports reporting periods and a showroom filter. The current dashboard defaults to Today; the API summary accepts `days=0` for the current day and positive day ranges up to 365.

- Portal visits: count of `page_view` events; not unique visitors.
- Ratings selected: count of `rating_selected` events.
- Average selected rating: average rating value on rating-selection events.
- Google review clicks: outbound clicks only, not completed/published reviews.
- WhatsApp support clicks: outbound clicks only, not messages received.
- Feedback cases: records in the `feedback` table.
- Average first response: mean minutes from case creation to `first_response_at`, for cases created in the selected period with a response timestamp.
- Average resolution: mean minutes from case creation to `resolved_at`, for cases created in the selected period with a resolution timestamp.
- Daily activity: daily event counts for visits, ratings and feedback submissions.
- Showroom performance: per-showroom event and feedback counts for the selected period.
- Action required and case ageing: current unresolved cases, independent of reporting-period selection; a showroom filter still applies.

## Operational case states

Feedback cases use `pending`, `assigned`, `in_progress` and `resolved`. The dashboard surfaces unassigned open cases, low-rated open cases, cases waiting more than 24 hours, and open-case ageing bands (under 24 hours, 24–48 hours, over 48 hours).

## Data interpretation safeguards

- Event totals are interactions, not deduplicated people or visits.
- A rating selection is not necessarily a feedback submission.
- A Google review click is not evidence of a published review.
- A WhatsApp click is not evidence that a message was sent or received.
- Case ageing is based on case creation time and excludes resolved cases.
- SLA averages are based only on cases with the corresponding timestamp; missing timestamps are not treated as zero.
- Event and feedback data contain customer/business information; do not use production records in test environments.
