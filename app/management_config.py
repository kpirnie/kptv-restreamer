#!/usr/bin/env python3
"""
Managed Configuration Module

Validates administrator edits and retains omitted write-only configuration values.

@package KPTV_Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2026
"""

# setup the imports
from dataclasses import asdict
from urllib.parse import urlsplit
import re

from app.config import parse_config
from app.models import AppConfig, FilterConfig, SourceConfig, XtreamAuthConfig


def require(condition: bool, message: str) -> None:

    """Report configuration errors without echoing supplied values."""

    if not condition:
        raise ValueError(message)


def web_url(value: str) -> bool:

    """Check that a managed network endpoint has an HTTP(S) scheme and host."""

    if not isinstance(value, str) or not value or any(c.isspace() for c in value):
        return False
    try:
        parsed = urlsplit(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and parsed.port != 0
    except ValueError:
        return False


def normalize(current: dict, edits: dict) -> tuple[dict, AppConfig]:

    """Merge supported fields, preserve legacy values and validate the result."""

    # keep unrelated YAML keys and preserve omitted credential-bearing fields
    require(not edits.keys() - AppConfig.__dataclass_fields__.keys(), "Unknown setting")
    raw = {**current, **edits}
    for field, model in (("filters", FilterConfig), ("xtream_auth", XtreamAuthConfig)):
        section = edits.get(field, {})
        require(isinstance(section, dict) and not section.keys() - model.__dataclass_fields__.keys(),
                f"Invalid {field} fields")
        raw[field] = {**current.get(field, {}), **section}
        if field == "xtream_auth" and "additional_users" in section:
            incoming = section["additional_users"]
            require(isinstance(incoming, dict), "Invalid additional Xtream users")
            previous = current.get(field, {}).get("additional_users", {})
            raw[field]["additional_users"] = {
                username: previous.get(username) if password is None else password
                for username, password in incoming.items()
            }
    if "sources" in edits:
        require(isinstance(edits["sources"], list), "Sources must be a list")
        before = {source["name"]: source for source in current.get("sources", [])}
        raw["sources"] = []
        editable = SourceConfig.__dataclass_fields__.keys() - {"exp_date"}
        used = set()
        for source in edits["sources"]:
            require(isinstance(source, dict) and not source.keys() - (editable | {"original_name"}),
                    "Invalid source fields")
            name = source.get("name")
            require(isinstance(name, str) and bool(name.strip()), "Every source needs a name")
            original = source.get("original_name", name)
            require(isinstance(original, str) and
                    ("original_name" not in source or original in before), "Unknown original source")
            require(original == name or name not in before, "Source names must be unique")
            require(original not in used, "Source names must be unique")
            used.add(original)
            prior = before.get(original, {}).copy()
            changes = {key: value for key, value in source.items() if key != "original_name"}
            # keep the legacy URL layout when the full URL list is unchanged
            previous_urls = ([prior["url"]] if prior.get("url") else []) + list(prior.get("urls") or [])
            if "url" not in changes and changes.get("urls") == previous_urls:
                changes.pop("urls")
            if "url" in changes or "urls" in changes:
                prior.pop("url", None)
                prior.pop("urls", None)
            raw["sources"].append({**prior, **changes})

    # verify raw forms before passing them through the existing YAML parser
    require(isinstance(raw.get("sources", []), list), "Sources must be a list")
    for source in raw.get("sources", []):
        require(isinstance(source, dict) and isinstance(source.get("name"), str)
                and bool(source["name"].strip()), "Every source needs a name")
        urls = source.get("urls")
        if urls is None:
            urls = []
        require(isinstance(urls, list) and all(web_url(url) for url in urls), "Invalid source URLs")
        if source.get("url") not in (None, ""):
            require(web_url(source["url"]), "Invalid source URL")
        require(bool(urls or source.get("url")), "Every source needs a URL")
        require(source.get("type") in ("m3u", "xtream"), "Invalid source type")

    config = parse_config(raw)
    require(type(config.bind_port) is int and 1 <= config.bind_port <= 65535, "Invalid bind port")
    require(isinstance(config.bind_host, str) and bool(config.bind_host)
            and not any(c.isspace() for c in config.bind_host), "Invalid bind host")
    require(web_url(config.public_url), "Invalid public URL")
    public = urlsplit(config.public_url)
    require(public.username is None and not public.query and not public.fragment, "Invalid public URL")
    require(isinstance(config.user_agent, str) and bool(config.user_agent)
            and all(32 <= ord(c) <= 126 for c in config.user_agent), "Invalid user agent")
    require(isinstance(config.log_level, str)
            and config.log_level.upper() in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"},
            "Invalid log level")
    require(type(config.max_total_connections) is int and config.max_total_connections >= 0,
            "Invalid total connection limit")
    auth = config.xtream_auth
    require(type(auth.enabled) is bool and type(auth.primary_enabled) is bool
            and isinstance(auth.username, str) and isinstance(auth.password, str)
            and (not (auth.enabled and auth.primary_enabled) or bool(auth.username and auth.password)),
            "Invalid Xtream credentials")
    require(isinstance(auth.additional_users, dict) and auth.username not in auth.additional_users
            and all(isinstance(name, str) and name.strip() and isinstance(password, str) and password
                    for name, password in auth.additional_users.items()), "Invalid additional Xtream credentials")

    # reject invalid patterns before the live filter is changed
    for patterns in asdict(config.filters).values():
        require(isinstance(patterns, list) and all(isinstance(p, str) for p in patterns),
                "Filters must be lists of regular expressions")
        for pattern in patterns:
            try:
                re.compile(pattern, re.IGNORECASE)
            except re.error as exc:
                raise ValueError("Invalid filter regular expression") from exc

    names = set()
    for source in config.sources:
        require(source.name not in names, "Source names must be unique")
        names.add(source.name)
        require(type(source.enabled) is bool and type(source.order) is int, "Invalid source order or status")
        for value in (source.max_connections, source.refresh_interval):
            require(type(value) is int and value >= 0, "Source limits and refresh intervals must be nonnegative integers")
        for value in (source.username, source.password):
            require(value is None or isinstance(value, str), "Invalid source credentials")
        require(all(isinstance(value, str) for value in (source.stream_name_prefix, source.stream_name_suffix)),
                "Invalid source name affix")
        require(source.epg_url is None or web_url(source.epg_url), "Invalid EPG URL")
    return raw, config
