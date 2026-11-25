/**
 * SPDX-License-Identifier: AGPL-3.0-only
 * SPDX-FileCopyrightText: 2026 Univention GmbH
 */

const { describe, it } = require("node:test");
const assert = require("node:assert/strict");
const { extractSessionId, sessionIdFromRequest } = require("./authSession");

const SESSION_ID = "Ng0vvleUyCVlgZFZbZQBaZNg";
const KC26_COOKIE = Buffer.from(`${SESSION_ID}.signature`).toString("base64url");
const NO_DOT = Buffer.from("not-a-signed-session").toString("base64");
const NON_ASCII = Buffer.from([0x80, 0x2e, 0x61]).toString("base64");

describe("extractSessionId", () => {
  for (const [name, cookie, expected] of [
    ["Keycloak 26 cookie", KC26_COOKIE, SESSION_ID],
    ["Keycloak 26 cookie with route", `${KC26_COOKIE}.keycloak-0`, SESSION_ID],
    ["URL-safe Base64", Buffer.from("abc-123_XYZ.sig_part").toString("base64url"), "abc-123_XYZ"],
    ["Keycloak < 26 cookie with route", `${SESSION_ID}.node1`, SESSION_ID],
    ["plain session ID", "4f6b1c2e-0d1a-4b8e-9a51-6f0e1d2c3b4a", "4f6b1c2e-0d1a-4b8e-9a51-6f0e1d2c3b4a"],
    ["Base64 without signature", NO_DOT, NO_DOT],
    ["Base64 of non-ASCII bytes", NON_ASCII, NON_ASCII],
    ["undefined", undefined, ""],
    ["null", null, ""],
    ["empty", "", ""],
  ]) {
    it(name, () => assert.equal(extractSessionId(cookie), expected));
  }
});

describe("sessionIdFromRequest", () => {
  for (const [name, cookies, expected] of [
    ["prefers AUTH_SESSION_ID", { AUTH_SESSION_ID: KC26_COOKIE, AUTH_SESSION_ID_LEGACY: "legacy.node1" }, SESSION_ID],
    ["falls back to AUTH_SESSION_ID_LEGACY", { AUTH_SESSION_ID_LEGACY: "legacy.node1" }, "legacy"],
    ["no cookies", {}, ""],
  ]) {
    it(name, () => assert.equal(sessionIdFromRequest({ cookies }), expected));
  }
});
