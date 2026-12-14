/**
 * SPDX-License-Identifier: AGPL-3.0-only
 * SPDX-FileCopyrightText: 2020-2023 Univention GmbH
 */

const { pool } = require("./db");

const getActionCountForIP = async (ip, action) => {
  const result = await pool.query(
    "SELECT * FROM actions WHERE ip_address = $1 AND action = $2 ORDER BY expiration ASC",
    [ip, action]
  );
  return result.rowCount;
};

const getActionCountForDevice = async (code_id, action) => {
  const result = await pool.query(
    "SELECT * FROM actions WHERE keycloak_device_id = $1 AND action = $2 ORDER BY expiration ASC",
    [code_id, action]
  );
  return result.rowCount;
};

module.exports = {
  getActionCountForIP,
  getActionCountForDevice,
};
