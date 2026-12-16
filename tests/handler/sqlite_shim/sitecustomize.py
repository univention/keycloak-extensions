# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Univention GmbH

# Loaded through PYTHONPATH by test_start_path.py: database.py hard-codes PostgreSQL,
# and the sandbox and the CI unit-test job have none, so the handler gets SQLite instead.
import os

import sqlalchemy

_create_engine = sqlalchemy.create_engine


def create_engine(url, *args, **kwargs):
    with open(os.environ["SHIM_REQUESTED_URL_FILE"], "w") as f:
        f.write(str(url))
    return _create_engine(os.environ["SHIM_SQLITE_URL"], *args, **kwargs)


sqlalchemy.create_engine = create_engine
