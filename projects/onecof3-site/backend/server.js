'use strict';

const http = require('node:http');
const https = require('node:https');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const { URL } = require('node:url');

const ROOT = path.resolve(process.env.STATIC_ROOT || path.join(__dirname, '..'));
const PORT = Number(process.env.PORT || 8787);
const isProduction = process.env.NODE_ENV === 'production';
const pendingMagicLinks = new Map();
const requestWindows = new Map();
const MAX_REQUEST_WINDOWS = 10_000;
const MAX_BODY_BYTES = 16 * 1024;
const MAGIC_LINK_TTL_SECONDS = 15 * 60;
const SESSION_TTL_SECONDS = 7 * 24 * 60 * 60;

function requiredEnv(name) {
  const value = process.env[name];
  if (!value) throw new Error(`Missing required environment variable: ${name}`);
  return value;
}

function base64Url(value) { return Buffer.from(value).toString('base64url'); }
function fromBase64Url(value) { return Buffer.from(value, 'base64url'); }

function timingSafeEqualText(a, b) {
  const left = Buffer.from(String(a));
  const right = Buffer.from(String(b));
  return left.length === right.length && crypto.timingSafeEqual(left, right);
}

function validateEmail(value) {
  return typeof value === 'string' && value.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

function createSignedSession(claims, secret, ttlSeconds = SESSION_TTL_SECONDS) {
  const now = Math.floor(Date.now() / 1000);
  const payload = Buffer.from(JSON.stringify({ ...claims, iat: now, exp: now + ttlSeconds }));
  const key = crypto.createHash('sha256').update(secret).digest();
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
  const encrypted = Buffer.concat([cipher.update(payload), cipher.final()]);
  return [iv, cipher.getAuthTag(), encrypted].map(base64Url).join('.');
}

function verifySignedSession(token, secret) {
  try {
    const parts = String(token || '').split('.');
    if (parts.length !== 3) return null;
    const [iv, tag, encrypted] = parts.map(fromBase64Url);
    const key = crypto.createHash('sha256').update(secret).digest();
    const decipher = crypto.createDecipheriv('aes-256-gcm', key, iv);
    decipher.setAuthTag(tag);
    const claims = JSON.parse(Buffer.concat([decipher.update(encrypted), decipher.final()]).toString('utf8'));
    return claims.exp > Math.floor(Date.now() / 1000) ? claims : null;
  } catch { return null; }
}

function parseCookies(request) {
  return Object.fromEntries((request.headers.cookie || '').split(';').filter(Boolean).map((part) => {
    const index = part.indexOf('=');
    return [part.slice(0, index).trim(), decodeURIComponent(part.slice(index + 1).trim())];
  }));
}

function cookie(name, value, options = {}) {
  const parts = [`${name}=${encodeURIComponent(value)}`, `Path=${options.path || '/'}`];
  if (options.maxAge !== undefined) parts.push(`Max-Age=${options.maxAge}`);
  if (options.httpOnly !== false) parts.push('HttpOnly');
  parts.push(`SameSite=${options.sameSite || 'Lax'}`);
  if (isProduction || options.secure) parts.push('Secure');
  return parts.join('; ');
}

function sendJson(response, status, body, headers = {}) {
  const data = JSON.stringify(body);
  response.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers });
  response.end(data);
}

function redirect(response, location, headers = {}) {
  response.writeHead(302, { Location: location, 'Cache-Control': 'no-store', ...headers });
  response.end();
}

