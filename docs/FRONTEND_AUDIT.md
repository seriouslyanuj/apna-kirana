# Apna Kirana frontend audit

**12 December 2026 · Working tree on `dev` · Base commit `4eccfe1`**

The account details issue is fixed. A customer can browse, keep a guest cart, sign in, submit an order and see pending payment when products and serviceability are configured. The greatest remaining gaps are owner catalogue and stock management, checkout review and rural address entry, and the owner’s delivery and reconciliation workflow.

## Verification

- Opened the real local storefront at `http://localhost:5173/` in Chrome and in the VS Code integrated browser. The live MySQL-backed API returned 22 categories and zero products. The user confirmed real Google sign-in locally.
- Ran the customer and owner UI in an isolated Chrome session with a temporary, migrated SQLite database, three demo products, configured serviceability, and synthetic accounts. Verified category discovery and search, product details, guest cart, quantity adjustment, development sign-in and cart transfer, checkout, an order in history with payment pending, and logout. Verified desktop hover, keyboard activation and Escape, tap on a 320 px touch viewport, Hindi account labels, profile reload and customer denial of the owner route.
- Checked storefront overflow at 320, 360, 390, 430, 600, 768, 1024, 1280, 1440 and 1920 CSS px in Chrome. Used a synthetic owner session at a 430 px viewport to inspect the Dashboard, Products, Orders, Inventory and Delivery tabs. Chrome viewport checks do not establish physical Android, zoom, screen-reader or slow-network behavior.
- All 30 backend tests passed on disposable SQLite. TypeScript and frontend build passed. Lint reported five existing warnings and no errors. No test orders, accounts, receipts or inventory changes were written to the live MySQL database.

## Findings and coverage

The criteria below come from the [original handoff](chat-handoff/docs/PRD.md), [business rules](chat-handoff/docs/BUSINESS_RULES.md) and [audit checklist](chat-handoff/docs/AUDIT_CHECKLIST.md). Each finding has a severity and a concrete release check. Evidence marked as source review still needs a live scenario with the relevant environment.

