# Apna Kirana — independent audit requirements baseline

This is a consolidated handoff of the agreed project requirements, not a claim about implemented code. Use alongside the original master prompt in the repository if available. Report conflicts rather than silently rewriting existing decisions.

## Business and scope
One physical Indian village grocery/general store. Guests browse, search and maintain cart; registered CUSTOMER and ADMIN (owner) are the only MVP roles. Customers authenticate at checkout with Google OAuth/OIDC or passwordless email verification. Mandatory Indian mobile number before ordering, normalized +91, explicitly unverified unless verification actually occurs. No SMS or WhatsApp integration yet. Owner operates physical shop in daytime, packs orders, then personally delivers all eligible orders in a consolidated trip after closing. No separate delivery partner application/account, live vehicle tracking, instant delivery, or multi-store onboarding. Payment is manual: customer can place order without online payment; owner contacts customer by phone and records received cash or UPI, including partial payments/refunds. Extensible provider boundaries for later SMS, gateways and additional roles/stores.

## UX and localization
Responsive browser website, Android Chrome first; no install required. Optional PWA. Support 320, 360, 390, 430, 600, 768, 1024, 1280, 1440, 1920 CSS px; portrait/landscape, browser zoom, keyboard, dynamic address bar, touch and mouse, 44px minimum touch targets, no horizontal overflow. Single-column products on very narrow screens, two on ordinary phones, adaptive grids on tablet/laptop, desktop sidebar and split checkout. Mobile bottom nav: home/categories/cart/orders/account; sticky cart; simple low-literacy UX, readable prices and fees, clear loading/empty/error states. Hindi (default proposed) and English instant switch across ALL customer and owner pages, validation, notifications, reports, delivery and payment. Persist preference locally and in profile; retain cart/form state. Inter and Noto Sans Devanagari. Search Hindi, English, Roman Hindi and brand/aliases; debounce, paginate and index. Optimize for slow networks and entry-level devices; lazy-load optimized image thumbnails, code-split, minimize JS, safe public read-only cache; no stale stock checkout or fake offline success.

## Catalogue
Eight configurable featured illustrated shortcuts on homepage, with View All Categories. Final master prompt retains 22 detailed categories, not only eight total. Hierarchy supports future grouping into eight parent departments; this grouping was recommended but not adopted as final. Category CRUD, bilingual names, slugs, sort, parent, featured, active, image; archive/reassign rather than break product links. Seed categories:
1. Grains, Flour & Pulses — अनाज, आटा और दालें
2. Oil, Ghee & Cooking Essentials — तेल, घी और रसोई का सामान
3. Spices & Masala — मसाले
4. Sugar, Salt & Jaggery — चीनी, नमक और गुड़
5. Daily Essentials — रोज़मर्रा का सामान
6. Dairy & Breakfast — दूध और नाश्ते का सामान
7. Biscuits, Snacks & Sweets — बिस्कुट, नमकीन और मिठाई
8. Tea, Coffee & Beverages — चाय, कॉफी और पेय
9. Packaged & Instant Food — पैकेट और झटपट खाना
10. Beauty & Cosmetics — सौंदर्य और श्रृंगार
11. Personal Care & Hygiene — व्यक्तिगत देखभाल और स्वच्छता
12. Hair & Skin Care — बालों और त्वचा की देखभाल
13. Home & Floor Cleaning — घर और फर्श की सफाई
14. Toilet & Bathroom Cleaning — शौचालय और बाथरूम की सफाई
15. Laundry & Fabric Care — कपड़ों की धुलाई
16. Kitchen & Dishwashing — बर्तन और रसोई की सफाई
17. Baby Care — बच्चों की देखभाल
18. Pooja Essentials — पूजा का सामान
19. Dry Fruits & Nuts — मेवे और सूखे फल
20. Fruits & Vegetables — फल और सब्जियाँ
21. Stationery & Utilities — स्टेशनरी और उपयोगी सामान
22. Other Products — अन्य सामान

Reuse AI category illustrations from Figma; no numeric icons. Same images for both languages, meaningful alt/fallback, optimizable WebP, owner-replaceable. Separate actual product photos from generic category art.

