# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Univention GmbH

from datetime import datetime, timedelta

import database
import pytest
from models.action import Action
from modules import action_maker
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from utils import classifiers

IP = "192.0.2.10"
OTHER_IP = "192.0.2.20"
SESSION_ID = "Ng0vvleUyCVlgZFZbZQBaZNg"
OTHER_SESSION_ID = "4f6b1c2e0d1a4b8e9a516f0e"


def failed_login(ip=IP, code_id=SESSION_ID):
    return {"type": "LOGIN_ERROR", "ipAddress": ip, "details": {"code_id": code_id}}


@pytest.fixture
def db(monkeypatch):
    engine = create_engine("sqlite://")
    database.Base.metadata.create_all(engine, tables=[Action.__table__])
    db_session = sessionmaker(bind=engine)()
    monkeypatch.setattr(action_maker, "session", db_session)
    yield db_session
    db_session.close()


@pytest.fixture
def maker(monkeypatch):
    monkeypatch.setenv("FAILED_ATTEMPTS_FOR_CAPTCHA_TRIGGER", "3")
    monkeypatch.setenv("FAILED_ATTEMPTS_FOR_DEVICE_BLOCK", "5")
    monkeypatch.setenv("FAILED_ATTEMPTS_FOR_IP_BLOCK", "7")
    monkeypatch.setenv("CAPTCHA_PROTECTION_ENABLE", "True")
    monkeypatch.setenv("DEVICE_PROTECTION_ENABLE", "True")
    monkeypatch.setenv("IP_PROTECTION_ENABLE", "True")

    def make(**env):
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        return action_maker.ActionMaker()
    return make


def actions(db):
    return sorted(
        ((a.action, a.ip_address, a.keycloak_device_id)
         for a in db.query(Action).all()),
        key=lambda a: tuple(value or "" for value in a),
    )


def test_aggregate_on_code_id_skips_events_without_code_id():
    events = [failed_login(), failed_login(ip=OTHER_IP),
              failed_login(code_id=OTHER_SESSION_ID), {"ipAddress": IP, "details": {}}]
    aggregated = classifiers.aggregate_on_code_id(events)
    assert {k: len(v) for k, v in aggregated.items()} == {
        SESSION_ID: 2, OTHER_SESSION_ID: 1}


def test_aggregate_on_ip_skips_events_without_details():
    events = [failed_login(), failed_login(code_id=OTHER_SESSION_ID),
              failed_login(ip=OTHER_IP), {"ipAddress": IP}]
    aggregated = classifiers.aggregate_on_ip(events)
    assert {k: len(v) for k, v in aggregated.items()} == {IP: 2, OTHER_IP: 1}


def test_below_thresholds_takes_no_action(db, maker):
    maker().take_actions([failed_login()] * 2)
    assert actions(db) == []


def test_captcha_for_ip_and_device(db, maker):
    maker().take_actions([failed_login()] * 3)
    assert actions(db) == [
        ("captcha", None, SESSION_ID),
        ("captcha", IP, None),
    ]


def test_captcha_disabled(db, maker):
    maker(CAPTCHA_PROTECTION_ENABLE="False").take_actions([failed_login()] * 3)
    assert actions(db) == []


def test_device_block_replaces_captcha(db, maker):
    m = maker()
    m.take_actions([failed_login()] * 3)
    m.take_actions([failed_login()] * 5)
    assert actions(db) == [
        ("captcha", IP, None),
        ("device", None, SESSION_ID),
    ]


def test_device_block_is_issued_once(db, maker):
    m = maker()
    m.take_actions([failed_login()] * 5)
    m.take_actions([failed_login()] * 6)
    assert actions(db) == [
        ("captcha", IP, None),
        ("device", None, SESSION_ID),
    ]


def test_device_block_disabled(db, maker):
    maker(DEVICE_PROTECTION_ENABLE="False").take_actions(
        [failed_login()] * 5)
    assert actions(db) == [("captcha", IP, None)]


def test_ip_block_across_devices_skips_device_actions(db, maker):
    events = [failed_login()] * 5 + \
        [failed_login(code_id=OTHER_SESSION_ID)] * 3
    maker().take_actions(events)
    assert actions(db) == [("ip", IP, None)]


def test_ip_block_replaces_ip_captcha(db, maker):
    m = maker()
    m.take_actions([failed_login()] * 3)
    m.take_actions([failed_login()] * 7)
    assert actions(db) == [
        ("captcha", None, SESSION_ID),
        ("ip", IP, None),
    ]


def test_ip_block_disabled(db, maker):
    maker(IP_PROTECTION_ENABLE="False").take_actions([failed_login()] * 7)
    assert actions(db) == [("device", None, SESSION_ID)]


def test_actions_expire(db, maker):
    m = maker(AUTO_EXPIRE_RULE_IN_MINS="1")
    m.take_actions([failed_login()] * 7)
    expiration = db.query(Action).one().expiration
    assert timedelta(seconds=50) < expiration - \
        datetime.now() <= timedelta(minutes=1)

    db.add(Action("device", datetime.now() - timedelta(seconds=1),
                  keycloak_device_id=OTHER_SESSION_ID))
    db.commit()
    assert m.remove_expired_actions() == 1
    assert actions(db) == [("ip", IP, None)]
