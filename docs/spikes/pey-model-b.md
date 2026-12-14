# pey · model B evaluation (multi-business platform)

Status: **research draft, revised 2026-12-14 (APY-127)**. Nothing here was checked against a live pey account. The pey API Terms (https://pey.mx/legal/terminos-api, "last updated 13 de octubre de 2026") and the transaction object page (https://docs.pey.mx/docs/types/transaction-object/) were read on 2026-12-14; the Terms fetch was truncated before the annexes, which were **not** read. Other pey statements are cited from `docs/spikes/pey-codi.md` or marked **unverified**. No facts are invented.

## 0. What pey's API Terms say (read 2026-12-14)

- **§3.3 (destination accounts):** using the API to create collection messages in favor of third-party accounts is prohibited, except with prior written authorization from pey's operator under the model of §5.4. Choosing the destination account is solely the integrator's job.
- **§5.2(d):** the integrator may not act as intermediary, aggregator, disperser or payment processor for other businesses, except with authorization under §5.4.
- **§5.4 (platforms and enabled merchants):** platform-led onboarding: the platform integrator may register and enable the API for its merchant clients, with the §3 registration and validation of each merchant (validation is done by Koshi, §3.2), each merchant accepting the Terms itself, and each merchant receiving payments exclusively in destination accounts it owns. Using a **pooled (concentrator) account to distribute funds** is expressly prohibited. Prior written authorization from pey (§3.3) applies specifically to charges in favor of third-party destination accounts.
- **§3.8:** a different case: the merchant registers its own account and the provider operates with the merchant's credentials. Conditions: the merchant retains sole ownership of the account, credentials and destination accounts, binds the provider to the Terms obligations, and identifies the provider to Koshi. Variant B2 below falls under §3.8, not §5.4.
- **§2.3/§2.4:** pey states it does not receive, hold, transmit, settle, disperse or manage funds (it disclaims custody and dispersal).
- **§3.2/§3.5:** merchant registration is required and Koshi performs the validation (§3.2); §3.5 already offers a sandbox to third-party providers (coverage and access not yet confirmed).

(Section mapping above follows the Codex review of PR #66; re-check against the live Terms before relying on it. Annexes still unread.)

Consequence: the "platform collects, then disperses to each business" variant of model B is prohibited by the Terms. Two direct paths exist: **§5.4 platform-led** (platform onboards validated merchants, each paid into its own account) and **§3.8 merchant-owned account** (merchant registers, provider uses its credentials). Whether API mechanics (per-merchant keys, `bankAccountId`, onboarding) support them, and whether any exception is negotiable, stays **unverified** and needs pey's written answer.

## 1. What each model means (IDEA.md §9.4)

- **Model A (current, in scope):** one business, one pey account and API key; the money lands in that business's own CLABE. The integrator never holds funds.
- **Model B (this doc, out of scope for v1):** the product is a platform with many businesses. Variant B1: customers pay through the platform's pey account and the platform disperses funds to each business's CLABE (**prohibited by Terms §5.4, see §0**). Variant B2: each business connects its own pey account and receives directly (merchant registers its own account and the provider operates with its credentials: Terms §3.8; the merchant keeps sole ownership of account, credentials and destinations, binds the provider to the obligations and identifies it to Koshi). A **B3** is the §5.4 platform-led onboarding: the platform registers merchants, Koshi validates them (§3.2) and each merchant accepts the Terms, each paid into its own destination account, with prior written pey authorization for third-party destination charges (§3.3).

`IDEA.md` (Out of scope) keeps model B out unless P0/P1 are done.

## 2. What model B needs

| Need | Why | State |
|---|---|---|
| Per-business destination (CLABE) | Funds must reach each business | Unverified whether pey accepts a destination per charge. The OpenAPI read in `pey-codi.md` shows `bankAccountId` (a ULID of a pey bank account with `codiStatus: ACTIVE`) on push/QR creation, and the default is the account tied to the API key. Whether `bankAccountId` can point to another business's account is unverified. |
| Fund dispersal (platform → business) | Only B1 needs it; B2/B3 pay each business directly, so payout and settlement infrastructure is B1-only | Unverified. `pey-codi.md` found no payout/transfer route in the public OpenAPI; and per Terms §5.2(d)/§5.4 a pooled dispersal flow is prohibited anyway. `applicationFee` is "la comisión de aplicación retenida por pey" (transaction object page): a fee kept by pey, not a merchant split. |
| KYC / KYB of each business | Onboarding legal entities (RFC, acta, representative) | Terms §3.2 (Koshi validates) and §5.4 (each merchant accepts the Terms) already require it; the concrete KYB steps and the acceptance workflow are unverified. `docs/pey-onboarding.md` shows pey validates the integrator before production. |
| Per-business API key and webhook | Isolation, key rotation, 24 h compromise report (rules §8.6/§9.4) | Model A's route `/webhooks/pey/{negocio_id}` already assumes this shape; unverified whether pey supports one key per sub-business under one integrator. |
| Reconciliation per business | Ledger, refunds, tax reports per business | Our ledger is already per business; a settlement ledger is needed only for B1 (prohibited). |
| Refunds | Model B platforms usually own refund liability | `pey-codi.md`: no cancel/refund route in the public OpenAPI; refunds go through the bank (Terms API §2.7). |

## 3. Regulatory duties (IDEA.md §18): unverified, needs counsel

These are risks to ask about, not conclusions:

- Holding or dispersing third-party funds (B1 only) can make the platform a regulated money-transmission or payment-fund-custody activity in Mexico (fintech law, CNBV/Banxico), and pey disclaims custody and dispersal (§2.3/§2.4). For B2/B3 the remaining legal uncertainty sits with the platform (its role as enabler, data and tax duties): **unverified**, needs counsel.
- Tax: when the platform collects, it may be the issuer of the receipt or a retention agent for platform income. **Unverified**; ask an accountant.
- Data: pey's Terms API §5.5 (cited in `pey-codi.md`) bars persisting fields its docs mark non-storable; with several businesses, our audit and redaction rules apply per business.
- Hackathon rules: the integrator must be a legal person or an individual with business activity with own CLABE (`docs/pey-onboarding.md`). Whether those rules allow dispersing to third parties is **unverified**.

## 4. Questions for pey

1. Can one integrator account own several businesses, each with its own CLABE, API key and webhook endpoint? Or is it one account per business?
2. Can a charge name a destination account (`bankAccountId`) belonging to another business? Which account types are valid?
3. Terms §3.3 requires prior written authorization for third-party destination charges: what is the process and criteria to be authorized as a §5.4 platform (each merchant in its own account)? Is §3.8 (merchant-owned account, provider uses its credentials) an alternative for us? Is any exception to the no-pooled-account rule ever granted, or is it absolute?
4. Koshi validates merchants (§3.2) and each merchant must accept the Terms (§5.4): what is the concrete acceptance workflow and the KYB documents per business, and how does the platform submit them?
5. Who is liable for refunds, chargebacks and disputes on CoDi and card in a platform setup?
6. §3.5 offers a sandbox to third-party providers: what coverage and access does it give for the two direct models (§3.8 and §5.4) (the guide announces a test environment as upcoming, per `pey-codi.md`)?
7. Does the event's production-validation process cover model B, or only a single business?

## 5. Impact on this codebase if B were adopted (estimate, unverified effort)

Mostly already per business: `negocio_id` in the webhook route, per-business ledger, per-business key storage. New: onboarding/KYC flow, fee model (a settlement or payout ledger only for the prohibited B1), per-business pey account linking, and the refund/dispute path. Not in v1.

## 6. Decision for Dylan

**Recommendation: keep model A for the hackathon** (single business, own pey account, no custody). Reasons: it matches the validation path in `docs/pey-onboarding.md`, and the Terms prohibit B1 (pooled account / dispersal, §5.2(d), §5.4) while the direct paths (B2 under §3.8, B3 under §5.4) need Koshi's validation (§3.2), each merchant's acceptance of the Terms (§5.4), under §3.8 the merchant's sole ownership of account and credentials, and, for third-party destination charges, prior written authorization (§3.3). Regulatory exposure is not zero: it is unverified for any variant and needs counsel (§3). Revisit model B only as a direct path (B2/B3), after pey answers questions 1–4 above. Dylan decides; record it with `uak decision` (class: product).
