# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2020-2023 Univention GmbH

import os
import urllib.parse

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

POSTGRES_USER = urllib.parse.quote_plus(
    str(os.environ.get("POSTGRES_USER")))
POSTGRES_PASSWORD = urllib.parse.quote_plus(
    str(os.environ.get("POSTGRES_PASSWORD")))
POSTGRES_DATABASE_NAME = os.environ.get("POSTGRES_DATABASE_NAME")
POSTGRES_HOST = os.environ.get("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.environ.get("POSTGRES_PORT", 5432)

engine = create_engine(
    f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DATABASE_NAME}")
Session = sessionmaker(bind=engine)
session = Session()

Base = declarative_base()
