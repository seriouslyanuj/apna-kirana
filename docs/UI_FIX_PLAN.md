# Apna Kirana UI fix plan

**12 December 2026 · Development working tree**

The app is running locally at `http://localhost:5173/` on the `apna_kirana` MySQL schema. Readiness is green and Google OAuth is configured. The live database contains 22 categories and no products. The account menu fix is already in the working tree. Desktop hover, keyboard activation and mobile tap are now regression cases.

This plan follows the [frontend audit](FRONTEND_AUDIT.md), [project requirements](chat-handoff/docs/PRD.md), [business rules](chat-handoff/docs/BUSINESS_RULES.md) and [Figma handoff](chat-handoff/docs/FIGMA_HANDOFF.md). Keep customer and owner journeys in Hindi and English. Retain manual payment, one physical shop, owner-managed delivery, and the existing session and inventory rules.

The restart smoke test used desktop Chrome at 1440 × 900 and touch emulation at 390 × 844. Home, category search, the guest account menu, empty cart, checkout redirect and the Google sign-in button passed with zero page errors. TypeScript/build passed and lint reported five warnings. These checks used the live catalogue without creating data. The earlier audit records a checkout using a seeded disposable database.

Start with the seven reproduced browser defects and desktop Cart access. These can be shipped as one UI pass against the current API. Start the owner catalogue work in parallel because the shop needs it to populate the storefront. Implement checkout, fulfilment and payment once the corresponding API operations are ready, and coordinate email OTP and notifications with SMTP setup.

