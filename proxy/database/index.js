/**
 * SPDX-License-Identifier: AGPL-3.0-only
 * SPDX-FileCopyrightText: 2020-2023 Univention GmbH
 */

const { saveFingerprintToDeviceRelation } = require("./devices");
const { getActionCountForIP, getActionCountForDevice } = require("./actions");

module.exports = {
  saveFingerprintToDeviceRelation,
  getActionCountForIP,
  getActionCountForDevice,
};
