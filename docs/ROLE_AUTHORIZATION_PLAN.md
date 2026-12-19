# Apna Kirana roles and authorization plan

Implemented for local development on `dev`. The previous `admin` role combined administration with shop operations. Those responsibilities now have separate roles and server-side checks. [Backend authorization](../backend/app/main.py#L159) · [Original requirements](chat-handoff/docs/PRD.md)

## Roles and accounts

Use three registered roles with one role per account for the single-shop launch. Guest access is an unauthenticated state. Use named accounts for each staff member so changes can be traced to the person who made them. A pilot needs one Admin, one Shopkeeper, and one Customer account. Use a second Customer in automated tests to verify that orders and addresses are private. If the same person administers and operates the shop, use separate accounts for those duties. That limits the privileges of the daily session. Independent approval requires a second person. [NIST role-based access control](https://csrc.nist.gov/Projects/Role-Based-Access-Control/faqs) · [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

## Permission matrix

| Operation | Admin | Shopkeeper | Customer | Guest |
|---|---|---|---|---|
| Browse published products and store information | Yes | Yes | Yes | Yes |
| Maintain a cart | — | — | Own cart | Own guest cart |
| Save addresses, check out, view receipts, cancel eligible orders | — | — | Own records | — |
| Create and edit categories, products, prices, photos, and stock | — | Yes | — | — |
| View orders and customer contact/address details needed for fulfilment | — | Yes | Own orders | — |
| Pack, dispatch, and complete delivery | — | Yes | — | — |
| Record cash or UPI received and reconcile daily collections | Summary | Yes | Own receipts | — |
| Refunds | Review the refund history | Prepare a refund against a receipt and confirm the actual payout | See own refund status | — |
| Edit hours, delivery areas, fees, cutoff, and capacity | — | Yes | — | — |
| Grant or remove shopkeeper access, revoke affected sessions, review audit events | Yes | — | — | — |
| Manage OCI, deployment secrets, and the database | Infrastructure access outside the application | — | — | — |

The approved policy is direct Shopkeeper refunds with an audit trail and Admin review. A saved refund intent records the original receipt and survives reload. Confirm it after the payout. A credit reduces the adjusted order total, with the original collection and the refund both retained in the ledger.

## How authorization works

1. **Separate signing in from obtaining staff access.** Google or email OTP verifies identity. Public signup always creates a `customer`. Provision verified shopkeepers through an explicit Admin action. Bootstrap the first Admin through a protected maintenance command. Restrict Admin creation and protect the last active Admin from accidental demotion or removal. The development login remains customer-only.
2. **Check permissions in FastAPI on every request.** Map each role to explicit permissions such as `catalogue.write`, `delivery.dispatch`, `payments.record`, and `staff.manage`. Deny access by default. For customer requests, also check the ownership of the requested cart, address, order, or receipt. Filter staff responses to the fields required for each operation. React route guards and navigation mirror the server policy. [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
3. **Give each role its own entry point.** `/admin` contains staff management and audit views. `/shopkeeper` contains the existing owner portal for catalogue, inventory, delivery, and payments. `/account` remains the Customer area. Update Google and email sign-in redirects and all sidebar, header, and deep-link guards. Inventory existing `/api/v1/admin/*` routes and assign permissions by operation before renaming routes or removing compatibility paths.
4. **Apply role changes immediately.** Record the actor, target, old and new role, timestamp, and reason. Revoke the affected sessions when users are promoted, demoted, or deactivated. Retain the existing cookie and CSRF controls. Provision a verified Admin for the local test. Evaluate staff MFA when planning a public rollout.

## Migration and acceptance

1. Test the role change first on disposable MySQL. Cover both a fresh schema and a fixture with the current two-role schema and synthetic records. For the existing local development database, the old `admin` role meant shop operator. Map existing operators to `shopkeeper` unless explicitly designated as Admins, and bootstrap one verified local Admin. Revoke sessions on role changes. Preserve existing customer IDs, orders, stock, and payment history.
2. Apply the permission matrix to backend routes and queries. Add tests for anonymous access, all three roles, another customer’s records, disabled users, old sessions after role changes, and direct API requests that bypass navigation. Verify that a Shopkeeper cannot grant roles or approve a refund, and an Admin cannot use day-to-day shop actions without a separately authorized Shopkeeper account.
3. In the browser, invite a Shopkeeper from the Admin account. Publish one item from the Shopkeeper account. In a separate Customer session, find the item, add it to the cart, and place an order. Confirm that each account sees the appropriate dashboard and only the data it needs.

See the [local account setup](../README.md#development-login-and-owner-provisioning) and [development progress](PROGRESS.md) for implementation and verification status.
