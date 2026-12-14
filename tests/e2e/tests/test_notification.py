# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Univention GmbH

# Browser fingerprints are stable, so a user that logged in with the same browser in
# other tests would not get a notification. This user from keycloak/test/realm-test.json
# only logs in here. For the same reason the test fails when run twice on one database.
USERNAME = "mmustermann"
EMAIL = "max.mustermann@example.org"


def test_new_device_login_notification(navigate_to_login_page_chromium_ip_3, login_page,
                                       mailpit, password):
    mailpit.delete(f"to:{EMAIL}")
    page = navigate_to_login_page_chromium_ip_3
    chromium_login_page = login_page(page)
    chromium_login_page.login(USERNAME, password)
    chromium_login_page.check_logged_in()
    fingerprint = next(c["value"] for c in page.context.cookies()
                       if c["name"] == "DEVICE_FINGERPRINT")

    (message,) = mailpit.wait_for_messages(f"to:{EMAIL}")
    assert message["Subject"] == "Recent sign-in to a Nubus account on id.example.org"
    body = message["Text"].replace("\r\n", "\n")
    assert "  Account:   Max Mustermann\n" in body
    assert f"  E-mail:    {EMAIL}\n" in body
    assert "  Instance:  id.example.org\n" in body
    assert f"  Device ID:  {fingerprint}\n" in body
    # Keycloak 26 encodes the AUTH_SESSION_ID cookie, the mail shows the decoded session ID
    assert f"  Session ID: {chromium_login_page.session_id()}\n" in body
    assert USERNAME not in body

    # Without the SSO cookies the same device logs in again, without a new mail
    page.context.clear_cookies(name="KEYCLOAK_IDENTITY")
    page.context.clear_cookies(name="KEYCLOAK_SESSION")
    chromium_login_page.navigate()
    chromium_login_page.login(USERNAME, password)
    chromium_login_page.check_logged_in()
    assert len(mailpit.wait_for_messages(
        f"to:{EMAIL}", count=2, timeout=5)) == 1
