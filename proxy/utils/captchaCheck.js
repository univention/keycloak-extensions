/**
 * SPDX-License-Identifier: AGPL-3.0-only
 * SPDX-FileCopyrightText: 2020-2023 Univention GmbH
 */

const axios = require("axios");
const qs = require("qs");

const { logger } = require("./logger");

// Function to validate Google reCaptcha v2
const googleCaptchaCheck = async (challengeResult) => {
  if (
    challengeResult === undefined ||
    challengeResult === "" ||
    challengeResult === null
  ) {
    return false;
  }
  const response = await axios.post(
    "https://www.google.com/recaptcha/api/siteverify",
    qs.stringify({
      secret: process.env.CAPTCHA_SECRET_KEY,
      response: challengeResult
    }),
    {
      headers: {
        "Content-Type": "application/x-www-form-urlencoded"
      }
    }
  );
  logger.debug("Google reCaptcha response", response.data);
  return response.data.success;
};

module.exports = {
  googleCaptchaCheck
};
