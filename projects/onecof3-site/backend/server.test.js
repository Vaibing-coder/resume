'use strict';

const assert = require('node:assert/strict');
const { PassThrough } = require('node:stream');
const {
  validateEmail,
  createSignedSession,
  verifySignedSession,
  clientIp,
  handle,
  isRateLimited,
  requestWindows,
  MAX_REQUEST_WINDOWS,
  validateOrder,
  sanitizeSheetValue,
  buildOrderSheetRow,
  isSheetsConfigured,
  isSheetsWebhookConfigured,
  appendOrderToSheets
} = require('./server');

assert.equal(validateEmail('guest@example.com'), true);
assert.equal(validateEmail('not-an-email'), false);

assert.equal(validateOrder({ fulfillment: 'pickup', customer: { name: 'A User', phone: '+12345', email: 'a@example.com', address: '' }, items: [{ name: 'Капучино', price: 240, quantity: 2 }] }), true);
assert.equal(validateOrder({ fulfillment: 'pickup', customer: { name: 'A User', phone: '+12345', email: 'a@example.com' }, items: [null] }), false, 'malformed item records must be rejected as invalid input');
assert.equal(validateOrder({ fulfillment: 'pickup', customer: { name: 'A User', phone: '+12345', email: 'a@example.com' }, items: [{ name: '=IMPORTXML("x")', price: 240, quantity: 1 }] }), false, 'unknown client-supplied items must be rejected');
assert.equal(sanitizeSheetValue('=IMPORTXML("x")').startsWith("'"), true, 'formula-like values must be written as text');
assert.equal(sanitizeSheetValue('  +1').startsWith("'"), true, 'leading whitespace must not bypass formula defense');
const orderRow = buildOrderSheetRow({ fulfillment: 'pickup', customer: { name: 'A User', phone: '+12345', email: 'a@example.com' }, items: [{ name: 'Капучино', price: 240, quantity: 2 }] });
assert.equal(orderRow[5], 480, 'row total must be calculated server-side');
assert.equal(isSheetsConfigured({}), false);
assert.equal(isSheetsConfigured({ GOOGLE_SHEETS_WEBHOOK_URL: 'https://script.google.com/macros/s/test/exec' }), false);
assert.equal(isSheetsConfigured({ GOOGLE_SHEETS_WEBHOOK_URL: 'https://script.google.com/macros/s/test/exec', GOOGLE_SHEETS_WEBHOOK_SECRET: 'webhook-secret-with-at-least-32-characters' }), true, 'Apps Script webhook only needs its URL and a shared secret');
assert.equal(isSheetsConfigured({ GOOGLE_SHEETS_WEBHOOK_URL: 'https://script.google.com/macros/s/test/exec', GOOGLE_SHEETS_WEBHOOK_SECRET: '   ' }), false, 'a whitespace-only webhook secret must not enable order submission');
assert.equal(isSheetsWebhookConfigured({ GOOGLE_SHEETS_WEBHOOK_URL: 'http://script.google.com/macros/s/test/exec', GOOGLE_SHEETS_WEBHOOK_SECRET: 'webhook-secret-with-at-least-32-characters' }), false, 'webhook must use HTTPS');
assert.equal(isSheetsConfigured({ GOOGLE_SHEETS_SPREADSHEET_ID: 'id', GOOGLE_SHEETS_OWNER_EMAIL: 'owner@example.com' }), false, 'all required OAuth values are required');

const session = createSignedSession({ sub: 'google-user', email: 'guest@example.com' }, 'test-session-secret', 60);
const verified = verifySignedSession(session, 'test-session-secret');
assert.equal(verified.email, 'guest@example.com');
assert.equal(verifySignedSession(session, 'wrong-secret'), null);

const socketAddress = '203.0.113.8';
assert.equal(clientIp({ headers: { 'x-forwarded-for': '198.51.100.1' }, socket: { remoteAddress: socketAddress } }), socketAddress,
  'untrusted X-Forwarded-For must not let clients evade the per-IP rate limit');
assert.equal(clientIp({ headers: {}, socket: { remoteAddress: socketAddress } }), socketAddress);