function htmlError(response, status, message) {
  response.writeHead(status, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
  response.end(`<!doctype html><meta charset="utf-8"><title>OneCof3 — ошибка</title><p>${message}</p>`);
}

function readJson(request) {
  return new Promise((resolve, reject) => {
    let body = '';
    request.on('data', (chunk) => {
      body += chunk;
      if (Buffer.byteLength(body) > MAX_BODY_BYTES) {
        reject(Object.assign(new Error('Request body too large'), { statusCode: 413 }));
        request.destroy();
      }
    });
    request.on('end', () => {
      try { resolve(body ? JSON.parse(body) : {}); } catch { reject(Object.assign(new Error('Invalid JSON'), { statusCode: 400 })); }
    });
    request.on('error', reject);
  });
}

function clientIp(request) {
  // x-forwarded-for is attacker-controlled unless a trusted proxy has stripped/replaced it.
  // This app does not have a trusted-proxy configuration, so rate-limit the direct peer.
  return String(request.socket && request.socket.remoteAddress || '').trim();
}

function isRateLimited(key, limit, windowMs) {
  const now = Date.now();
  for (const [windowKey, window] of requestWindows) {
    if (window.reset <= now) requestWindows.delete(windowKey);
  }
  const current = requestWindows.get(key) || { count: 0, reset: now + windowMs };
  if (current.reset <= now) { current.count = 0; current.reset = now + windowMs; }
  current.count += 1;
  if (!requestWindows.has(key) && requestWindows.size >= MAX_REQUEST_WINDOWS) {
    requestWindows.delete(requestWindows.keys().next().value);
  }
  requestWindows.set(key, current);
  return current.count > limit;
}

function googleConfig() {
  return {
    clientId: requiredEnv('GOOGLE_OAUTH_CLIENT_ID'),
    clientSecret: requiredEnv('GOOGLE_OAUTH_CLIENT_SECRET'),
    redirectUrl: requiredEnv('GOOGLE_OAUTH_REDIRECT_URL')
  };
}
function sessionSecret() { return requiredEnv('AUTH_SESSION_SECRET'); }

function startGoogle(request, response) {
  const config = googleConfig();
  const state = crypto.randomBytes(32).toString('base64url');
  const authUrl = new URL('https://accounts.google.com/o/oauth2/v2/auth');
  authUrl.search = new URLSearchParams({ client_id: config.clientId, redirect_uri: config.redirectUrl, response_type: 'code', scope: 'openid email profile', state, access_type: 'online', prompt: 'select_account' });
  redirect(response, authUrl.toString(), { 'Set-Cookie': cookie('onecof3_oauth_state', state, { maxAge: 600 }) });
}

async function exchangeGoogleCode(code, config) {
  const tokenResponse = await fetch('https://oauth2.googleapis.com/token', {
    method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ code, client_id: config.clientId, client_secret: config.clientSecret, redirect_uri: config.redirectUrl, grant_type: 'authorization_code' })
  });
  if (!tokenResponse.ok) throw new Error('Google token exchange failed');
  const token = await tokenResponse.json();
  if (!token.access_token) throw new Error('Google did not return an access token');
  const profileResponse = await fetch('https://openidconnect.googleapis.com/v1/userinfo', { headers: { Authorization: `Bearer ${token.access_token}` } });
  if (!profileResponse.ok) throw new Error('Google profile request failed');
  const profile = await profileResponse.json();
  if (!profile.sub || !validateEmail(profile.email) || profile.email_verified !== true) throw new Error('Google account email is not verified');
  return { sub: `google:${profile.sub}`, email: profile.email.toLowerCase(), name: profile.name || '' };
}

async function googleCallback(request, response, url) {
  const stateCookie = parseCookies(request).onecof3_oauth_state;
  if (!url.searchParams.get('state') || !stateCookie || !timingSafeEqualText(url.searchParams.get('state'), stateCookie)) return htmlError(response, 400, 'Не удалось проверить OAuth state. Начните вход снова.');
  if (url.searchParams.get('error')) return htmlError(response, 400, 'Вход через Google отменён или отклонён.');
  const code = url.searchParams.get('code');
  if (!code) return htmlError(response, 400, 'Google не вернул код авторизации.');
  try {
    const user = await exchangeGoogleCode(code, googleConfig());
    const token = createSignedSession(user, sessionSecret());
    redirect(response, process.env.AUTH_SUCCESS_REDIRECT || '/', { 'Set-Cookie': [cookie('onecof3_oauth_state', '', { maxAge: 0 }), cookie('onecof3_session', token, { maxAge: SESSION_TTL_SECONDS })] });
  } catch (error) {
    console.error('[auth] Google callback failed:', error.message);
    htmlError(response, 502, 'Не удалось завершить вход через Google. Попробуйте снова.');
  }
}

// This intentionally does not claim delivery when no provider is configured. Plug an SMTP/API adapter into this hook.
async function deliverMagicLink(email, link) {
  if (!process.env.EMAIL_PROVIDER_URL || !process.env.EMAIL_PROVIDER_API_KEY || !process.env.EMAIL_FROM) throw new Error('Email provider is not configured');
  throw new Error('Email provider adapter is not installed; configure an approved adapter before enabling email login');
}

