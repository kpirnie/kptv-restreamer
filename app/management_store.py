#!/usr/bin/env python3
"""
Management Storage Module

Persists the configuration and management credentials independently of streams.

@package KPTV_Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2026
"""

# setup the imports
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import yaml

from app.config import parse_config
from app.management_config import normalize
from app.models import AppConfig


class ManagementStore:

    """Manage the private SQLite database and first-run YAML import."""

    def __init__(self, directory: Path):

        # create the data directory with private permissions
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.directory = directory
        self.path = directory / "management.sqlite3"
        flags = os.O_CREAT | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(self.path, flags, 0o600), "wb"):
            pass

    @contextmanager
    def transaction(self, write: bool = True) -> Iterator[sqlite3.Connection]:

        """Serialize management changes across threads and processes."""

        # keep each connection scoped to one operation
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self, yaml_path: Path) -> AppConfig:

        """Create the schema and import existing YAML exactly once."""

        with self.transaction() as connection:
            # set up the entire schema and validate the import in one transaction
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                connection.execute("""
                    CREATE TABLE configuration (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        payload TEXT NOT NULL,
                        revision INTEGER NOT NULL DEFAULT 0
                    )
                """)
                connection.execute("""
                    CREATE TABLE administrator (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        username TEXT NOT NULL,
                        password TEXT NOT NULL,
                        totp TEXT NOT NULL,
                        last_step INTEGER NOT NULL
                    )
                """)
                connection.execute("""
                    CREATE TABLE sessions (
                        token_hash TEXT PRIMARY KEY,
                        csrf TEXT NOT NULL,
                        expires INTEGER NOT NULL
                    )
                """)
                connection.execute("""
                    CREATE TABLE login_limit (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        attempts INTEGER NOT NULL,
                        resets INTEGER NOT NULL
                    )
                """)
                connection.execute("""
                    CREATE TABLE enrollment (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        token_hash TEXT NOT NULL,
                        totp TEXT NOT NULL,
                        expires INTEGER NOT NULL
                    )
                """)
                raw = yaml_path.read_text(encoding="utf-8") if yaml_path.exists() else "{}"
                try:
                    data = yaml.safe_load(raw)
                    if not isinstance(data, dict):
                        raise ValueError("Expected a YAML mapping")
                    _, config = normalize(data, {})
                except (yaml.YAMLError, AttributeError, KeyError, TypeError, ValueError):
                    raise ValueError("Initial YAML configuration is invalid") from None
                connection.execute("INSERT INTO configuration (id, payload) VALUES (1, ?)", (raw,))
                connection.execute("PRAGMA user_version = 1")
                return config

            # refuse to open a database from an incompatible application version
            if version != 1:
                raise RuntimeError("Unsupported management database schema")

            row = connection.execute("SELECT payload FROM configuration WHERE id = 1").fetchone()
            return parse_config(yaml.safe_load(row["payload"]))
