#!/usr/bin/env python3
"""
Episode Storage Module

Persists upstream episode mappings across application restarts.

@package KPTV Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2026
"""

# setup the imports
import os
import sqlite3
from pathlib import Path
from contextlib import closing
from typing import Optional


class EpisodeStore:

    """Manage persistent provider episode mappings."""

    def __init__(self):

        # setup the private database location
        directory = Path(os.environ.get("KPTV_DATA_DIR", "data"))
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)

        self.path = directory / "episodes.sqlite3"

        # create the database with private permissions
        flags = os.O_CREAT | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)

        with os.fdopen(os.open(self.path, flags, 0o600), "wb"):
            pass

        # initialize the database schema
        with closing(sqlite3.connect(self.path, timeout=5)) as connection:
            with connection:
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS episodes (
                        id TEXT PRIMARY KEY,
                        source_id TEXT NOT NULL,
                        series_id TEXT NOT NULL,
                        episode_id TEXT NOT NULL,
                        extension TEXT NOT NULL
                    )
                """)

    def save(self, episodes: list) -> None:

        """Persist episode mappings in a single transaction."""

        with closing(sqlite3.connect(self.path, timeout=5)) as connection:
            with connection:
                connection.executemany("""
                    INSERT INTO episodes (
                        id, source_id, series_id, episode_id, extension
                    )
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        source_id = excluded.source_id,
                        series_id = excluded.series_id,
                        episode_id = excluded.episode_id,
                        extension = excluded.extension
                """, episodes)

    def get(self, episode_id: str) -> Optional[dict]:

        """Retrieve an upstream episode mapping."""

        with closing(sqlite3.connect(self.path, timeout=5)) as connection:

            # return named columns
            connection.row_factory = sqlite3.Row

            row = connection.execute("""
                SELECT source_id, series_id, episode_id, extension
                FROM episodes
                WHERE id = ?
            """, (episode_id,)).fetchone()

            return dict(row) if row else None
        