async function requestMagicLink(request, response) {
  if (isRateLimited(`ip:${clientIp(request)}`, 8, 15 * 60 * 1000)) return sendJson(response, 429, { error: 'Слишком много запросов. Попробуйте позже.' });
  const body = await readJson(request);
  const email = typeof body.email === 'string' ? body.email.trim().toLowerCase() : '';
  if (!validateEmail(email)) return sendJson(response, 400, { error: 'Укажите корректный email.' });
  if (isRateLimited(`email:${email}`, 3, 15 * 60 * 1000)) return sendJson(response, 429, { error: 'Слишком много запросов. Попробуйте позже.' });
  const rawToken = crypto.randomBytes(32).toString('base64url');
  const tokenHash = crypto.createHash('sha256').update(rawToken).digest('hex');
  pendingMagicLinks.set(tokenHash, { email, expiresAt: Date.now() + MAGIC_LINK_TTL_SECONDS * 1000 });
  const link = new URL('/auth/email/verify', process.env.PUBLIC_ORIGIN || `http://localhost:${PORT}`);
  link.searchParams.set('token', rawToken);
  try {
    await deliverMagicLink(email, link.toString());
    return sendJson(response, 202, { message: 'Если адрес можно использовать, письмо со ссылкой скоро придёт.' });
  } catch (error) {
    pendingMagicLinks.delete(tokenHash);
    console.error('[auth] magic link delivery failed:', error.message);
    return sendJson(response, 503, { error: 'Сервис отправки email не настроен или временно недоступен.' });
  }
}

function verifyMagicLink(request, response, url) {
  const rawToken = url.searchParams.get('token') || '';
  const hash = crypto.createHash('sha256').update(rawToken).digest('hex');
  const record = pendingMagicLinks.get(hash);
  pendingMagicLinks.delete(hash);
  if (!record || record.expiresAt <= Date.now()) return htmlError(response, 400, 'Ссылка недействительна или уже использована.');
  const token = createSignedSession({ sub: `email:${record.email}`, email: record.email, name: '' }, sessionSecret());
  redirect(response, process.env.AUTH_SUCCESS_REDIRECT || '/', { 'Set-Cookie': cookie('onecof3_session', token, { maxAge: SESSION_TTL_SECONDS }) });
}

const TRUSTED_CATALOG = Object.freeze({
  'Капучино': 240,
  'Фильтр дня': 260,
  'Эспрессо-тоник': 290,
  'Сырники': 320,
  'Банановый хлеб': 210,
  'Матча-тоник': 310
});
const SHEETS_SCOPE = 'https://www.googleapis.com/auth/spreadsheets';
const OWNER_IDENTITY_SCOPES = ['openid', 'email'];

function validateOrder(body) {
  if (!body || !Array.isArray(body.items) || body.items.length < 1 || body.items.length > 50) return false;
  if (!['pickup', 'delivery'].includes(body.fulfillment)) return false;
  if (!body.customer || !validateEmail(body.customer.email) || typeof body.customer.name !== 'string' || body.customer.name.trim().length < 2 || typeof body.customer.phone !== 'string' || body.customer.phone.trim().length < 5) return false;
  if (body.fulfillment === 'delivery' && (typeof body.customer.address !== 'string' || body.customer.address.trim().length < 5)) return false;
  return body.items.every((item) => item && typeof item === 'object' && typeof item.name === 'string' && item.name.trim().length > 0 && item.name.length <= 120 && Object.hasOwn(TRUSTED_CATALOG, item.name.trim()) && Number.isInteger(item.quantity) && item.quantity > 0 && item.quantity <= 50 && Number.isInteger(item.price) && item.price === TRUSTED_CATALOG[item.name.trim()]);
}

function sanitizeSheetValue(value) {
  const text = String(value ?? '');
  return /^[\s]*[=+@-]/.test(text) ? `'${text}` : text;
}

function buildOrderSheetRow(order) {
  const items = order.items.map((item) => `${item.name.trim()} × ${item.quantity}`).join('\\n');
  const total = order.items.reduce((sum, item) => sum + TRUSTED_CATALOG[item.name.trim()] * item.quantity, 0);
  return [
    new Date().toISOString(),
    sanitizeSheetValue(order.customer.name.trim()),
    sanitizeSheetValue(order.customer.phone.trim()),
    sanitizeSheetValue(order.customer.address?.trim() || 'Самовывоз'),
    sanitizeSheetValue(items),
    total,
    order.fulfillment
  ];
}

