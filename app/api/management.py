#!/usr/bin/env python3
"""
Management HTTP Application

Serves the administrator interface independently of streaming routes.

@package KPTV_Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2026
"""

# setup the imports
from copy import deepcopy
import asyncio
import hashlib
import hmac
import logging
import os
from dataclasses import asdict, replace
import secrets
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.config import parse_config
from app.core import StreamRestreamer
from app.models import AppConfig
from app.services import StreamFilter
from app.sources import M3USource, XtreamSource
from app.management_auth import (allow_attempt, check_password, digest, password_hash,
                                 password_valid, totp_step)
from app.management_config import normalize, web_url
from app.management_monitor import OperationalLogs, ProcessMetrics
from app.management_store import ManagementStore


COOKIE = "kptv_management"
SESSION_SECONDS = 8 * 60 * 60
ASSETS = Path(__file__).resolve().parents[1] / "management_ui"


class Credentials(BaseModel):

    """Bound input for management authentication requests."""

    username: str = Field(default="", max_length=64)
    password: str = Field(default="", max_length=256)
    code: str = Field(default="", max_length=6)
    skip_totp: bool = False
    token: str = Field(default="", max_length=128)
    new_password: str = Field(default="", max_length=256)


class ConfigurationChange(BaseModel):

    """Replace the current configuration using optimistic concurrency."""

    revision: int
    configuration: dict


