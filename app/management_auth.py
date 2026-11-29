#!/usr/bin/env python3
"""
Management Authentication Module

Handles local enrollment, account recovery, TOTP and management sessions.

@package KPTV_Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2026
"""

# setup the imports
import hashlib
import hmac
import secrets
import sqlite3
import sys
import time
from getpass import getpass

import pyotp

from app.management_store import ManagementStore


def digest(value: str) -> str:

    """Hash an opaque management token before storing it."""

    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password: str, salt: str | None = None) -> str:

    """Derive a salted password hash with OpenSSL scrypt."""

    salt = salt or secrets.token_hex(16)
    value = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt),
                           n=2**17, r=8, p=1, maxmem=256 * 1024**2)
    return f"{salt}:{value.hex()}"


def password_valid(password: str) -> bool:

    """Check the enrollment and password change bounds."""

    return 12 <= len(password) <= 256


def check_password(password: str, stored: str) -> bool:

    """Verify the password against the existing salted hash."""

    return len(password) <= 256 and hmac.compare_digest(
        password_hash(password, stored.split(":", 1)[0]), stored)


def totp_step(secret: str, code: str, last_step: int) -> int | None:

    """Return an accepted TOTP time step only once."""

    if len(code) != 6 or not code.isascii() or not code.isdecimal():
        return None

    # tolerate one step of clock drift without permitting reuse
    totp = pyotp.TOTP(secret)
    current_step = int(time.time()) // totp.interval
    for step in (current_step, current_step - 1, current_step + 1):
        if step > last_step and hmac.compare_digest(totp.generate_otp(step), code):
            return step
    return None


def allow_attempt(connection: sqlite3.Connection, now: int) -> bool:

    """Bound management credential attempts across workers and restarts."""

    row = connection.execute("SELECT attempts, resets FROM login_limit WHERE id = 1").fetchone()
    attempts, resets = (row["attempts"], row["resets"]) if row else (0, 0)
    if resets <= now:
        attempts, resets = 0, now + 60
    if attempts >= 5:
        return False
    connection.execute("INSERT OR REPLACE INTO login_limit VALUES (1, ?, ?)",
                       (attempts + 1, resets))
    return True


def run_admin_command(store: ManagementStore, command: str) -> None:

    """Issue a setup token or reset the enrolled administrator password locally."""

    if command == "setup-token":
        # rotate any prior invitation and keep the TOTP seed in private storage
        token = secrets.token_urlsafe(32)
        with store.transaction() as connection:
            if connection.execute("SELECT 1 FROM administrator").fetchone():
                raise ValueError("An administrator already exists")
            connection.execute("INSERT OR REPLACE INTO enrollment VALUES (1, ?, ?, ?)",
                               (digest(token), pyotp.random_base32(), int(time.time()) + 900))
        print(token)
        return

    # prevent getpass from falling back to echoed input
    if not sys.stdin.isatty():
        raise ValueError("Recovery requires an interactive terminal")
    if command == "reset-totp":
        reset_totp(store)
        return

    # require an interactive password prompt and keep TOTP enabled
    password = getpass("New administrator password: ")
    if not password_valid(password) or password != getpass("Confirm password: "):
        raise ValueError("Passwords must match and contain 12 to 256 characters")
    hashed = password_hash(password)
    with store.transaction() as connection:
        if not connection.execute("UPDATE administrator SET password = ?", (hashed,)).rowcount:
            raise ValueError("No administrator has enrolled")
        connection.execute("DELETE FROM sessions")
        connection.execute("DELETE FROM login_limit")


def reset_totp(store: ManagementStore) -> None:

    """Replace a lost authenticator locally after verifying the administrator password."""

    with store.transaction(write=False) as connection:
        admin = connection.execute("SELECT * FROM administrator").fetchone()
    if admin is None:
        raise ValueError("No administrator has enrolled")
    if not check_password(getpass("Current administrator password: "), admin["password"]):
        raise ValueError("Incorrect administrator password")

    # display the new seed only in the local interactive terminal
    secret = pyotp.random_base32()
    print(f"New authenticator setup key: {secret}")
    step = totp_step(secret, getpass("Code from the new authenticator: "), -1)
    if step is None:
        raise ValueError("Authenticator could not be verified")
    with store.transaction() as connection:
        updated = connection.execute(
            "UPDATE administrator SET totp = ?, last_step = ? WHERE password = ? AND totp = ?",
            (secret, step, admin["password"], admin["totp"]),
        )
        if not updated.rowcount:
            raise ValueError("Administrator details changed during recovery")
        connection.execute("DELETE FROM sessions")
        connection.execute("DELETE FROM login_limit")
