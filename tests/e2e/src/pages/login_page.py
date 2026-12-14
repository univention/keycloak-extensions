# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2023-2026 Univention GmbH

import re
from urllib.parse import parse_qs, urlencode, urlparse

from pages.base import BasePage, expect


class LoginPage(BasePage):
    """Login form of the `e2e-tests` client, a successful login redirects to the realm with a code"""

    def __init__(self, page, base_url, realm):
        super().__init__(page)
        self.url = f"{base_url.rstrip('/')}/realms/{realm}"
        self.username_input = self.page.locator("#username")
        self.password_input = self.page.locator("#password")
        self.invalid_login_message = self.page.get_by_text(
            "Invalid username or password.")

    def navigate(self):
        params = urlencode({"client_id": "e2e-tests", "response_type": "code",
                            "scope": "openid", "redirect_uri": self.url})
        self.page.goto(f"{self.url}/protocol/openid-connect/auth?{params}")

    def check_its_there(self):
        expect(self.username_input).to_be_visible()

    def login(self, username, password):
        self.username_input.fill(username)
        self.password_input.fill(password)
        self.page.locator("#kc-login").click()

    def check_logged_in(self):
        expect(self.page).to_have_url(re.compile(r"[?&]code="))

    def session_id(self):
        return parse_qs(urlparse(self.page.url).query)["session_state"][0]