assert.equal(typeof isRateLimited, 'function', 'request-window cleanup must be exposed for regression testing');
requestWindows.clear();
requestWindows.set('expired', { count: 1, reset: Date.now() - 1 });
requestWindows.set('active', { count: 1, reset: Date.now() + 60_000 });
isRateLimited('new-key', 8, 60_000);
assert.equal(requestWindows.has('expired'), false, 'expired request-window records must be removed');
assert.equal(requestWindows.has('active'), true, 'active request-window records must be retained');

requestWindows.clear();
for (let index = 0; index < MAX_REQUEST_WINDOWS + 100; index += 1) {
  isRateLimited(`key-${index}`, 8, 60_000);
}
assert.ok(requestWindows.size <= MAX_REQUEST_WINDOWS, 'request-window map must remain bounded');
requestWindows.clear();

function requestOrder(body, remoteAddress) {
  return new Promise((resolve, reject) => {
    const request = new PassThrough();
    request.method = 'POST'; request.url = '/api/orders'; request.headers = { host: 'localhost', 'content-type': 'application/json' };
    request.socket = { remoteAddress };
    const response = new PassThrough();
    response.headersSent = false;
    response.writeHead = (status) => { response.statusCode = status; response.headersSent = true; };
    const chunks = [];
    response.on('data', (chunk) => chunks.push(chunk));
    response.on('end', () => resolve({ statusCode: response.statusCode, body: Buffer.concat(chunks).toString() }));
    Promise.resolve(handle(request, response)).catch(reject);
    request.end(JSON.stringify(body));
  });
}

function requestStaticPath(pathname) {
  return new Promise((resolve, reject) => {
    const request = { method: 'GET', url: pathname, headers: { host: 'localhost' } };
    const response = new PassThrough();
    response.headersSent = false;
    response.writeHead = (status) => {
      response.statusCode = status;
      response.headersSent = true;
    };
    const chunks = [];
    response.on('data', (chunk) => chunks.push(chunk));
    response.on('end', () => resolve({ statusCode: response.statusCode, body: Buffer.concat(chunks).toString() }));
    Promise.resolve(handle(request, response)).catch(reject);
  });
}

