# pey · model B evaluation (multi-business platform)

Status: **research draft, revised 2026-12-14 (APY-127)**. Nothing here was checked against a live pey account. The pey API Terms (https://pey.mx/legal/terminos-api, "last updated 13 de octubre de 2026") and the transaction object page (https://docs.pey.mx/docs/types/transaction-object/) were read on 2026-12-14; the Terms fetch was truncated before the annexes, which were **not** read. Other pey statements are cited from `docs/spikes/pey-codi.md` or marked **unverified**. No facts are invented.

## 0. What pey's API Terms say (read 2026-12-14)

- **§3.3 (destination accounts):** using the API to create collection messages in favor of third-party accounts is prohibited, except with prior written authorization from pey's operator under the model of §5.4. Choosing the destination account is solely the integrator's job.
- **§5.2(d):** the integrator may not act as intermediary, aggregator, disperser or payment processor for other businesses, except with authorization under §5.4.
- **§5.4 (platforms and enabled merchants):** a platform integrator may register and enable the API for its own merchant clients, provided each merchant receives payments exclusively in destination accounts it owns. Using a **pooled (concentrator) account to distribute funds** is expressly prohibited.
- **§2.3/§2.4:** pey states it does not receive, hold, transmit, settle, disperse or manage funds.

Consequence: the "platform collects, then disperses to each business" variant of model B is prohibited by the Terms. The permitted path is **direct-to-merchant**: each validated business receives in its own account. Whether API mechanics (per-merchant keys, `bankAccountId`, onboarding) support it, and whether any exception is negotiable, stays **unverified** and needs pey's written answer.

## 1. What each model means (IDEA.md §9.4)

- **Model A (current, in scope):** one business, one pey account and API key; the money lands in that business's own CLABE. The integrator never holds funds.
- **Model B (this doc, out of scope for v1):** the product is a platform with many businesses. Variant B1: customers pay through the platform's pey account and the platform disperses funds to each business's CLABE (**prohibited by Terms §5.4, see §0**). Variant B2: each business connects its own pey account and receives directly (the path §5.4 describes).

`IDEA.md` (Out of scope) keeps model B out unless P0/P1 are done.

## 2. What model B needs

| Need | Why | State |
|---|---|---|
| Per-business destination (CLABE) | Funds must reach each business | Unverified whether pey accepts a destination per charge. The OpenAPI read in `pey-codi.md` shows `bankAccountId` (a ULID of a pey bank account with `codiStatus: ACTIVE`) on push/QR creation, and the default is the account tied to the API key. Whether `bankAccountId` can point to another business's account is unverified. |
| Fund dispersal (platform → business) | If the platform account collects, it must pay out | Unverified. `pey-codi.md` found no payout/transfer route in the public OpenAPI; and per Terms §5.2(d)/§5.4 a pooled dispersal flow is prohibited anyway. `applicationFee` is "la comisión de aplicación retenida por pey" (transaction object page): a fee kept by pey, not a merchant split. |
| KYC / KYB of each business | Onboarding legal entities (RFC, acta, representative) | Unverified for pey. `docs/pey-onboarding.md` shows pey validates the integrator before production, so some KYC exists at least for the integrator. |
| Per-business API key and webhook | Isolation, key rotation, 24 h compromise report (rules §8.6/§9.4) | Model A's route `/webhooks/pey/{negocio_id}` already assumes this shape; unverified whether pey supports one key per sub-business under one integrator. |
| Reconciliation per business | Ledger, refunds, tax reports per business | Our ledger is already per business; cross-business pooling would add a settlement ledger (new work). |
| Refunds | Model B platforms usually own refund liability | `pey-codi.md`: no cancel/refund route in the public OpenAPI; refunds go through the bank (Terms API §2.7). |

## 3. Regulatory duties (IDEA.md §18): unverified, needs counsel

These are risks to ask about, not conclusions:

- Holding or dispersing third-party funds can make the platform a regulated money-transmission or payment-fund-custody activity in Mexico (fintech law, CNBV/Banxico). Whether pey carries that regulatory role for the platform (so the platform never holds funds) is **unverified**.
- Tax: when the platform collects, it may be the issuer of the receipt or a retention agent for platform income. **Unverified**; ask an accountant.
- Data: pey's Terms API §5.5 (cited in `pey-codi.md`) bars persisting fields its docs mark non-storable; with several businesses, our audit and redaction rules apply per business.
- Hackathon rules: the integrator must be a legal person or an individual with business activity with own CLABE (`docs/pey-onboarding.md`). Whether those rules allow dispersing to third parties is **unverified**.

## 4. Questions for pey

1. Can one integrator account own several businesses, each with its own CLABE, API key and webhook endpoint? Or is it one account per business?
2. Can a charge name a destination account (`bankAccountId`) belonging to another business? Which account types are valid?
3. Terms §3.3/§5.4 allow third-party destination accounts only with prior written authorization: what is the process and criteria to be authorized as a platform (B2, each merchant in its own account)? Is any exception to the no-pooled-account rule ever granted, or is it absolute?
4. What KYC/KYB does pey require per business and who performs it?
5. Who is liable for refunds, chargebacks and disputes on CoDi and card in a platform setup?
6. Is there a sandbox for multi-business flows (the guide announces a test environment as upcoming, per `pey-codi.md`)?
7. Does the event's production-validation process cover model B, or only a single business?

## 5. Impact on this codebase if B were adopted (estimate, unverified effort)

Mostly already per business: `negocio_id` in the webhook route, per-business ledger, per-business key storage. New: onboarding/KYC flow, a settlement or payout ledger, fee model, per-business pey account linking, and the refund/dispute path. Not in v1.

## 6. Decision for Dylan

**Recommendation: keep model A for the hackathon** (single business, own pey account, no custody). Reasons: it matches the validation path in `docs/pey-onboarding.md`, and the Terms prohibit B1 (pooled account / dispersal, §5.2(d), §5.4) while B2 needs prior written authorization from pey. Regulatory exposure is not zero: it is unverified for any variant and needs counsel (§3). Revisit model B only as B2, after pey answers questions 1–4 above. Dylan decides; record it with `uak decision` (class: product).
