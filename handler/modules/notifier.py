# Like what you see? Join us!
# https://www.univention.com/about-us/careers/vacancies/
#
# Copyright 2020-2024 Univention GmbH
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

import base64
import binascii
import logging
import os
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from database import session
from keycloak.exceptions import KeycloakGetError
from models.device import Device
from modules import mail

SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def session_id_from_device_id(device_id: str) -> str:
    """
    Return the Keycloak session ID for the stored device ID.

    Since Keycloak 26 the AUTH_SESSION_ID cookie is the Base64 encoding of
    `<session ID>.<signature>`. The proxy decodes it before storing it, but
    rows written by older proxy versions may still hold the encoded value.
    The session ID is what administrators find as `sessionId` in the Keycloak
    login events. Values in any other format are returned unchanged.
    """
    try:
        padded = device_id.translate(str.maketrans("-_", "+/"))
        padded += "=" * (-len(padded) % 4)
        decoded = base64.b64decode(padded, validate=True).decode("ascii")
    except (binascii.Error, ValueError):
        return device_id
    session_id, separator, signature = decoded.partition(".")
    if separator and signature and SESSION_ID_PATTERN.match(session_id):
        return session_id
    return device_id


class Notifier:

    def __init__(self, keycloak):
        self.keycloak = keycloak

        # Configure logging
        log_level = os.environ.get("LOG_LEVEL", "INFO")
        logging.basicConfig(
            format="%(asctime)s %(levelname)s %(message)s",
            datefmt="%d/%m/%Y %I:%M:%S",
            level=log_level,
        )
        self.logger = logging.getLogger(__name__)
        self.enabled = (
            os.environ.get(
                "NEW_DEVICE_LOGIN_NOTIFICATION_ENABLE", "true").lower()
            == "true"
        )

        # Get timezone from environment variable
        email_timezone = os.environ.get("EMAIL_TIMEZONE", "UTC")
        try:
            self.timezone = ZoneInfo(email_timezone)
            self.timezone_name = email_timezone
        except ZoneInfoNotFoundError:
            self.logger.warning(
                f"Unknown timezone '{email_timezone}'. Falling back to UTC."
            )
            self.timezone = ZoneInfo("UTC")
            self.timezone_name = "UTC"

        self.subject_template = os.environ.get("NEW_DEVICE_LOGIN_SUBJECT")
        self.fqdn = mail.get_instance_fqdn()
        self.sender = None
        if self.enabled:
            if not self.fqdn:
                self.logger.warning(
                    "INSTANCE_FQDN is not set, the New Device Login email will not name the instance.")
            self.sender = mail.SMTPSender()

    def notify_user(self, user_id: str, details: dict):
        user = self.keycloak.get_user(user_id)
        user_email = user.get("email")
        self.logger.info(
            "Notifying user %s about login at %s with device ID %s and session ID %s",
            user_id,
            details["time"],
            details["device_id"],
            details["session_id"],
        )
        if not user_email:
            self.logger.warning(
                "User %s does not have an email address!", user_id)
            return
        full_name = " ".join(
            part.strip()
            for part in (user.get("firstName") or "", user.get("lastName") or "")
            if part.strip()
        )
        message = mail.build_new_device_login_message(
            user_email,
            {**details, "full_name": full_name},
            self.fqdn,
            self.subject_template,
        )
        self.sender.send(message)

    def notify_new_logins(self):
        if not self.enabled:
            return
        new_logins = session.query(Device).filter(
            Device.is_notified == False).all()
        self.logger.debug(
            "Found %d logins that have no notifications yet", len(new_logins)
        )

        for new_login in new_logins:
            try:
                # Format time with timezone info
                created_at = new_login.created_at
                if hasattr(created_at, 'astimezone'):
                    # Use the timezone and timezone_name set in the constructor
                    localized_time = created_at.astimezone(self.timezone)
                    created_at = f"{localized_time.strftime('%Y-%m-%d %H:%M:%S')} ({self.timezone_name})"
                else:
                    created_at = str(created_at)
                self.notify_user(
                    new_login.user_id,
                    {
                        "time": created_at,
                        "device_id": new_login.fingerprint_device_id,
                        "session_id": session_id_from_device_id(
                            new_login.keycloak_device_id),
                    },
                )
                self.logger.debug(
                    "Marking user as notified of new device login")
                new_login.is_notified = True
            except KeycloakGetError as e:
                self.logger.warning(
                    "Could not notify user %s about new login. Probably the user has no email.",
                    new_login.user_id,
                )
                self.logger.debug(e)
                # NOTE: we cannot notify users with no email address
                new_login.is_notified = True
            except Exception:
                # Don't let one login stop the handler, it would fail again on every restart
                self.logger.exception(
                    "Could not notify user %s about new login", new_login.user_id)
                new_login.is_notified = True

        session.commit()
