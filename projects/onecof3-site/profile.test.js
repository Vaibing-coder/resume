'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const html = fs.readFileSync('index.html', 'utf8');

assert.match(html, /id="profile-details"/);
assert.match(html, /id="profile-name"/);
assert.match(html, /data-profile-preference="drink"/);
assert.match(html, /data-profile-preference="fulfillment"/);
assert.match(html, /История заказов пока недоступна/);
assert.match(html, /localStorage\.setItem\(PROFILE_STORAGE_KEY/);
assert.match(html, /Кофе в ритме<br>города/);
assert.match(html, /Проверенных отзывов пока нет/);
assert.match(html, /Частые<br>вопросы/);
assert.match(html, /data-support-question/);
assert.match(html, /data-local-content/);

const oauthFunction = html.match(/function canonicalAuthRedirect\(location\) \{[\s\S]*?\n    \}/);
assert.ok(oauthFunction, 'OAuth redirect must use a canonical path helper');
const oauthContext = { URL };
vm.runInNewContext(`this.canonicalAuthRedirect = ${oauthFunction[0].replace(/^function canonicalAuthRedirect/, 'function')};`, oauthContext);
assert.equal(oauthContext.canonicalAuthRedirect({ origin: 'https://example.com', pathname: '/coffee/index.html' }), 'https://example.com/coffee/');
assert.equal(oauthContext.canonicalAuthRedirect({ origin: 'https://example.com', pathname: '/coffee/' }), 'https://example.com/coffee/');

console.log('profile surface checks passed');
