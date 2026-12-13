# Analytics event contract

The browser prototype currently stores events in localStorage only. This is for UI testing, not production analytics. Replace the local sink with a server-side API before launch.

## Events
| Event | Meaning | Does not prove |
|---|---|---|
| `page_view` | Portal page loaded | QR scan unless QR attribution is present |
| `rating_selected` | Customer selected 1–5 stars | Complaint or public review |
| `google_review_click` | Google review link clicked | Review published |
| `whatsapp_support_click` | WhatsApp link clicked | Message sent or complaint submitted |

## Attribution
Capture `showroom`, `source`, `campaign`, and `qr` from URL parameters. Use a distinct QR token per showroom/location/campaign. Do not label every visit as a QR scan.

## Future server-side records
- Showroom: stable slug and display name.
- Campaign/QR: token, showroom, placement, active dates.
- Event: event name, timestamp, showroom, campaign, anonymous session identifier, consent-aware metadata.
- Feedback: rating, optional comment, submission timestamp and status.
- Case: reference number, assigned owner, status, first response timestamp, resolution timestamp.

## Service metrics
Report feedback submissions separately from outbound clicks. Track cases through pending, assigned, in progress and resolved. Calculate first-response and resolution times from case timestamps, not from WhatsApp link clicks.
