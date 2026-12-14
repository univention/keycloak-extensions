/**
 * SPDX-License-Identifier: AGPL-3.0-only
 * SPDX-FileCopyrightText: 2026 Univention GmbH
 */

const { describe, it } = require("node:test");
const assert = require("node:assert/strict");
const { injectFingerprintJS, injectGoogleCaptcha } = require("./injectors");

// Relevant parts of the login form in the UCS Keycloak theme
const LOGIN_PAGE = `<html><head><title>Login</title></head><body>
<form id="kc-form-login" onsubmit="login.disabled = true; return true;" method="post">
<div class="form-group login-pf-settings"></div>
</form></body></html>`;

describe("injectFingerprintJS", () => {
  it("loads FingerprintJS and sets the DEVICE_FINGERPRINT cookie", () => {
    const html = injectFingerprintJS(LOGIN_PAGE);
    assert.match(html, /import\('\/fingerprintjs\/v3\.js'\)/);
    assert.match(html, /document\.cookie = 'DEVICE_FINGERPRINT='/);
    assert.equal(html.match(/<\/head>/g).length, 1);
    assert.ok(html.indexOf("<script>") < html.indexOf("</head>"));
  });

  it("leaves pages without a head unchanged", () => {
    assert.equal(injectFingerprintJS("<p>no head</p>"), "<p>no head</p>");
  });
});

describe("injectGoogleCaptcha", () => {
  it("adds the reCAPTCHA script, widget and submit check", () => {
    const previous = process.env.CAPTCHA_SITE_KEY;
    process.env.CAPTCHA_SITE_KEY = "site-key";
    let html;
    try {
      html = injectGoogleCaptcha(LOGIN_PAGE);
    } finally {
      if (previous === undefined) {
        delete process.env.CAPTCHA_SITE_KEY;
      } else {
        process.env.CAPTCHA_SITE_KEY = previous;
      }
    }
    assert.match(html, /<script src="https:\/\/www\.google\.com\/recaptcha\/api\.js"/);
    assert.match(html, /<div class="g-recaptcha" data-sitekey="site-key"><\/div>/);
    assert.match(html, /grecaptcha\.getResponse\(\) === ''/);
    assert.doesNotMatch(html, /onsubmit="login\.disabled = true; return true;"/);
  });
});
