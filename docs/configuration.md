# Configuration

<!-- docfiel:begin overview -->
The server reads its settings from environment variables, or from a `.env` file in the folder where you start it. `app/config.py` declares them, and `.env.example` has the names to copy. An empty value counts as not set.

No variable is required to start the server. Each group below says what you lose without it.
<!-- docfiel:end overview -->

<!-- docfiel:begin core -->
## Data and demo

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | Database address | `sqlite:///./apunta.db` |
| `DEMO_MODE` | Uses fake pey and AI services when their keys are missing | Off |
| `SEED_DEMO` | On start, fills an empty database with the business El Fogón and an open bill | Off |
| `PUBLIC_BASE_URL` | Public HTTPS address, used in links sent to customers and in payment links | Not set |
| `REDIS_URL` | Shares charge locks between copies of the server | Not set: they stay in memory |

The declared dependencies include no driver for a database server such as PostgreSQL. To use one, add its driver.
<!-- docfiel:end core -->

<!-- docfiel:begin payments -->
## Payments

| Variable | Purpose |
|---|---|
| `PEY_API_KEY` | Creates real charges. Without it, charges answer 503 unless `DEMO_MODE` is on |
| `PEY_WEBHOOK_SECRET` | Checks the signature of pey webhooks. Without it, they are rejected |
| `PEY_BASE_URL` | Another address for the pey API. The default is `https://api.pey.mx` |
| `ENCRYPTION_KEY` | Fernet key that encrypts each business's pey keys and customers' tax data. Without it, neither can be saved |
| `ESCALERA_TIMER_S` | Seconds before an unpaid push is reviewed. The default is 120, kept between 90 and 180 |

A business can store its own pey keys. Webhooks, the payment link timer and the nightly job use them. The Cobrar button and the 60-second check use only `PEY_API_KEY`.

Set `ESCALERA_TIMER_S` in the environment of the process: the server does not read it from `.env`.
<!-- docfiel:end payments -->

<!-- docfiel:begin messages -->
## WhatsApp and verification codes

| Variable | Purpose |
|---|---|
| `WHATSAPP_TOKEN` | Access to the WhatsApp Cloud API |
| `WHATSAPP_PHONE_NUMBER_ID` | Number that sends the messages |
| `WHATSAPP_VERIFY_TOKEN` | Confirms the webhook when you register it in Meta |
| `WHATSAPP_APP_SECRET` | Checks the signature of incoming messages |
| `WHATSAPP_PUBLIC_NUMBER` | Number that customers write to from the QR. It is not in `.env.example` |
| `WHATSAPP_OTP_TEMPLATE` | Message template for verification codes |
| `SMS_PROVIDER`, `SMS_API_KEY` | SMS codes. Only the `fake` provider exists, and it sends nothing |
| `CAPTCHA_SECRET` | Turnstile check after several wrong codes |

The first four go together: if one is missing, the server uses a fake that sends no messages.

Without a template or an SMS provider, the server accepts a simulated code instead of sending one. Do not use it that way with real customers.
<!-- docfiel:end messages -->

<!-- docfiel:begin staff -->
## Staff access

| Variable | Purpose | Default |
|---|---|---|
| `STAFF_AUTH` | Asks for a staff session on the owner and waiter routes | Off |
| `SESSION_SECRET` | Signs the staff session. Without it, nobody can sign in | Not set |

With `STAFF_AUTH` off, most staff routes are open to anyone who can reach the server.
<!-- docfiel:end staff -->

<!-- docfiel:begin ai -->
## AI and invoices

| Variable | Purpose |
|---|---|
| `ANTHROPIC_API_KEY` | Reads menus and voice orders with Claude |
| `STT_PROVIDER`, `STT_API_KEY` | Turns voice into text. The only provider is `openai` |
| `PAC_PROVIDER` | Issues invoices. Only `fake` exists, and its invoices are not valid |
<!-- docfiel:end ai -->

<!-- docfiel:begin unused -->
## Declared but not used

No code outside `app/config.py` reads `SMTP_URL`, `SMS_SENDER`, `CAPTCHA_SITE_KEY`, `PAC_USER` or `PAC_PASSWORD`.
<!-- docfiel:end unused -->

<!-- docfiel:begin mobile -->
## Unity app

`ARCORE_API_KEY` must be in the environment before you open Unity. The build puts it inside the mobile package, so restrict the key as the [app's guide](../mobile/ar/README.md) says.
<!-- docfiel:end mobile -->