(async () => {
  const sheetsEnv = { GOOGLE_OAUTH_CLIENT_ID: 'client', GOOGLE_OAUTH_CLIENT_SECRET: 'secret', GOOGLE_SHEETS_REFRESH_TOKEN: 'refresh', GOOGLE_SHEETS_SPREADSHEET_ID: 'sheet-id', GOOGLE_SHEETS_OWNER_EMAIL: 'owner@example.com', GOOGLE_SHEETS_RANGE: 'Orders!A:G' };
  const fetchCalls = [];
  const sheetsFetch = async (url, options = {}) => {
    fetchCalls.push({ url: String(url), options });
    if (String(url).includes('oauth2.googleapis.com/token')) return { ok: true, json: async () => ({ access_token: 'access', scope: 'openid email https://www.googleapis.com/auth/spreadsheets' }) };
    if (String(url).includes('openidconnect.googleapis.com')) return { ok: true, json: async () => ({ email: 'owner@example.com', email_verified: true }) };
    return { ok: true, json: async () => ({ updates: { updatedRows: 1 } }) };
  };
  const orderBody = { fulfillment: 'pickup', customer: { name: 'A User', phone: '+12345', email: 'a@example.com' }, items: [{ name: 'Капучино', price: 240, quantity: 2 }] };
  const sheetsEnvNames = ['GOOGLE_SHEETS_WEBHOOK_URL', 'GOOGLE_SHEETS_WEBHOOK_SECRET', 'GOOGLE_OAUTH_CLIENT_ID', 'GOOGLE_OAUTH_CLIENT_SECRET', 'GOOGLE_SHEETS_REFRESH_TOKEN', 'GOOGLE_SHEETS_SPREADSHEET_ID', 'GOOGLE_SHEETS_OWNER_EMAIL', 'GOOGLE_SHEETS_RANGE'];
  const savedSheetsEnv = Object.fromEntries(sheetsEnvNames.map((name) => [name, process.env[name]]));
  sheetsEnvNames.forEach((name) => delete process.env[name]);
  const unconfiguredResponse = await requestOrder(orderBody, '198.51.100.76');
  assert.equal(unconfiguredResponse.statusCode, 503, 'orders must not report acceptance when Sheets is not configured');
  sheetsEnvNames.forEach((name) => {
    if (savedSheetsEnv[name] !== undefined) process.env[name] = savedSheetsEnv[name];
  });

  const limitedResponses = [];
  for (let index = 0; index < 6; index += 1) limitedResponses.push(await requestOrder(orderBody, '198.51.100.77'));
  assert.equal(limitedResponses[5].statusCode, 429, 'order endpoint must rate-limit unauthenticated submissions per direct client IP');

  await appendOrderToSheets({ fulfillment: 'pickup', customer: { name: 'A User', phone: '+12345', email: 'a@example.com' }, items: [{ name: 'Капучино', price: 240, quantity: 2 }] }, sheetsEnv, sheetsFetch);
  assert.equal(fetchCalls.length, 3, 'must refresh OAuth, verify owner identity, and append');

  const webhookEnv = { GOOGLE_SHEETS_WEBHOOK_URL: 'https://script.google.com/macros/s/test/exec', GOOGLE_SHEETS_WEBHOOK_SECRET: 'webhook-secret-with-at-least-32-characters' };
  let webhookRequest;
  const webhookFetch = async (url, options) => {
    webhookRequest = { url: String(url), options };
    return { ok: true, json: async () => ({ ok: true, updatedRows: 1 }) };
  };
  await appendOrderToSheets({ fulfillment: 'pickup', customer: { name: 'A User', phone: '+12345', email: 'a@example.com' }, items: [{ name: 'Капучино', price: 240, quantity: 2 }] }, webhookEnv, webhookFetch);
  assert.equal(webhookRequest.url, webhookEnv.GOOGLE_SHEETS_WEBHOOK_URL);
  assert.equal(JSON.parse(webhookRequest.options.body).secret, webhookEnv.GOOGLE_SHEETS_WEBHOOK_SECRET);
  const webhookRow = JSON.parse(webhookRequest.options.body).row;
  assert.match(webhookRow[0], /^20\d\d-/);
  assert.deepEqual(webhookRow.slice(1, 5), ['A User', "'+12345", 'Самовывоз', 'Капучино × 2']);
  assert.equal(webhookRow[5], 480);
  await assert.rejects(appendOrderToSheets({ fulfillment: 'pickup', customer: { name: 'A User', phone: '+12345', email: 'a@example.com' }, items: [{ name: 'Капучино', price: 240, quantity: 2 }] }, webhookEnv, async () => ({ ok: true, json: async () => ({ ok: false, updatedRows: 0 }) })), /did not confirm the order row/);
  const appendCall = fetchCalls[2];
  assert.equal(JSON.parse(appendCall.options.body).values[0][5], 480);
  assert.ok(appendCall.url.includes('valueInputOption=RAW'), 'untrusted text must never be parsed as formulas');
  await assert.rejects(appendOrderToSheets({ fulfillment: 'pickup', customer: { name: 'A User', phone: '+12345', email: 'a@example.com' }, items: [{ name: 'Капучино', price: 240, quantity: 2 }] }, sheetsEnv, async (url, options = {}) => {
    if (String(url).includes('oauth2.googleapis.com/token')) return { ok: true, json: async () => ({ access_token: 'access', scope: 'openid email https://www.googleapis.com/auth/spreadsheets' }) };
    return { ok: true, json: async () => ({ email: 'attacker@example.com', email_verified: true }) };
  }), /not authorized for the configured owner/);

  for (const pathname of ['/backend/server.js', '/../backend/server.js']) {
    const response = await requestStaticPath(pathname);
    assert.ok([403, 404].includes(response.statusCode), `${pathname} must not expose backend source`);
    assert.equal(response.body.includes("'use strict'"), false, `${pathname} must not return server source`);
  }
  console.log('backend unit checks passed');
})();
