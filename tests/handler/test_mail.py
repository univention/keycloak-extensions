# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Univention GmbH

from unittest.mock import call, patch

import pytest
from modules import mail

FQDN = "id.example.org"
RECEIVER = "jane.doe@example.org"
DETAILS = {
    "full_name": "Jörg Müller",
    "time": "2024-05-20 12:00:00 (UTC)",
    "device_id": "f1n63rpr1n7",
    "session_id": "Ng0vvleUyCVlgZFZbZQBaZNg",
}


def build(details=DETAILS, fqdn=FQDN, subject=None):
    return mail.build_new_device_login_message(RECEIVER, details, fqdn, subject)


def test_message():
    message = build()
    body = message.get_content()
    assert message["To"] == RECEIVER
    assert message["Subject"] == "Recent sign-in to a Nubus account on id.example.org"
    assert message.get_content_charset() == "utf-8"
    assert "  Account:   Jörg Müller\n" in body
    assert "  E-mail:    jane.doe@example.org\n" in body
    assert "  Instance:  id.example.org\n" in body
    assert "  Time:      2024-05-20 12:00:00 (UTC)\n" in body
    assert "This message was sent automatically by Nubus at id.example.org." in body
    assert body.rstrip().endswith(
        "  Device ID:  f1n63rpr1n7\n  Session ID: Ng0vvleUyCVlgZFZbZQBaZNg")


def test_body_leaves_out_empty_values():
    body = build({**DETAILS, "full_name": ""}, fqdn="").get_content()
    assert "Account:" not in body
    assert "Instance:" not in body
    assert "  E-mail:    jane.doe@example.org\n" in body
    assert "This message was sent automatically by Nubus.\n" in body


@pytest.mark.parametrize("subject,expected", [
    (None, "Recent sign-in to a Nubus account on id.example.org"),
    ("", "Recent sign-in to a Nubus account on id.example.org"),
    ("New device login", "New device login"),
    ("[{fqdn}] New sign-in", "[id.example.org] New sign-in"),
    ("Sign-in {unknown} {", "Sign-in {unknown} {"),
    ("Sign-in {0} {fqdn.foo}", "Sign-in {0} {fqdn.foo}"),
    ("{{Nubus}} sign-in on {fqdn}", "{{Nubus}} sign-in on id.example.org"),
])
def test_custom_subject(subject, expected):
    assert build(subject=subject)["Subject"] == expected


@pytest.mark.parametrize("value,expected", [
    ("  id.example.org ", "id.example.org"),
    ("", ""),
])
def test_get_instance_fqdn(monkeypatch, value, expected):
    monkeypatch.setenv("INSTANCE_FQDN", value)
    assert mail.get_instance_fqdn() == expected


@pytest.mark.parametrize("env,smtp_class,starttls,login", [
    ({}, "SMTP", True, True),
    ({"SMTP_AUTH_ENABLED": "false", "SMTP_STARTTLS_ENABLED": "false"},
     "SMTP", False, False),
    ({"SMTP_SSL_ENABLED": "true"}, "SMTP_SSL", False, True),
])
def test_sender(monkeypatch, env, smtp_class, starttls, login):
    monkeypatch.setenv("SMTP_HOST", "mail.example.org")
    monkeypatch.setenv("SMTP_PORT", "2525")
    monkeypatch.setenv("MAIL_FROM", "Nubus <no-reply@example.org>")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    message = build()

    with patch(f"modules.mail.smtplib.{smtp_class}") as mock_smtp:
        mail.SMTPSender().send(message)

    mock_smtp.assert_called_once_with("mail.example.org", 2525)
    server = mock_smtp.return_value
    assert server.starttls.called == starttls
    expected_login = [call("test_user", "test_password")] if login else []
    assert server.login.call_args_list == expected_login
    assert server.sendmail.call_args.args[:2] == (
        "Nubus <no-reply@example.org>", RECEIVER)
    assert message["From"] == "Nubus <no-reply@example.org>"
    assert message["Date"]
    assert message["Message-ID"].endswith("@example.org>")
    assert not message["Message-ID"].endswith(">>")


@patch("modules.mail.smtplib.SMTP", side_effect=ConnectionRefusedError)
def test_sender_logs_connection_errors(mock_smtp, caplog):
    mail.SMTPSender().send(build())
    assert "refused" in caplog.text
