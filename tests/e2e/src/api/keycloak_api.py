# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2023-2026 Univention GmbH

import requests

REQUEST_TIMEOUT = 30


class KeycloakAPI:

    def __init__(self, base_url, realm, client_id="e2e-tests", ip=None):
        self.base_url = base_url
        self.realm = realm
        self.form = {
            "grant_type": "password",
            "client_id": client_id,
        }
        self.headers = {"X-Forwarded-For": ip} if ip else {}

    def get_oidc_token(self, username, password):
        return requests.post(
            f'{self.base_url}/realms/{self.realm}/protocol/openid-connect/token',
            data={"username": username, "password": password, **self.form},
            headers=self.headers,
            timeout=REQUEST_TIMEOUT,
        )