def create_management_app(
    store: ManagementStore,
    restreamer: StreamRestreamer,
    logs: OperationalLogs,
    bind_overrides: tuple[str, ...] = (),
) -> FastAPI:

    """Create the management routes and serve the local UI assets."""

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    started = time.monotonic()
    source_action = asyncio.Lock()
    metrics = ProcessMetrics()

    # allow an explicit HTTPS origin for a proxy that preserves the public host
    proxy_origin = os.environ.get("KPTV_MANAGEMENT_ORIGIN", "")
    proxy_host = ""
    if proxy_origin:
        if not web_url(proxy_origin):
            raise ValueError("KPTV_MANAGEMENT_ORIGIN must be an HTTPS origin")
        parsed = urlsplit(proxy_origin)
        if (parsed.scheme != "https" or parsed.username is not None
                or proxy_origin != f"https://{parsed.netloc}"):
            raise ValueError("KPTV_MANAGEMENT_ORIGIN must be an HTTPS origin")
        proxy_host = parsed.netloc

    @app.middleware("http")
    async def protect_requests(request: Request, call_next) -> Response:

        # deny cross-origin reads even though the outer streaming app allows CORS
        origin = request.headers.get("origin")
        host = request.headers.get("host", "")
        expected = proxy_origin if proxy_host and host == proxy_host else f"{request.url.scheme}://{host}"
        request.state.secure_session = expected.startswith("https://")
        if origin is not None and origin != expected:
            return Response(status_code=403)
        if request.method not in {"GET", "HEAD"}:
            if origin != expected:
                return Response(status_code=403)
            if not request.headers.get("content-type", "").lower().startswith("application/json"):
                return Response(status_code=415)

        # keep session data and enrollment secrets out of browser caches
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: Exception) -> Response:

        # validation details can contain submitted credential material
        return Response('{"detail":"Invalid request fields"}', status_code=422,
                        media_type="application/json")

    def session(connection: sqlite3.Connection, request: Request, write: bool = False) -> sqlite3.Row:

        # look up the opaque browser token and verify writes against the session
        token_hash = digest(request.cookies.get(COOKIE, ""))
        row = connection.execute("SELECT * FROM sessions WHERE token_hash = ? AND expires > ?",
                                 (token_hash, int(time.time()))).fetchone()
        if row is None:
            raise HTTPException(401, "Sign in to continue")
        if write and not hmac.compare_digest(
                row["csrf"].encode(), request.headers.get("x-csrf-token", "").encode()):
            raise HTTPException(403, "Invalid session request")
        return row

    def issue_session(connection: sqlite3.Connection, request: Request, response: Response,
                      now: int) -> dict:

        # rotate the current browser session and discard expired rows
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        connection.execute("DELETE FROM sessions WHERE expires <= ? OR token_hash = ?",
                           (now, digest(request.cookies.get(COOKIE, ""))))
        connection.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                           (digest(token), csrf, now + SESSION_SECONDS))
        response.set_cookie(COOKIE, token, path=request.scope["root_path"] + "/",
                            max_age=SESSION_SECONDS, httponly=True, samesite="strict",
                            secure=request.state.secure_session)
        return {"csrf": csrf}

    @app.get("/")
    def index() -> FileResponse:

        return FileResponse(ASSETS / "index.html")

    @app.get("/api/session")
    def session_status(request: Request) -> dict:

        with store.transaction(write=False) as connection:
            admin = connection.execute("SELECT username FROM administrator").fetchone()
            if admin is None:
                return {"enrollment": True}
            try:
                row = session(connection, request)
            except HTTPException:
                return {"enrollment": False}
            return {"username": admin["username"], "csrf": row["csrf"]}

    @app.post("/api/enrollment")
    def enroll(data: Credentials, request: Request, response: Response) -> dict:

        # verify the local invitation before exposing any enrollment information
        now = int(time.time())
        with store.transaction() as connection:
            invitation = connection.execute("SELECT * FROM enrollment WHERE expires > ?",
                                            (now,)).fetchone()
            if invitation is None or not hmac.compare_digest(invitation["token_hash"], digest(data.token)):
                raise HTTPException(403, "Invalid or expired setup token")
            if not data.code and not data.skip_totp:
                return {"secret": invitation["totp"]}
            if not data.username.strip() or not password_valid(data.password):
                raise HTTPException(422, "Enter a username and a password of 12 to 256 characters")
            allowed = allow_attempt(connection, now)
            secret = "" if data.skip_totp else invitation["totp"]
            step = (-1 if not secret else totp_step(secret, data.code, -1)) if allowed else None
            if step is not None:
                connection.execute("INSERT INTO administrator VALUES (1, ?, ?, ?, ?)",
                                   (data.username.strip(), password_hash(data.password),
                                    secret, step))
                connection.execute("DELETE FROM enrollment")
                connection.execute("DELETE FROM login_limit")
                return issue_session(connection, request, response, now)
        raise HTTPException(401 if allowed else 429, "Enrollment could not be verified")

    @app.post("/api/login")
    def login(data: Credentials, request: Request, response: Response) -> dict:

        # commit the attempt even when credentials are incorrect
        now = int(time.time())
        with store.transaction() as connection:
            admin = connection.execute("SELECT * FROM administrator").fetchone()
            allowed = admin is not None and allow_attempt(connection, now)
            if allowed:
                verified = check_password(data.password, admin["password"])
                step = (totp_step(admin["totp"], data.code, admin["last_step"])
                        if admin["totp"] else -1)
                if verified and step is not None and hmac.compare_digest(
                        data.username.encode(), admin["username"].encode()):
                    connection.execute("UPDATE administrator SET last_step = ?", (step,))
                    connection.execute("DELETE FROM login_limit")
                    return issue_session(connection, request, response, now)
        raise HTTPException(401 if allowed else 429, "Sign-in could not be verified")

    @app.post("/api/logout")
    def logout(request: Request, response: Response) -> dict:

        with store.transaction() as connection:
            row = session(connection, request, write=True)
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (row["token_hash"],))
        response.delete_cookie(COOKIE, path=request.scope["root_path"] + "/",
                               secure=request.state.secure_session, httponly=True, samesite="strict")
        return {}

    @app.post("/api/account")
    def account(data: Credentials, request: Request, response: Response) -> dict:

        if not data.username.strip() or (data.new_password and not password_valid(data.new_password)):
            raise HTTPException(422, "Enter a username and check the new password length")
        now = int(time.time())
        with store.transaction(write=False) as connection:
            session(connection, request, write=True)
            admin = connection.execute("SELECT * FROM administrator").fetchone()
            allowed = allow_attempt(connection, now)
            if allowed:
                verified = check_password(data.password, admin["password"])
                step = (totp_step(admin["totp"], data.code, admin["last_step"])
                        if admin["totp"] else -1)
                if verified and step is not None:
                    hashed = password_hash(data.new_password) if data.new_password else admin["password"]
                    connection.execute("UPDATE administrator SET username = ?, password = ?, last_step = ?",
                                       (data.username.strip(), hashed, step))
                    connection.execute("DELETE FROM sessions")
                    connection.execute("DELETE FROM login_limit")
                    return issue_session(connection, request, response, now)
        raise HTTPException(401 if allowed else 429, "Account change could not be verified")

    @app.get("/api/dashboard")
    async def dashboard(request: Request) -> dict:

        with store.transaction(write=False) as connection:
            session(connection, request)
        counts = await restreamer.connection_manager.get_connection_info()
        service = restreamer.stream_service
        return {"clients": len(service.clients),
                "active_upstreams": sum(counts["source_connections"].values()),
                **metrics.sample(service.bytes_sent),
                "uptime_seconds": int(time.monotonic() - started),
                "sources": len(restreamer.aggregator.sources),
                "channels": len(restreamer.aggregator.get_grouped_streams()),
                **counts}

    @app.get("/api/clients")
    async def clients(request: Request) -> dict:

        with store.transaction(write=False) as connection:
            session(connection, request)
        now = time.monotonic()
        return {"clients": [{"id": key, "ip": client["ip"], "stream": client["stream"],
                             "seconds": int(now - client["start"])}
                            for key, client in restreamer.stream_service.clients.items()]}

    @app.delete("/api/clients/{client_id}")
    async def disconnect(client_id: str, request: Request) -> dict:

        with store.transaction(write=False) as connection:
            session(connection, request, write=True)
        client = restreamer.stream_service.clients.get(client_id)
        if client is None:
            raise HTTPException(404, "Client has already disconnected")
        client["stop"].set()
        try:
            await asyncio.wait_for(client["closed"].wait(), timeout=5)
        except TimeoutError:
            raise HTTPException(504, "Disconnect requested but the client is still closing") from None
        return {}

    @app.get("/api/logs")
    def operational_logs(request: Request, level: str = "") -> dict:

        with store.transaction(write=False) as connection:
            session(connection, request)
        return {"events": [event for event in logs.snapshot() if not level or event["level"] == level]}

    @app.get("/api/channels")
    async def channels(request: Request, search: str = "", source: str = "", category: str = "",
                       page: int = 1) -> dict:

        with store.transaction(write=False) as connection:
            session(connection, request)
        grouped = restreamer.aggregator.get_grouped_streams()
        categories, sources, results = set(), set(), []
        search = search.casefold()
        start, total = max(0, page - 1) * 50, 0
        for name, streams in grouped.items():
            display_category = dict.fromkeys((stream.source_id, stream.group or stream.category)
                                             for stream in streams)
            for stream_source, stream_category in display_category:
                categories.add(stream_category)
                sources.add(stream_source)
                if source and source != stream_source or category and category != stream_category:
                    continue
                if search not in name.casefold():
                    continue
                if start <= total < start + 50:
                    identity = repr((name, stream_source, stream_category)).encode()
                    results.append({"id": hashlib.blake2b(identity, digest_size=12).hexdigest(),
                                    "name": name, "source": stream_source, "category": stream_category})
                total += 1
        return {"channels": results, "total": total, "sources": sorted(sources),
                "categories": sorted(categories)}

    @app.get("/api/configuration")
    def configuration(request: Request) -> dict:

        with store.transaction(write=False) as connection:
            session(connection, request)
            row = connection.execute("SELECT * FROM configuration").fetchone()
        raw = yaml.safe_load(row["payload"])
        # expose only supported fields and leave credential-bearing values write-only
        fields = ("bind_host", "bind_port", "public_url", "user_agent", "log_level",
                  "max_total_connections", "filters")
        config = parse_config(raw)
        values = asdict(config)
        settings = {key: values[key] for key in fields}
        settings["xtream_auth"] = {key: values["xtream_auth"][key]
                                   for key in ("enabled", "primary_enabled", "username")}
        settings["xtream_auth"]["additional_users"] = sorted(config.xtream_auth.additional_users)
        settings["sources"] = [
            {key: value for key, value in source.items()
             if key not in {"url", "exp_date"}}
            for source in values["sources"]
        ]
        return {"revision": row["revision"], "configuration": settings,
                "restart_required": restart_required(config),
                "effective_bind": {"host": initial.bind_host, "port": initial.bind_port,
                                   "overrides": bind_overrides}}

    initial = deepcopy(restreamer.config)
    active_sources = deepcopy(restreamer.config.sources)

    def restart_required(config: AppConfig) -> list[str]:

        # the shared HTTP pool is sized at startup and kept until active streams drain
        fields = [key for key in ("bind_host", "bind_port")
                  if key not in bind_overrides
                  and getattr(config, key) != getattr(initial, key)]
        if sum(source.max_connections for source in config.sources) != sum(
                source.max_connections for source in initial.sources):
            fields.append("upstream_connection_pool")
        return fields

    @app.put("/api/configuration")
    async def update_configuration(data: ConfigurationChange, request: Request) -> dict:

        nonlocal active_sources
        before = {source.name: source for source in active_sources}
        manager = restreamer.connection_manager
        with store.transaction() as connection:
            session(connection, request, write=True)
            row = connection.execute("SELECT * FROM configuration").fetchone()
            if row["revision"] != data.revision:
                raise HTTPException(409, "Configuration changed. Reload and try again.")
            try:
                raw, config = normalize(yaml.safe_load(row["payload"]), data.configuration)
                stream_filter = StreamFilter(config.filters)
                sources = {}
                originals = {item["name"]: item["original_name"]
                             for item in data.configuration.get("sources", [])
                             if "original_name" in item}
                renamed = {}
                for item in config.sources:
                    original = originals.get(item.name, item.name)
                    previous = manager.source_renames.get(original, set())
                    if original != item.name:
                        previous = previous | {original}
                    renamed[item.name] = previous - {item.name}
                    existing = restreamer.aggregator.sources.get(item.name)
                    if existing is not None and before.get(item.name) == item:
                        sources[item.name] = existing
                    else:
                        source_type = XtreamSource if item.type == "xtream" else M3USource
                        sources[item.name] = source_type(deepcopy(item), restreamer.session,
                                                         manager)
                        old_source = restreamer.aggregator.sources.get(original)
                        if (original != item.name and old_source is not None
                                and replace(before[original], name=item.name) == item):
                            sources[item.name].streams = {
                                key: replace(stream, source_id=item.name)
                                for key, stream in old_source.streams.items()
                            }
                            sources[item.name].last_refresh = old_source.last_refresh
                            sources[item.name].config.epg_url = old_source.config.epg_url
                            sources[item.name].config.exp_date = old_source.config.exp_date
                # an old name still draining belongs to its existing source
                if any(name in sources and manager.source_connections.get(name, 0)
                       for previous in renamed.values() for name in previous):
                    raise ValueError("A previous source name still has active connections")
            except (TypeError, ValueError) as exc:
                raise HTTPException(422, str(exc) if isinstance(exc, ValueError) else "Invalid configuration") from None
            connection.execute("UPDATE configuration SET payload = ?, revision = revision + 1",
                               (yaml.safe_dump(raw, sort_keys=False),))

        # publish the prepared sources without closing shared responses already in flight
        restreamer.aggregator.sources = sources
        active_sources = deepcopy(config.sources)
        restreamer.config.sources = deepcopy(config.sources)
        manager.source_renames = {name: {old for old in previous if manager.source_connections.get(old, 0)}
                                  for name, previous in renamed.items() if previous}
        manager.source_limits = {item.name: item.max_connections for item in config.sources}
        restreamer._update_epg_sources()

        # apply settings that can change without restarting the listener
        effective = restreamer.config
        for key in ("max_total_connections", "filters", "log_level", "public_url",
                    "user_agent", "xtream_auth"):
            setattr(effective, key, getattr(config, key))
        restreamer.connection_manager.max_total = config.max_total_connections
        restreamer.session.headers["User-Agent"] = config.user_agent
        restreamer.stream_filter = stream_filter
        restreamer.aggregator.filter = stream_filter
        level = config.log_level.upper()
        for logger_name in ("", "uvicorn.error", "uvicorn.access", "uvicorn.asgi"):
            logging.getLogger(logger_name).setLevel(level)
        await restreamer.aggregator._rebuild_grouped_streams()
        return {"revision": row["revision"] + 1, "restart_required": restart_required(config)}

    @app.post("/api/sources/{action}")
    async def source_operation(name: str, action: str, request: Request) -> dict:

        with store.transaction(write=False) as connection:
            session(connection, request, write=True)
        source = restreamer.aggregator.sources.get(name)
        if source is None:
            raise HTTPException(404, "Source is unavailable")
        if action not in {"refresh", "test"}:
            raise HTTPException(404, "Unknown source action")
        if source_action.locked():
            raise HTTPException(409, "A source operation is already running")
        async with source_action:
            # only probe network endpoints already configured and active on the server
            if action == "test":
                try:
                    available = await source._is_reachable(source.config.url)
                except (ValueError, OSError):
                    available = False
                if restreamer.aggregator.sources.get(name) is not source:
                    raise HTTPException(409, "Source changed during the connection test")
                if not available:
                    raise HTTPException(502, "The source host could not be reached")
                return {"message": "Connected to the source host"}
            if not source.config.enabled:
                raise HTTPException(409, "Enable the source before refreshing it")
            refreshed = await source.refresh_streams(force=True)
            if restreamer.aggregator.sources.get(name) is not source:
                raise HTTPException(409, "Source changed during refresh")
            if not refreshed:
                raise HTTPException(502, "Refresh failed. The previous channel list was retained.")
            await restreamer.aggregator._rebuild_grouped_streams()
            restreamer._update_epg_sources()
            return {"message": "Source refreshed"}

    @app.get("/assets/{name}")
    def asset(name: str) -> FileResponse:

        if name not in {"app.css", "app.js"}:
            raise HTTPException(404, "Asset unavailable")
        return FileResponse(ASSETS / name)

    return app