function isSheetsWebhookConfigured(env = process.env) {
  try {
    const url = new URL(String(env.GOOGLE_SHEETS_WEBHOOK_URL || ''));
    return url.protocol === 'https:' && url.hostname === 'script.google.com' && url.pathname.startsWith('/macros/s/') && url.pathname.endsWith('/exec') && typeof env.GOOGLE_SHEETS_WEBHOOK_SECRET === 'string' && env.GOOGLE_SHEETS_WEBHOOK_SECRET.trim().length >= 32;
  } catch { return false; }
}

function isSheetsOAuthConfigured(env = process.env) {
  return Boolean(env.GOOGLE_OAUTH_CLIENT_ID && env.GOOGLE_OAUTH_CLIENT_SECRET && env.GOOGLE_SHEETS_REFRESH_TOKEN && env.GOOGLE_SHEETS_SPREADSHEET_ID && env.GOOGLE_SHEETS_OWNER_EMAIL && env.GOOGLE_SHEETS_RANGE);
}

function isSheetsConfigured(env = process.env) {
  return isSheetsWebhookConfigured(env) || isSheetsOAuthConfigured(env);
}

async function appendOrderToSheetsWebhook(order, env, fetchImpl) {
  const response = await fetchImpl(env.GOOGLE_SHEETS_WEBHOOK_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ secret: env.GOOGLE_SHEETS_WEBHOOK_SECRET, row: buildOrderSheetRow(order) })
  });
  if (!response.ok) throw new Error('Google Sheets webhook failed');
  const result = await response.json();
  if (result.ok !== true || result.updatedRows !== 1) throw new Error('Google Sheets webhook did not confirm the order row');
  return result;
}

async function fetchGoogleAccessToken(env, fetchImpl = fetch) {
  const tokenResponse = await fetchImpl('https://oauth2.googleapis.com/token', {
    method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ client_id: env.GOOGLE_OAUTH_CLIENT_ID, client_secret: env.GOOGLE_OAUTH_CLIENT_SECRET, refresh_token: env.GOOGLE_SHEETS_REFRESH_TOKEN, grant_type: 'refresh_token' })
  });
  if (!tokenResponse.ok) throw new Error('Google Sheets token refresh failed');
  const token = await tokenResponse.json();
  if (!token.access_token) throw new Error('Google did not return a Sheets access token');
  const grantedScopes = String(token.scope || '').split(/\s+/).filter(Boolean);
  if (!grantedScopes.includes(SHEETS_SCOPE) || !OWNER_IDENTITY_SCOPES.every((scope) => grantedScopes.includes(scope))) throw new Error('Google OAuth token lacks the required limited Sheets/owner identity scopes');
  return token.access_token;
}

