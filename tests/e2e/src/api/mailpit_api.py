# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Univention GmbH

import time

import requests


class MailpitAPI:
    """Client for the Mailpit API, see https://mailpit.axllent.org/docs/api-v1/"""

    def __init__(self, base_url):
        self.api = f"{base_url.rstrip('/')}/api/v1"

    def delete(self, query):
        requests.delete(f"{self.api}/search", params={"query": query},
                        timeout=10).raise_for_status()

    def wait_for_messages(self, query, count=1, timeout=30):
        """Wait until `count` messages match, return the full messages that match"""
        deadline = time.monotonic() + timeout
        while True:
            r = requests.get(f"{self.api}/search",
                             params={"query": query}, timeout=10)
            r.raise_for_status()
            found = r.json()["messages"]
            if len(found) >= count or time.monotonic() > deadline:
                return [requests.get(f"{self.api}/message/{m['ID']}", timeout=10).json()
                        for m in found]
            time.sleep(1)