Product creation: mandatory category, product name, pack/selling unit, selling price, initial quantity, stock unit, primary photo before publication. Drafts allowed; support Hindi/English names/descriptions, brand, subcategory, SKU generation, barcode, MRP, cost, low-stock threshold, batch/expiry, search aliases, active/featured, variants. Searchable category selector from DB. Camera capture or gallery/file picker fallback, preview, replace, optional multiple photos. Validate bytes/MIME/dimensions/size server-side, remove EXIF GPS, compress and thumbnail. One catalogue record per product and separate variant per pack size; one photo represents all identical units, e.g. 20 Harpic 500 ml bottles = one variant, one photo, quantity 20. Different pack sizes have independent SKUs, prices, inventory. No duplicate listing per stock unit. Product detail, related products, genuine discounts, stock availability and quantity controls; do not expose costs/suppliers publicly.

## Customer journey
Homepage: brand, language toggle, delivery village, search, contact, hours and cutoff, actual estimated delivery, featured illustrated categories, popular/new/essential items, offers, sticky cart. Guest cart persists and merges safely after login. Product list, search and details, cart, account, saved addresses, order history, status, receipts, reorder and eligible cancellation. Server validates prices, stock, quantities, minimum order and delivery fee at checkout. Authenticate only for ordering/private account. Google state/PKCE/nonce as applicable, verified identities and safe account linking. Six-digit email OTP: secure random, keyed hash, expiry, single-use, retry cap, cooldown, rate limits and enumeration protection. Admin provisioned through protected CLI/process, never public self-registration.

Delivery address: browser GPS on explicit action over HTTPS, map pin/drag, manual fallback on denial, timeout or inaccurate location. Fields: recipient name/phone, village, mohalla/hamlet, nearby landmark, optional house/street, gram panchayat/post office/block, district/state/PIN, instructions, optional latitude/longitude/accuracy, label. No mandatory formal house/street number. Multiple saved addresses and default. Configurable map provider, attribution, usage limits, no continuous tracking, privacy-protected coordinates. Owner configures supported villages/PIN/zone/radius/fees/min order/free threshold/capacity and shop location. Validate serviceability; distinguish road vs straight-line distance. Manual village/landmark fallback.

Checkout: cart → auth → profile/mandatory phone → address/map → validate stock/price/serviceability/date → transparent total/payment notice → order with idempotency key → confirmed receipt only after backend success. Preserve immutable order item and address/price snapshots. Customer sees expected date and window, not fake live tracking.

## Owner workflows
Admin dashboard, product/category CRUD, stock receipts, inventory ledger, physical sales, suppliers, customers, orders/packing, daily delivery, payments, reports, settings. Entire UI in Hindi and English. Phone/tablet/desktop usable; quick actions. Reports: daily/weekly/monthly sales, purchases, stock, low/expired stock, product performance, collections/outstanding, delivery performance, estimated gross profit; distinguish revenue/profit/cash collection. Store settings for logo, contact, location, hours, cutoff, holidays, areas, fees, capacity, banners, featured categories, locale, manual methods, policies.

See BUSINESS_RULES.md for transaction and state invariants. Email + in-app notifications for verification and order/payment events, admin new orders/stock/expiry/packing/failed delivery/outstanding. Localized outbox retries; notification failure cannot undo committed sale.

## Acceptance
Real end-to-end: owner logs in on Chrome, switches Hindi, selects category, captures one photo, publishes quantity 20; receives 10 more without duplicate or new photo; physical sales reduce available inventory. Guest browses illustrated categories, switches language, adds cart, authenticates, enters mandatory phone and village/landmark/map, confirms transparent total and date without online pay. Order reservation is safe against concurrent offline/online sales. Owner packs daily orders, prints aggregate and per-order lists, closes shop, starts batch, calls/navigates, records actual payment, marks delivery separately, closes batch; customer observes persisted status. Real responsive tests, migrations, API docs, setup and deployment, not placeholder buttons or fake production integrations.