The implementation and verified scope are recorded in [development progress](PROGRESS.md#frontend-and-owner-workflows--12-december-2026). The acceptance checks below also cover remaining work and preproduction verification.

## Order of work

### 1. Fix the reproduced defects and desktop navigation

First capture the failing scenarios in Playwright under `e2e/`. Use the live app for read-only guest smoke tests and synthetic responses for precise UI states such as long profiles or image failures. Use a separately seeded API and disposable database for browser journeys that sign in, mutate a cart or place an order. Wire the regression suite into CI with build and lint.

| Priority and finding | Change | Acceptance check |
|---|---|---|
| P2 · NF-01, FE-01 · Account menu | Limit the panel to the space between its trigger and the bottom navigation, accounting for the browser viewport and safe area. Scroll within the panel as needed. Keep desktop hover, Enter and Escape, tap and outside dismissal. Preserve long-name wrapping and the localized unverified-phone label. | On 640 × 320 and 320 × 640, open the menu with both a short and a long profile. Tap each role-appropriate action and exercise Sign out. On desktop, check hover, Tab into the panel, Escape and restored focus. Repeat with a missing phone and a session-load error followed by retry. |
| P2 · NF-02 · Search focus | Show a distinct focus indicator on the product and category search containers while their input has keyboard focus. | Tab and Shift+Tab through both search pages. Focus is visible throughout and typing still filters results. |
| P2 · NF-03 · Hindi accessibility | Set the document `lang` from the active i18next language on load and change. Localize the mobile navigation landmark and review accessible control names in both languages. Keep decorative icons out of accessibility announcements. | Hindi default, language switch and refresh all match the visible UI, document language and landmark name. TalkBack reads the Hindi and English labels during real-device verification. |
| P2 · NF-04 · Product images | Use a shared product image fallback on home cards, category results and product detail. Reserve the image dimensions, preserve the product's accessible name and reset the image state when its URL changes. Preserve the existing category illustration fallback. | With a valid URL, a missing URL and a simulated 404, check all three product surfaces for usable labels and stable layout. Verify a valid replacement URL appears after a failed one. |
| P2 · FE-08 · Desktop Cart | Add a labeled Cart link in the desktop header. Use one cart state refreshed from the API after load, guest merge, add, quantity change, removal and sign-out. Show the sum of quantities after a successful load. Keep the five mobile links and preserve the intended checkout destination through sign-in. | At 1024 and 1440 px, open the cart from the header and verify the count after each mutation, refresh and guest-to-customer merge. At 320 and 390 px, verify Cart remains reachable and sticky navigation clears checkout actions. |
| P3 · NF-05 · Touch targets | Increase the language control to at least 44 × 44 CSS px and keep readable labels and spacing. | Measure the Account and Language controls and mobile navigation at 320 px in both languages. Confirm there is no overflow or overlap. |
| P3 · NF-06, FE-10 · Tab branding | Replace the starter favicon, set a branded default title and set localized titles for the storefront, account, checkout and owner routes. | Open deep links directly, switch languages and navigate between pages. Confirm the title and site icon identify Apna Kirana. |
| P3 · NF-07 · Sign-out routing | Make explicit sign-out return to Home from public and protected routes. Coordinate navigation with session clearing so the route guard cannot override the explicit destination. Keep expired sessions directed to Login. Show a retryable error when sign-out fails. | Sign out from Home, Account and owner routes. Confirm Home and cleared profile details after success, then check Back and refresh. Confirm a failed response leaves a usable retry and a direct protected URL after sign-out redirects to Login. |

**Exit check** Repeat the original audit scenarios and record actual results against each finding. Verify the complete guest-to-customer cart journey with the real local API on disposable data. Keep the original audit evidence and append verification when a fix passes.

### 2. Build the owner catalogue and stock workflows

- Give Dashboard, Products, Orders, Inventory and Delivery their own routes, content and role checks. Replace placeholder counts with backend data. Complete catalogue and stock API operations where the current routes do not support the UI. Clearly show which actions are available when a store has no stock.
- Build searchable owner category and product lists, category edit/archive/reassign, draft/publish, variants/SKU, product pricing and primary photo. Support camera and gallery on mobile, file selection on desktop, preview and upload progress. Validate file bytes and size on the backend, remove location metadata, and serve optimized thumbnails.
- Build stock receipt, restock, physical sale, adjustment and history screens. Distinguish physical, reserved and available units, and show lot/expiry data where applicable. Preserve the stock transaction and ledger rules for concurrent online and offline sales.
- Complete the public catalogue with the original category illustrations, eight featured shortcuts, Hindi/English/Roman Hindi and brand/alias search, pagination, and accurate out-of-stock controls. Extend the API search and pagination together with the UI. Distinguish loading, empty, no results and retry states. Show store contact, hours and delivery availability from saved settings.

**Release check** An owner on a phone publishes one photographed SKU with 20 units, then restocks it and records a physical sale. The item is visible in both storefront languages and available quantity accounts for active reservations. **Audit coverage** FE-02, FE-07, FE-08, NF-04.

### 3. Make checkout reviewable and finish the customer account

- Use the existing checkout validation and order placement APIs in a sequence of address, server quote, final review, then distinct **Place order** confirmation. Show item prices, fee, total, delivery date/window and pay-later terms before placement. Require a fresh confirmation if the quote changes, and test booking around the delivery cutoff and capacity limit.
- Add a saved-address editor, village, landmark, PIN and instructions. Offer optional GPS and map pin selection after permission. Keep manual rural entry usable if permission is denied or the map fails.
- Handle expired sign-in, empty cart, out-of-area address, changed stock, server errors and interrupted submit. Preserve the validated request and idempotency across a safe retry. Show the receipt only after the server acknowledges placement.
- Make profile and order history distinct. Add editable profile/address settings and order detail with receipt, payment and delivery status. Add reorder and cancellation only when the backend confirms eligibility.

**Release check** A signed-in customer can review the total and delivery window before placing an order, use a landmark when GPS is denied, recover from an interrupted response without a duplicate order, and reopen the receipt on another page load. **Audit coverage** FE-03, FE-04.

### 4. Complete order fulfilment, delivery and payment screens

- Add order filters and packing actions, printable picking lists and labels, and a date-aware batch builder restricted to orders ready for the promised day. Show manual dispatch and ordering of stops.
- Make owner stops usable on a phone with call and map links, delivered/failed/rescheduled actions, and clear next steps. Keep customer order status synchronized with persisted changes.
- Add owner cash and UPI recording, partial payments and outstanding balances, refund confirmation with limits, reconciliation and end-of-day close. Keep delivery status independent of payment. Provide real owner dashboard figures and settings for service areas, fees, cutoff, holidays, capacity and language.

**Release check** An owner packs and delivers a real test batch, records one partial payment and one delivered-unpaid stop, handles a failed stop, and closes the day with matching cash and outstanding totals. **Audit coverage** FE-04, FE-05.

### 5. Finish identity, notifications and cross-device polish

- Keep Google sign-in visible when configured. Add email OTP screens after the SMTP and backend flows are ready. Handle expiration, resend, verified account linking and provider errors in both languages. Add localized order, delivery and payment notifications with a durable backend queue.
- Compare each completed screen with the Figma handoff, including the original category illustrations where available. Finish Hindi strings, currency/date formatting, route headings and accessible labels. Add a missing-page screen, replace dead controls and use optimized images and explicit offline/error states. Clear existing React effect lint warnings as the affected views are updated.
- Test narrow touch screens and wide desktop with browser automation, VS Code preview for quick visual checks, and real Android Chrome for camera, GPS, keyboard, scrolling and slow connections. Record any visual differences and product decisions in the audit.

**Release check** Both roles complete their journeys in both languages on desktop and Android. Screen readers announce validation and order states, keyboard focus remains visible, and no sensitive profile, address or order data appears after logout. **Audit coverage** FE-06, FE-07, FE-09, FE-10.

## Acceptance matrix

| Platform | Required checks |
|---|---|
| Desktop Chrome | Use the visible VS Code preview to inspect layout at 1024, 1280, 1440 and 1920 px, and run repeatable checks in Playwright. Verify mouse and keyboard use, visible Cart, hover and Escape on Account, two-column checkout and owner navigation. |
| Mobile and tablet simulation | At 320, 360, 390, 430, 600 and 768 px, verify portrait and landscape, no horizontal scrolling, touch targets, accessible form errors, safe-area spacing and reachable checkout controls. Explicitly rerun the 640 × 320 Sign out reproduction. |
| Real Android Chrome | Exercise camera and photo upload, GPS denial and manual address fallback, browser keyboard and zoom, TalkBack, Google redirect, flaky network and owner stop actions. Record the device, orientation and observed result. |
| Backend and CI | Use disposable databases and seeded test accounts. Run frontend build, lint and Playwright. Run backend tests and migration verification for API/schema changes. Verify owner/customer permissions, reserve/release, duplicate submits, stale quotes and payment reconciliation locally before promotion. |
| OCI preproduction | Use an authorized HTTPS deployment to verify the real Google and SMTP flows, session behavior and an end-to-end storefront and owner smoke test. Keep credentials and seeded test data outside the production environment. |

### Non-functional release checks

Repeat the [browser checks and open findings](FRONTEND_AUDIT.md#non-functional-browser-checks) in both languages. Verify icon rendering, accessible names, 44 px touch targets, visible keyboard focus and stable image placeholders. Exercise long and incomplete profiles, owner and customer links, session-load errors and retry, and guest visibility after sign-out, reload and Back. On Android, include TalkBack, browser zoom, landscape and a throttled connection. Record contrast and loading measurements with the tested page, device and network settings.

The catalogue, checkout review and delivery/payment flow are the main launch gates. Record passing regressions and pending environment checks in the progress and bug tracker. Use a disposable MySQL schema for workflow tests that write data.
