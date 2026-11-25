/**
 * SPDX-License-Identifier: AGPL-3.0-only
 * SPDX-FileCopyrightText: 2026 Univention GmbH
 */

const SESSION_ID_PATTERN = /^[A-Za-z0-9_-]+$/;
const BASE64_PATTERN = /^[A-Za-z0-9+/]+=*$/;

/**
 * Extract the Keycloak session ID (matching `details.code_id` in login events)
 * from an `AUTH_SESSION_ID` or `AUTH_SESSION_ID_LEGACY` cookie value.
 *
 * Since Keycloak 26 the `AUTH_SESSION_ID` cookie is the Base64 encoding of
 * `<session ID>.<signature>`. Older Keycloak versions use `<session ID>.<route>`
 * (or a plain `<session ID>`).
 *
 * @param {string | undefined | null} cookieValue
 * @returns {string}
 */
const extractSessionId = (cookieValue) => {
  if (!cookieValue) {
    return "";
  }

  const firstPart = cookieValue.split(".")[0];
  if (!firstPart) {
    return "";
  }

  const normalized = firstPart.replace(/-/g, "+").replace(/_/g, "/");
  if (normalized.length % 4 !== 1 && BASE64_PATTERN.test(normalized)) {
    const padded = normalized + "=".repeat((4 - (normalized.length % 4)) % 4);
    const decodedBuf = Buffer.from(padded, "base64");
    if (
      decodedBuf.toString("base64") === padded &&
      decodedBuf.every((byte) => byte >= 0x20 && byte <= 0x7e)
    ) {
      const decoded = decodedBuf.toString("ascii");
      const dotIndex = decoded.indexOf(".");
      if (dotIndex > 0 && dotIndex < decoded.length - 1) {
        const sessionId = decoded.slice(0, dotIndex);
        if (SESSION_ID_PATTERN.test(sessionId)) {
          return sessionId;
        }
      }
    }
  }

  return firstPart;
};

/**
 * Keycloak session ID of the request, from its `AUTH_SESSION_ID` cookie.
 *
 * @param {import("express").Request} req
 * @returns {string}
 */
const sessionIdFromRequest = (req) =>
  extractSessionId(
    req.cookies.AUTH_SESSION_ID ?? req.cookies.AUTH_SESSION_ID_LEGACY,
  );

module.exports = { extractSessionId, sessionIdFromRequest };
