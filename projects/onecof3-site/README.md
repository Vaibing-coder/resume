# OneCof3

Coffee shop website with a static-friendly menu and profile dialog, a separate checkout page, persistent browser cart, responsive navigation and reduced-motion behavior.

## Run locally

For the menu-only static page, open `index.html` directly. Cart storage works across `index.html` and `cart.html` when served from the same origin; a browser HTTP server is recommended:

```sh
python -m http.server 8000
```

For auth routes and order API, run the included Node server instead (Node.js 18+; no npm dependencies):

```sh
cp .env.example .env
# Fill in desired server-side values, then load them into the environment.
node backend/server.js
```

Open `http://localhost:8787`. On Windows, set environment variables in the terminal or use an environment-file loader already trusted in your deployment workflow. The server itself intentionally does not parse `.env` files or add dependencies.

## Cart and checkout

`index.html` stores menu selections in `localStorage` under `onecof3.cart.v1`; the cart drawer links to `cart.html`, which reads the same state and collects pickup/delivery selection and contact details. If the backend is served from the same origin, checkout POSTs to `/api/orders`. The sample backend validates the request but returns HTTP 503 until a real order service is connected; it does not pretend an order was accepted. Static hosting keeps menu/cart browsing functional, but cannot accept real orders. Treat all client-supplied prices as untrusted: the production order service must look up current prices from its trusted catalog, recalculate totals, validate fulfillment/address/availability and provide payment/confirmation flows.

## Configure authentication

The static page uses Supabase Auth directly in the browser. `index.html` contains only the Supabase project URL and publishable key; these are public client values and are safe to ship in a static page. OAuth sessions are persisted and refreshed by the Supabase JS client. The profile dialog reflects the real session, shows the authenticated email, handles OAuth errors, and provides a sign-out action. No successful login is shown until Supabase reports a session.

### Supabase and Google setup

1. In Supabase Dashboard → **Authentication → Providers → Google**, enable Google and enter the Google OAuth client ID and client secret. Keep the secret in Supabase only; never add it to this repository or browser code.
2. In Google Cloud Console, configure the OAuth consent screen and a **Web application** client. Set the authorized redirect URI to Supabase's callback URL shown in the Supabase Google provider settings (usually `https://uqbsmdosmitdzoquburv.supabase.co/auth/v1/callback`). Do not use the site's URL as the Google provider callback.
3. In Supabase Dashboard → **Authentication → URL Configuration**, set the Site URL to the canonical deployed HTTPS homepage URL (for example `https://example.com/`) and add that exact URL to Redirect URLs. For local testing, add exactly `http://localhost:8000/`. The site sends a same-origin canonical homepage return URL as `redirectTo`: `/index.html` is normalized to `/`, while a deployment under a subfolder keeps that base path (for example `/coffee/index.html` becomes `/coffee/`). Add the exact canonical URL, including any subfolder, to Supabase Redirect URLs.
4. Serve the site over HTTP(S), not `file://`, because OAuth redirect URLs require an allowed web origin. The local example is `python -m http.server 8000`; add exactly `http://localhost:8000/` to Supabase before testing.
5. The publishable key in `index.html` is intentionally not a secret. Do not put a Google client secret, Supabase service-role key, session secret, or email-provider credential in HTML, JavaScript, or `.env.example`.

The existing email form remains available only when `emailLinkUrl` is explicitly configured for a separate backend. It is not claimed to work by default. The older Node backend Google routes are not used by the static Google button.

### Email magic link

The route `/auth/email/request` creates a random, short-lived one-use token and applies basic per-process rate limits. `backend/server.js` has an explicit `deliverMagicLink` hook that currently refuses delivery even if provider variables are present: connect a vetted email-provider or SMTP adapter before enabling sign-in. Configure a verified sender/domain and secrets in server environment, never browser code. Do not return success until the adapter has confirmed message acceptance. The current example holds one-use tokens and rate limits in process memory; production needs a shared, durable store and distributed rate limiting.

### Environment and production notes

See `.env.example` for the separate Node backend example. The Node sample is a minimal, single-process starting point, not a fully hardened identity/order platform; its Google routes are independent of the static Supabase flow. For public production deployment, use HTTPS and configure Supabase Auth provider and redirect settings as described above. Order submission is deliberately disabled until a trusted fulfillment/payment integration is implemented.

### Google Sheets orders

