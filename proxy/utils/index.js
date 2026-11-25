/**
 * SPDX-License-Identifier: AGPL-3.0-only
 * SPDX-FileCopyrightText: 2020-2023 Univention GmbH
 */

const { logger } = require("./logger");
const { injectFingerprintJS, injectGoogleCaptcha } = require("./injectors");
const { googleCaptchaCheck } = require("./captchaCheck");
const { extractSessionId, sessionIdFromRequest } = require("./authSession");

module.exports = {
  logger,
  injectFingerprintJS,
  injectGoogleCaptcha,
  googleCaptchaCheck,
  extractSessionId,
  sessionIdFromRequest,
};
