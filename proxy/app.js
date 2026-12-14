/**
 * SPDX-License-Identifier: AGPL-3.0-only
 * SPDX-FileCopyrightText: 2020-2023 Univention GmbH
 */

const express = require("express");
const cookieParser = require("cookie-parser");

const { proxy } = require("./routes");
const { logger } = require("./utils");

const app = express();
app.use(express.static("public"));
app.use(cookieParser());

/**
 * @name /
 * @desc
 * Proxy endpoint to handle all requests
 */
app.use("/", proxy);

app.listen(process.env.PORT, function () {
  const host = this.address().address;
  const port = this.address().port;
  logger.info(`Proxy running at http://${host}:${port}`);
});