The recommended setup uses a Google Apps Script Web App, so no OAuth refresh token is needed. The Node backend requires only `GOOGLE_SHEETS_WEBHOOK_URL` and `GOOGLE_SHEETS_WEBHOOK_SECRET` as server-side environment secrets. Missing or invalid settings keep `/api/orders` disabled (HTTP 503); success is returned only after the webhook confirms exactly one row. The endpoint must be the HTTPS `script.google.com/macros/s/.../exec` deployment URL.

#### Setup

1. Create a Google spreadsheet, rename its first tab to `Orders`, and add headers in row 1: `Timestamp`, `Customer`, `Phone`, `Address`, `Items`, `Total`, `Fulfillment`.
2. In that spreadsheet choose **Extensions → Apps Script**, replace the editor contents with the script below, and set `SHEET_NAME` to the tab name if you chose a different one. In **Project Settings → Script properties**, add `WEBHOOK_SECRET` with a randomly generated secret of at least 32 characters. Keep the Apps Script project private.
3. Choose **Deploy → New deployment → Web app**. Set **Execute as: Me** and **Who has access: Anyone** (public callers are authenticated by the shared secret). Deploy, authorize the requested spreadsheet access, and copy the deployment URL ending `/exec`. Do not add a Google API key or OAuth token to the website.
4. In the Node server's hosting secret/environment settings, set `GOOGLE_SHEETS_WEBHOOK_URL` to that URL and `GOOGLE_SHEETS_WEBHOOK_SECRET` to the same random secret. Restart/redeploy the backend. Do not put the URL/secret in HTML, browser JS, or a public source repository; `.env.example` contains only blank variable names.

Minimal Apps Script (its response shape is part of the backend contract):

```javascript
const SHEET_NAME = 'Orders';

function doPost(e) {
  const lock = LockService.getScriptLock();
  try {
    const data = JSON.parse(e.postData.contents);
    const secret = PropertiesService.getScriptProperties().getProperty('WEBHOOK_SECRET');
    if (!secret || !data || data.secret !== secret || !Array.isArray(data.row) || data.row.length !== 7) {
      return json({ ok: false });
    }
    const row = data.row;
    if (typeof row[5] !== 'number' || !Number.isFinite(row[5]) || row[5] < 0 || !['pickup', 'delivery'].includes(row[6])) {
      return json({ ok: false });
    }
    lock.waitLock(10000);
    const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(SHEET_NAME);
    if (!sheet) return json({ ok: false });
    const safeText = (value) => {
      const text = String(value == null ? '' : value);
      return /^[\\s]*[=+@-]/.test(text) ? "'" + text : text;
    };
    sheet.appendRow(row.slice(0, 5).map(safeText).concat([row[5], safeText(row[6])]));
    return json({ ok: true, updatedRows: 1 });
  } catch (error) {
    return json({ ok: false });
  } finally {
    if (lock.hasLock()) lock.releaseLock();
  }
}

function json(value) {
  return ContentService.createTextOutput(JSON.stringify(value))
    .setMimeType(ContentService.MimeType.JSON);
}
```

The public API remains validated on the Node backend: only known catalog items and fixed prices are accepted, totals are recalculated server-side, malformed orders are rejected, and an in-process per-IP rate limit is retained. Text cells are formula-protected and the Sheets API / webhook only receives rows generated by the backend. OAuth direct-write configuration remains supported as an alternative: it uses the previous `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `GOOGLE_SHEETS_REFRESH_TOKEN`, `GOOGLE_SHEETS_SPREADSHEET_ID`, `GOOGLE_SHEETS_OWNER_EMAIL`, and `GOOGLE_SHEETS_RANGE` variables when the webhook pair is not configured.

This simple shared-secret webhook has real tradeoffs: the `/exec` URL is public and the secret is a bearer credential embedded in the private Apps Script source; anyone who obtains it can append arbitrary rows by calling the script directly, bypassing Node's order validation and rate limit. Protect the script project and secret, rotate both the script constant and server env if exposed, and consider the legacy OAuth adapter or a stronger authenticated service if this exposure is unacceptable. Apps Script may redirect requests and quotas/execution limits apply; verify the deployed URL in a private test spreadsheet before production use. The integration was tested only with fake local fetch responses; no real orders were sent and no deployment or Google authorization was performed. The adapter does not add payment processing, durable retries, idempotency, or distributed abuse protection.

## Images

Images are direct `images.unsplash.com` URLs with the requested crop/quality parameters and a second URL fallback on failure. The runtime environment could not establish an HTTPS connection to Unsplash (curl returned HTTP code `000` for each checked URL), so no images were downloaded and URL availability could not be verified from this environment. The site keeps the source URLs rather than making an unsupported claim of verification. Local downloadable assets can be added under `assets/photos/` and referenced with relative paths when network access is available.
