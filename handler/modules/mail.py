# Like what you see? Join us!
# https://www.univention.com/about-us/careers/vacancies/
#
# Copyright 2020-2023 Univention GmbH
#
# https://www.univention.de/
#
# All rights reserved.
#
# The source code of this program is made available
# under the terms of the GNU Affero General Public License version 3
# (GNU AGPL V3) as published by the Free Software Foundation.
#
# Binary versions of this program provided by Univention to you as
# well as other copyrighted, protected or trademarked materials like
# Logos, graphics, fonts, specific documentations and configurations,
# cryptographic keys etc. are subject to a license agreement between
# you and Univention and not subject to the GNU AGPL V3.
#
# In the case you use this program under the terms of the GNU AGPL V3,
# the program is provided in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public
# License with the Debian GNU/Linux or Univention distribution in file
# /usr/share/common-licenses/AGPL-3; if not, see
# <https://www.gnu.org/licenses/>.
#

import logging
import os
import smtplib
import socket
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

DEFAULT_SUBJECT = "Recent sign-in to a Nubus account on {fqdn}"

BODY_TEMPLATE = """Information about recent account activity

A sign-in to the following Nubus account was registered from a device or
browser that has not been used for this account before.

{account_details}

No action is required if this sign-in is known and expected.

If this sign-in is unknown, the password of the account should be changed
immediately and the administrator of this Nubus instance should be informed.

This message was sent automatically by Nubus{at_fqdn}.

--
Reference for administrators:
  Device ID:  {device_id}
  Session ID: {session_id}
"""

logger = logging.getLogger(__name__)


def get_instance_fqdn():
    """
    Public FQDN of the Nubus instance shown in the notification.
    """
    return os.environ.get("INSTANCE_FQDN", "").strip()


def render_subject(template, fqdn):
    """
    Substitute `{fqdn}` in the configured subject, everything else is kept as is.
    """
    return template.replace("{fqdn}", fqdn)


def render_body(receiver, details, fqdn):
    """
    Render the plain text body of the New Device Login notification.

    Lines without a value, like the account name of a user without first and
    last name, are left out.
    """
    account_details = "\n".join(
        f"  {label:<10} {value}"
        for label, value in (
            ("Account:", details.get("full_name")),
            ("E-mail:", receiver),
            ("Instance:", fqdn),
            ("Time:", details["time"]),
        )
        if value
    )
    return BODY_TEMPLATE.format(
        account_details=account_details,
        at_fqdn=f" at {fqdn}" if fqdn else "",
        device_id=details["device_id"],
        session_id=details["session_id"],
    )


def build_new_device_login_message(receiver, details, fqdn, subject_template=None):
    """
    Build the New Device Login notification for a user.

    :param receiver: email address of the user
    :param details: dict with the keys `full_name`, `time`, `device_id` and `session_id`
    :param fqdn: public FQDN of the instance
    :param subject_template: subject, `{fqdn}` is replaced with the instance FQDN
    """
    message = EmailMessage()
    message["To"] = receiver
    message["Subject"] = render_subject(
        subject_template or DEFAULT_SUBJECT, fqdn)
    message.set_content(render_body(receiver, details, fqdn))
    return message


class SMTPSender:
    """
    Send emails through the SMTP server configured in the environment.
    """

    def __init__(self):
        self.sender = os.environ.get("MAIL_FROM", None)
        self.smtp_user = os.environ.get("SMTP_USERNAME", None)
        self.smtp_pass = os.environ.get("SMTP_PASSWORD", None)
        self.smtp_auth_enabled = (
            os.environ.get("SMTP_AUTH_ENABLED", "true").lower() == "true"
        )
        assert self.sender is not None
        if self.smtp_auth_enabled:
            assert self.smtp_user is not None
            assert self.smtp_pass is not None
        self.smtp_host = os.environ.get("SMTP_HOST", None)
        self.smtp_port = int(os.environ.get("SMTP_PORT", 587))
        self.smtp_ssl = os.environ.get(
            "SMTP_SSL_ENABLED", "false").lower() == "true"
        self.smtp_starttls = (
            os.environ.get("SMTP_STARTTLS_ENABLED", "true").lower() == "true"
        )

    def send(self, message: EmailMessage):
        receiver = message["To"]
        if message["From"] is None:
            message["From"] = self.sender
        if message["Date"] is None:
            message["Date"] = formatdate(localtime=True)
        if message["Message-ID"] is None:
            sender_address = parseaddr(self.sender)[1]
            message["Message-ID"] = make_msgid(
                domain=sender_address.rpartition("@")[2] or None)
        logger.debug("Sending email to %s", receiver)
        context = ssl.create_default_context()

        try:
            if self.smtp_ssl:
                server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port)
            else:
                server = smtplib.SMTP(self.smtp_host, self.smtp_port)

            with server:
                server.ehlo()
                if self.smtp_starttls and not self.smtp_ssl:
                    server.starttls(context=context)
                    server.ehlo()
                if self.smtp_auth_enabled:
                    server.login(self.smtp_user, self.smtp_pass)
                server.sendmail(self.sender, receiver, message.as_string())
            logger.debug("Successfully sent email to %s", receiver)
        except ConnectionRefusedError:
            logger.error("Connection to mailserver %s refused", self.smtp_host)
        except socket.gaierror:
            logger.error(
                "Hostname resolution failed. Check SMTP host address.")
        except Exception as e:
            logger.error(
                "An unexpected error occurred while sending the email: %s", e
            )
