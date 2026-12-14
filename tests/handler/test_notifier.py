# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2025 Univention GmbH

import base64
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from keycloak.exceptions import KeycloakGetError
from models.device import Device
from modules.notifier import Notifier, session_id_from_device_id

SESSION_ID = "Ng0vvleUyCVlgZFZbZQBaZNg"
KC26_COOKIE = base64.urlsafe_b64encode(
    f"{SESSION_ID}.signature".encode()).decode().rstrip("=")
USER = {"username": "jdoe", "firstName": "Jane",
        "lastName": "Doe", "email": "test@example.com"}


def make_device(user_id="user123", keycloak_device_id=KC26_COOKIE):
    device = Device(
        keycloak_device_id=keycloak_device_id,
        fingerprint_device_id="fingerprint123",
        user_id=user_id,
        is_notified=False,
    )
    device.created_at = datetime(2024, 5, 20, 12, 0, 0, tzinfo=timezone.utc)
    return device


@pytest.fixture
def keycloak_mock():
    mock = MagicMock()
    mock.get_user.return_value = USER
    return mock


@pytest.fixture
def notify(keycloak_mock):
    """Run the notifier on the given devices, return the sent messages"""
    with patch("modules.notifier.session") as mock_session, \
            patch("modules.notifier.mail.SMTPSender") as mock_sender_class:
        def run(*devices):
            mock_session.query.return_value.filter.return_value.all.return_value = list(
                devices)
            Notifier(keycloak_mock).notify_new_logins()
            return [c.args[0] for c in mock_sender_class.return_value.send.call_args_list]
        run.session = mock_session
        yield run


def test_notify_new_logins(notify):
    device = make_device()
    (message,) = notify(device)

    body = message.get_content()
    assert message["To"] == "test@example.com"
    assert message["Subject"] == "Recent sign-in to a Nubus account on id.example.org"
    assert "  Account:   Jane Doe\n" in body
    assert "Device ID:  fingerprint123\n" in body
    assert f"Session ID: {SESSION_ID}\n" in body
    assert "jdoe" not in message.as_string()
    assert device.is_notified is True
    notify.session.commit.assert_called_once()


@pytest.mark.parametrize("timezone,expected_time", [
    ("Europe/Berlin", "2024-05-20 14:00:00 (Europe/Berlin)"),
    ("Etc/GMT+2", "2024-05-20 10:00:00 (Etc/GMT+2)"),
    ("InvalidZone", "2024-05-20 12:00:00 (UTC)"),
])
def test_notify_new_logins_timezones(notify, monkeypatch, timezone, expected_time):
    monkeypatch.setenv("EMAIL_TIMEZONE", timezone)
    (message,) = notify(make_device())
    assert f"  Time:      {expected_time}\n" in message.get_content()


def test_notify_new_logins_disabled(notify, monkeypatch):
    monkeypatch.setenv("NEW_DEVICE_LOGIN_NOTIFICATION_ENABLE", "false")
    assert notify(make_device()) == []
    notify.session.query.assert_not_called()


@pytest.mark.parametrize("error", [KeycloakGetError("404"), RuntimeError("boom")])
def test_notify_new_logins_continues_after_error(notify, keycloak_mock, error):
    failing, other = make_device(), make_device(user_id="user456")
    keycloak_mock.get_user.side_effect = [error, USER]

    assert len(notify(failing, other)) == 1
    assert failing.is_notified is True
    assert other.is_notified is True


@pytest.mark.parametrize("user,account_line", [
    ({"firstName": "  Jane ", "lastName": " Doe"}, "  Account:   Jane Doe\n"),
    ({"lastName": "Doe"}, "  Account:   Doe\n"),
    ({}, None),
])
def test_full_name(notify, keycloak_mock, user, account_line):
    keycloak_mock.get_user.return_value = {
        "username": "jdoe", "email": "test@example.com", **user}
    (message,) = notify(make_device())

    body = message.get_content()
    if account_line:
        assert account_line in body
    else:
        assert "Account:" not in body
    assert "jdoe" not in message.as_string()


def test_user_without_email(notify, keycloak_mock):
    keycloak_mock.get_user.return_value = {"username": "jdoe"}
    device = make_device()
    assert notify(device) == []
    assert device.is_notified is True


@pytest.mark.parametrize("device_id,expected", [
    (KC26_COOKIE, SESSION_ID),
    (SESSION_ID, SESSION_ID),
    ("4f6b1c2e-0d1a-4b8e-9a51-6f0e1d2c3b4a",
     "4f6b1c2e-0d1a-4b8e-9a51-6f0e1d2c3b4a"),
    ("", ""),
])
def test_session_id_from_device_id(device_id, expected):
    assert session_id_from_device_id(device_id) == expected