| ID | Severity | Coverage | Finding and release check |
|---|---|---|---|
| FE-01 | P2 · Fixed | A01, A03, A04 | The account icon was a link and the profile was fetched only inside a protected route. The [account menu](../frontend/src/App.tsx#L212) now shows the signed-in name, email and phone when set, plus profile, orders or owner links and sign-out. [Shared session handling](../frontend/src/App.tsx#L159) keeps the account available across the storefront. Verified hover, focus movement from trigger to first link, Escape, touch, reload, guest login link and session revocation. |
| FE-02 | P1 · Open | A05–A08 | The live shop has no products, and the [owner portal](../frontend/src/App.tsx#L632) offers no working form to add a product, take or upload its photo, restock or record a physical sale. Browser verified that Products, Orders and Inventory change the heading while rendering delivery controls. Some [catalogue and stock APIs](../backend/app/main.py#L463) exist. Build owner CRUD, image validation, SKU/variant, receiving, lot/expiry and stock movement flows. Release check uses one photographed variant with 20 units, restocks it and records a physical sale while online stock remains reserved correctly. |
| FE-03 | P1 · Open | A09–A11 | The synthetic browser flow successfully placed an order with server pricing. In [checkout](../frontend/src/App.tsx#L534), the same submit action validates and places the order, so the fee, total and promised date/window are unavailable for review before committing. Checkout accepts name, phone and village with saved-address selection, while landmark, PIN, GPS and map-pin editing are missing from the form. Implement a separate review step with the saved promise, richer rural inputs and manual fallback. Verify stale quote, changed stock, exact cutoff/capacity, GPS denial and retry after an uncertain response. |
| FE-04 | P1 · Open | A12–A14 | [Order history](../frontend/src/App.tsx#L618) shows stored status, totals and payment state but has no detail/receipt page, eligible cancellation or reorder. Owner delivery shows a call link and disabled completion. The [batch API](../backend/app/main.py#L937) admits confirmed/packing orders and does not filter by promised date. Implement date-aware packed-only batching, picking lists, manual dispatch and sequencing, map navigation, failed-stop handling and close-out. Verify persisted order changes and prevent duplicate stops and stock settlement. |
| FE-05 | P1 · Open | A15–A16 | The [manual receipt API](../backend/app/main.py#L908) supports partial collections and protects the balance in backend tests. The owner UI has no receipt/refund or reconciliation flows and dashboard totals are placeholders. Implement owner cash and UPI, editing policies, refunds, reporting and settings. Verify delivered-unpaid, duplicate receipt, refund limits, outstanding balance and end-of-day reconciliation. |
| FE-06 | P1 · Open | A02, A17, A18 | Google sign-in is working locally. [Login](../frontend/src/App.tsx#L466) exposes Google and local development providers. The email verification route renders the same page and has no email challenge or SMTP flow. Customer and owner notifications are absent. Implement passwordless email with expiry, rate limits and verified linking, then a durable localized outbox. Verify staging cookies, identity boundaries and notification failures without payment or order rollback. |
| FE-07 | P2 · Open | A03–A05 | Category directory, category/product pages, and account/checkout labels work in the tested locales. [Home](../frontend/src/App.tsx#L311) lacks live service-area, contact, store hours, cutoff and estimate. Category artwork uses fallback emoji when no image URL exists. Owner labels mix Hindi and English. Apply the [Figma handoff](chat-handoff/docs/FIGMA_HANDOFF.md), use the original illustrations, and test responsive and localized labels and errors through a complete customer/owner journey. |
| FE-08 | P2 · Open | A04, A09, A19 | [Bottom navigation](../frontend/src/App.tsx#L306) provides mobile Cart access, while at desktop widths the header has no Cart route or count. During the browser audit the desktop cart was opened by URL. Product search is debounced against Hindi/English name search but lacks Roman Hindi, brand/alias support and pagination. Add a desktop cart entry, richer search, explicit pending/empty/retry states, and verify force-refresh after add, keyboard navigation and slow-network interaction. |
| FE-09 | P2 · Open | A18–A20 | The production frontend build works. No reusable browser suite is checked into `e2e/`. Photo access, broader accessibility, an OCI staging build with real provider settings and a restore-on-staging rehearsal remain open. Add the browser journey to CI and verify release artifacts, HTTPS, staging OAuth and mail, backup and restore. Optional PWA work can follow the core launch checks. |
| FE-10 | P3 · Open | A04, A20 | The browser title is still `frontend`. Update localized page metadata and clean up the five existing React effect lint warnings while adding the regression suite. |

## Non-functional browser checks

On 12 December, Playwright drove local Chrome at 1440 × 900 desktop, 320 × 640 and 390 × 844 touch portrait, and 640 × 320 touch landscape. The guest check used the running Vite/MySQL stack. The signed-in and broken-image checks intercepted browser responses with synthetic data. The live catalogue and real Google account were untouched.

| Area | Verified behavior |
|---|---|
| Icons and accessible names | Header Account and language icons, the Search icon, and all five mobile navigation icons rendered. The Account and language buttons and the five navigation links had accessible names. At 320 px, Account measured 45 × 44 CSS px, bottom links 64 × 69, and account menu actions 254 × 44. The language button missed the [44 px project target](chat-handoff/docs/PRD.md) for height. |
| Account details | Desktop hover showed the name, email, phone and unverified-phone label. Pointer exit closed the panel. Enter opened it, Tab reached the first link, and Escape closed it and returned focus. On a 320 px touch viewport, the long Hindi name and email fit inside the panel without horizontal overflow. The dedicated profile worked after reload. The phone status translated into Hindi. |
| Roles and error handling | Customer and owner menus displayed their respective links. An owner fixture with no phone displayed no phone or placeholder. A simulated session API 503 showed a retry action that recovered when the server response returned to normal. |
| Account visibility | Live guests saw only Login in the account panel. After simulated sign-out, the synthetic name, email and phone cleared. Back navigation after signing out of the profile did not redisplay account details. No uncaught JavaScript errors were observed in the main run. |

| ID | Severity | Confirmed issue and release check |
|---|---|---|
| NF-01 | P2 · Open | At 640 × 320, the bottom navigation intercepted Sign out with a short profile. With a long wrapped profile, the button was below the viewport. Scrolling the page left the sticky [account panel](../frontend/src/App.css#L11) in the same position. Constrain the panel to the available height and make its contents scrollable above the bottom navigation. Verify all actions can be tapped with both profile lengths. |
| NF-02 | P2 · Open | The keyboard reached product and category search, but both had a zero-width outline and unchanged surrounding styling. The [account button](../frontend/src/App.css#L19) had a visible 2 px outline. Add a focus treatment to both [search fields](../frontend/src/App.css#L22) and verify it with Tab and Shift+Tab. |
| NF-03 | P2 · Open | Switching to Hindi translated the account menu and mobile nav links, while [the document](../frontend/index.html#L2) still declared `en` and [the mobile navigation landmark](../frontend/src/App.tsx#L308) was still named `Main navigation`. Synchronize the language attribute and translate the landmark. Verify the Hindi default, toggling, reload and pronunciation with a screen reader. |
| NF-04 | P2 · Open | A simulated image 404 triggered an illustrated category fallback. The same failing URL left a broken image with alt text on both the [home product card](../frontend/src/App.tsx#L351) and the [product details page](../frontend/src/App.tsx#L434). Reuse a stable product placeholder across all product surfaces and verify both missing URLs and failed loads. |
| NF-05 | P3 · Open | The [language button](../frontend/src/App.css#L7) measured 77 × 42 CSS px at 320 px. Increase it to at least 44 px tall and verify the header still fits in both languages at 320 px. |
| NF-06 | P3 · Open | The [browser tab](../frontend/index.html#L5) still used the `frontend` title and the starter favicon. Apply the Apna Kirana title and favicon and verify both languages and deep links. This extends FE-10. |
| NF-07 | P3 · Open | Simulated sign-out from the storefront stayed on Home. Signing out from Account redirected to Login, although the [sign-out handler](../frontend/src/App.tsx#L252) specifies Home. Make the destination consistent on public and protected routes. Keep the guest menu clear of profile data on Back and reload. |

Screen-reader announcement and pronunciation, physical Android touch and display behavior, browser zoom, contrast across the UI, and performance on a throttled connection remain to be verified.

## Implementation follow-up

The working tree now contains fixes for NF-01 through NF-07, the desktop Cart route and count, and the original category illustration sheet from Figma. The browser suite exercises the seven UI regressions and the owner-to-customer journey with a disposable database. Historical findings above record the conditions before the fixes.

The first owner workflow covers category and product editing, photo upload, SKU-level stock changes, order packing, date-filtered delivery batches, manual stop sequencing, collection/refund recording, and daily cash and UPI totals. Checkout has an explicit quote with persisted delivery window, saved addresses, GPS and an optional map, receipts and recovery of an interrupted placement. Customers can cancel an unpaid order awaiting confirmation and reorder eligible items. The implementation adds SMTP-backed email sign-in and durable notification dispatch, verified with a simulated mail service.

Remaining release work includes lot and expiry tracking, reassignment of failed stops to a later batch, and rollout checks with a physical Android device, TalkBack, a configured map tile provider, real SMTP and OCI preproduction. See [development progress](PROGRESS.md) for executed tests.

## Recommended fix order

1. Deliver a working owner product and stock workflow so the shop can populate the real catalogue.
2. Add pre-order quote review, landmark and GPS fallback, and desktop cart navigation.
3. Complete order packing and delivery, manual collection/refunds, and reconciliation.
4. Finish email OTP/notifications, localization/accessibility, and repeatable staging verification before release.