async function appendOrderToSheets(order, env = process.env, fetchImpl = fetch) {
  if (!isSheetsConfigured(env)) throw new Error('Google Sheets is not configured');
  if (isSheetsWebhookConfigured(env)) return appendOrderToSheetsWebhook(order, env, fetchImpl);
  const accessToken = await fetchGoogleAccessToken(env, fetchImpl);
  const profileResponse = await fetchImpl('https://openidconnect.googleapis.com/v1/userinfo', { headers: { Authorization: `Bearer ${accessToken}` } });
  if (!profileResponse.ok) throw new Error('Google Sheets owner authorization failed');
  const profile = await profileResponse.json();
  if (profile.email_verified !== true || String(profile.email || '').toLowerCase() !== String(env.GOOGLE_SHEETS_OWNER_EMAIL).trim().toLowerCase()) throw new Error('Google Sheets token is not authorized for the configured owner');
  const endpoint = `https://sheets.googleapis.com/v4/spreadsheets/${encodeURIComponent(env.GOOGLE_SHEETS_SPREADSHEET_ID)}/values/${encodeURIComponent(env.GOOGLE_SHEETS_RANGE)}:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS&includeValuesInResponse=false`;
  const sheetResponse = await fetchImpl(endpoint, { method: 'POST', headers: { Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' }, body: JSON.stringify({ majorDimension: 'ROWS', values: [buildOrderSheetRow(order)] }) });
  if (!sheetResponse.ok) throw new Error('Google Sheets append failed');
  const result = await sheetResponse.json();
  if (!result.updates || result.updates.updatedRows !== 1) throw new Error('Google Sheets did not confirm the order row');
  return result;
}

async function submitOrder(request, response) {
  if (isRateLimited(`orders-ip:${clientIp(request)}`, 5, 15 * 60 * 1000)) return sendJson(response, 429, { error: 'Слишком много заказов. Попробуйте позже.' });
  const body = await readJson(request);
  if (!validateOrder(body)) return sendJson(response, 400, { error: 'Проверьте состав заказа и данные покупателя.' });
  if (!isSheetsConfigured()) return sendJson(response, 503, { error: 'Приём заказов временно недоступен: Google Sheets не настроен.' });
  try {
    await appendOrderToSheets(body);
    return sendJson(response, 201, { message: 'Заказ принят.' });
  } catch (error) {
    console.error('[orders] Google Sheets append failed:', error.message);
    return sendJson(response, 503, { error: 'Не удалось подтвердить запись заказа. Попробуйте позже.' });
  }
}

function serveStatic(request, response, url) {
  let pathname;
  try { pathname = decodeURIComponent(url.pathname); } catch { return sendJson(response, 400, { error: 'Некорректный путь.' }); }
  const relative = pathname === '/' ? 'index.html' : pathname.replace(/^\/+/, '');
  const segments = relative.split(/[\\/]+/);
  if (segments.some((segment) => segment === '.' || segment === '..' || segment.startsWith('.'))) return sendJson(response, 404, { error: 'Страница не найдена.' });
  const isPublicFile = relative === 'index.html' || relative === 'cart.html' || relative.startsWith('assets/');
  if (!isPublicFile) return sendJson(response, 404, { error: 'Страница не найдена.' });
  const filePath = path.resolve(ROOT, relative);
  if (filePath !== ROOT && !filePath.startsWith(`${ROOT}${path.sep}`)) return sendJson(response, 403, { error: 'Доступ запрещён.' });
  fs.stat(filePath, (statError, stats) => {
    if (statError || !stats.isFile()) return sendJson(response, 404, { error: 'Страница не найдена.' });
    const mime = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp' }[path.extname(filePath).toLowerCase()] || 'application/octet-stream';
    response.writeHead(200, { 'Content-Type': mime, 'X-Content-Type-Options': 'nosniff' });
    fs.createReadStream(filePath).pipe(response);
  });
}

async function handle(request, response) {
  try {
    const host = request.headers.host || 'localhost';
    const url = new URL(request.url, `http://${host}`);
    if (request.method === 'GET' && url.pathname === '/auth/google') return startGoogle(request, response);
    if (request.method === 'GET' && url.pathname === '/auth/google/callback') return await googleCallback(request, response, url);
    if (request.method === 'POST' && url.pathname === '/auth/email/request') return await requestMagicLink(request, response);
    if (request.method === 'GET' && url.pathname === '/auth/email/verify') return verifyMagicLink(request, response, url);
    if (request.method === 'POST' && url.pathname === '/api/orders') return await submitOrder(request, response);
    if (request.method === 'GET') return serveStatic(request, response, url);
    return sendJson(response, 405, { error: 'Метод не поддерживается.' }, { Allow: 'GET, POST' });
  } catch (error) {
    console.error('[server] request failed:', error);
    sendJson(response, error.statusCode || 500, { error: error.statusCode ? error.message : 'Внутренняя ошибка сервера.' });
  }
}

if (require.main === module) {
  const server = http.createServer((request, response) => {
    Promise.resolve(handle(request, response)).catch((error) => {
      console.error('[server] unhandled request failure:', error);
      if (!response.headersSent) sendJson(response, 500, { error: 'Внутренняя ошибка сервера.' });
      else response.destroy();
    });
  });
  server.listen(PORT, () => console.log(`OneCof3 server listening on http://localhost:${PORT}`));
}

module.exports = {
  validateEmail,
  createSignedSession,
  verifySignedSession,
  validateOrder,
  clientIp,
  handle,
  isRateLimited,
  requestWindows,
  MAX_REQUEST_WINDOWS,
  TRUSTED_CATALOG,
  SHEETS_SCOPE,
  OWNER_IDENTITY_SCOPES,
  sanitizeSheetValue,
  buildOrderSheetRow,
  isSheetsConfigured,
  isSheetsWebhookConfigured,
  appendOrderToSheets,
  appendOrderToSheetsWebhook
};
