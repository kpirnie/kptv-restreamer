# KPTV Stream Restreamer

[![Build Main](https://img.shields.io/github/actions/workflow/status/kpirnie/kptv-restreamer/build.yml?branch=main&label=Main&logoColor=white&logo=github&labelColor=000&style=for-the-badge)](https://github.com/kpirnie/kptv-restreamer/actions/workflows/build.yml?query=branch%3Amain)
[![Build Develop](https://img.shields.io/github/actions/workflow/status/kpirnie/kptv-restreamer/build.yml?branch=develop&logoColor=white&label=Develop&logo=github&labelColor=000&style=for-the-badge)](https://github.com/kpirnie/kptv-restreamer/actions/workflows/build.yml?query=branch%3Adevelop)
[![GitHub Issues](https://img.shields.io/github/issues/kpirnie/kptv-restreamer?style=for-the-badge&logo=github&color=006400&logoColor=white&labelColor=000)](https://github.com/kpirnie/kptv-restreamer/issues)
[![GitHub Security](https://img.shields.io/badge/Security-View-6495ED?link=https://github.com/kpirnie/kptv-restreamer/security&logoColor=white&style=for-the-badge&labelColor=000&logo=data:image/svg%2bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0IiBmaWxsPSJub25lIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiPjxwYXRoIGQ9Ik0xMiAyTDQgNXY2LjA5YzAgNS4wNSAzLjQxIDkuNzYgOCAxMC45MSA0LjU5LTEuMTUgOC01Ljg2IDgtMTAuOTFWNWwtOC0zeiIvPjwvc3ZnPg==)](https://github.com/kpirnie/kptv-restreamer/security)
[![Last Commit](https://img.shields.io/github/last-commit/kpirnie/kptv-restreamer?style=for-the-badge&labelColor=000&logoColor=white&logo=data:image/svg%2Bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSJ3aGl0ZSIgc3Ryb2tlLXdpZHRoPSIxLjgiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCI+PHJlY3QgeD0iMyIgeT0iNC41IiB3aWR0aD0iMTgiIGhlaWdodD0iMTYuNSIgcng9IjIiLz48bGluZSB4MT0iMyIgeTE9IjkuNSIgeDI9IjIxIiB5Mj0iOS41Ii8+PGxpbmUgeDE9IjgiIHkxPSIyLjUiIHgyPSI4IiB5Mj0iNi41Ii8+PGxpbmUgeDE9IjE2IiB5MT0iMi41IiB4Mj0iMTYiIHkyPSI2LjUiLz48L3N2Zz4=)](https://github.com/kpirnie/kptv-restreamer/commits/main)
[![License: MIT](https://img.shields.io/badge/License-MIT-orange.svg?style=for-the-badge&logo=opensourceinitiative&logoColor=white&labelColor=000)](LICENSE)
[![Alpine](https://img.shields.io/badge/Base-Alpine%20Linux-0D597F?logo=alpinelinux&logoColor=white&style=for-the-badge&labelColor=000)](https://www.alpinelinux.org/)
[![JSON](https://img.shields.io/badge/Min.%20JSON-1.0-000000?logo=json&logoColor=white&style=for-the-badge&labelColor=000)](https://www.json.org/)
[![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white&style=for-the-badge&labelColor=000)](https://python.org)
[![Discord](https://img.shields.io/badge/Discord-Join-blue?logo=discord&logoColor=white&style=for-the-badge&labelColor=000)](https://discord.gg/bd4Qan3PaN)
[![Kevin Pirnie](https://img.shields.io/badge/-KevinPirnie.com-000d2d?style=for-the-badge&labelColor=000&logoColor=white&logo=data:image/svg%2Bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSJ3aGl0ZSIgc3Ryb2tlLXdpZHRoPSIxLjgiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCI+CiAgPGNpcmNsZSBjeD0iMTIiIGN5PSIxMiIgcj0iMTAiLz4KICA8ZWxsaXBzZSBjeD0iMTIiIGN5PSIxMiIgcng9IjQuNSIgcnk9IjEwIi8+CiAgPGxpbmUgeDE9IjIiIHkxPSIxMiIgeDI9IjIyIiB5Mj0iMTIiLz4KICA8bGluZSB4MT0iNC41IiB5MT0iNi41IiB4Mj0iMTkuNSIgeTI9IjYuNSIvPgogIDxsaW5lIHgxPSI0LjUiIHkxPSIxNy41IiB4Mj0iMTkuNSIgeTI9IjE3LjUiLz4KPC9zdmc+Cg==)](https://kevinpirnie.com/)


A high-performance Python application for aggregating and restreaming HLS/TS streams from multiple sources with automatic failover, connection management, and unified playlist generation.

## Features

- **Multiple Source Support**: Xtream Codes API and M3U playlist sources
- **Stream Aggregation**: Combines streams from multiple sources under unified channel names
- **Automatic Failover**: Tries another source for the same channel when a live upstream fails
- **Connection Management**: Rate limiting and connection pooling per source
- **Stream Filtering**: Regex-based filtering for including/excluding streams
- **Stream Caching**: Single upstream connection per stream, served to multiple clients
- **Per-Source Branding**: Customizable prefix/suffix for stream names from each source
- **RESTful API**: Comprehensive API for monitoring and management
- **Xtream Codes API**: Xtream-compatible catalog and playback endpoints for IPTV apps
- **Docker Support**: Full containerization with docker-compose
- **Real-time Monitoring**: Health checks, status endpoints, and debugging tools
- **EPG Support**: Aggregates XMLTV guides, serves the last usable guide during provider failures, and keeps the first channel definition when guides reuse an ID for different channels.

## Quick Start

### Using Docker (Recommended)

1. Clone the repository:
```bash
git clone https://github.com/kpirnie/kptv-restreamer.git
cd kptv-restreamer
```

2. Create `config/config.yaml` using the [configuration example](#configuration) below. Set `public_url` to the address clients use to reach the container, such as `http://localhost:9000` for local playback with the example port mapping.

3. Run with Docker Compose:
```bash
docker compose -f docker-compose-example.yaml up -d
```

4. Access your streams:
- Playlist: `http://localhost:9000/playlist.m3u8`
- Status: `http://localhost:9000/status`
- EPG: `http://localhost:9000/epg.xml`
- Administrator interface: `http://localhost:9000/manage/`

### Direct Installation

1. Install Python 3.14 and dependencies:
```bash
pip install -r requirements.txt
```

2. Create configuration:
```bash
mkdir config
# Create config/config.yaml based on the example below
```

3. Run the application:
```bash
python -m app.main --config config/config.yaml
```

## Administrator interface

Open `/manage/` on the restreamer's existing listener. The interface manages
sources, Xtream accounts, channels, active clients, operational logs and
configuration. It uses a separate administrator identity.

### Enroll the administrator

Generate a one-time setup token from the machine running the service. With the
example Compose file, run:

```sh
docker compose -f docker-compose-example.yaml exec kptest python -m app.main --config /app/config/config.yaml --admin setup-token
```

For a direct install, run `python -m app.main --config config/config.yaml --admin setup-token`
from the same working directory as the service. Pass the same `--data-dir` if the
service specifies one. Open `/manage/` and enter the setup token. To enable TOTP, add the displayed
key to an authenticator and enter a current six-digit code. Leave the code blank
to enroll with a password only. The setup token
expires after 15 minutes. Setup closes after enrollment. Administrator passwords
require at least 12 characters.

Sign-in requires the password and, when TOTP is enabled, a fresh authenticator code. Sessions expire
after eight hours. Use HTTPS for remote access. A reverse proxy must preserve the
public Host header and set the forwarded scheme. Configure Uvicorn's
`FORWARDED_ALLOW_IPS` to trust the proxy's address only. The client list uses
the peer address reported by Uvicorn under that configuration.

If TLS terminates at the proxy and Uvicorn cannot use its forwarded scheme,
set `KPTV_MANAGEMENT_ORIGIN` to the exact browser-facing HTTPS origin, for
example `https://manage.example.com` (no trailing slash or path). Preserve that
public Host header, including any non-default port. Use a dedicated hostname for
the HTTPS proxy and connect directly using the IP and port. This setting
enables Secure management cookies for the configured origin and does not
change which forwarded headers Uvicorn trusts.

### Recover administrator access

Run `--admin reset-password` on the same local command in an interactive
terminal to change the password and revoke all management sessions. The TOTP
setting stays in effect. Run `--admin reset-totp` to enable TOTP or replace a lost authenticator. Enter the
administrator password, add the new key to an authenticator and confirm its
code. Recovery requires local access to the private data directory.

### Configuration and runtime behavior

The first managed launch imports the file passed to `--config` into
`management.sqlite3` in the data directory. The original YAML stays in place.
An invalid import aborts startup. When no YAML file exists, the managed service
starts with defaults and an empty source list. After import, SQLite is the
source of configuration across restarts. Use `--yaml-only` to run directly from
YAML with the administrative interface disabled.

Use `--data-dir` or `KPTV_DATA_DIR` to select the data directory. The default is
`./data` for a direct install and `/app/data` in Docker. Keep the directory
private and writable by the application user. The database contains upstream and
Xtream credentials and the TOTP seed.

Sources, Xtream accounts, filters, the downstream connection limit, public URL,
user agent and application log level update live. A new or changed source can be
refreshed manually or on the next scheduled cycle. Source connectivity tests
check TCP reachability of the configured primary host. Keep the existing
listener and shared upstream connection pool running until a restart applies
pending bind and pool changes. CLI bind overrides still take precedence.

Source and Xtream account editors load saved values in the authenticated
management session. Source URLs, upstream credentials and Xtream passwords
are masked until you select the option to show them. Source URLs follow the
shown order, with the first URL used as the primary. Clear an optional source
field to remove its value, or clear an upstream URL to remove it from the list.

Dashboard metrics cover the running process and streamed payload delivered to
clients. Resident memory is available on Linux. The log view retains up to 250
recent operational events in memory, using redacted descriptions. A client
disconnect ends that client's downstream response and leaves other viewers on
the shared upstream.

## Configuration

The following YAML can seed a managed launch or configure a YAML-only deployment:

```yaml
# Stream sources configuration
sources:
  - name: "primary_xtream"
    type: "xtream"
    url: "http://your-xtream-server.com:8080"
    urls:
      - "http://your-xtream-server-2.com:8080"
    username: "your_username"
    password: "your_password"
    max_connections: 10
    order: 1
    refresh_interval: 300
    enabled: true
    stream_name_prefix: "[XTream] "
    stream_name_suffix: " HD"
    
  - name: "backup_m3u"
    type: "m3u"
    url: "http://example.com/playlist.m3u"
    max_connections: 5
    order: 2
    refresh_interval: 600
    enabled: true
    stream_name_prefix: "[M3U] "
    stream_name_suffix: ""

# Stream filtering (all patterns are regex)
filters:
  include_name_patterns:
    - ".*HD.*"
    - ".*FHD.*"
  include_stream_patterns: []
  exclude_name_patterns:
    - ".*test.*"
    - ".*XXX.*"
  exclude_stream_patterns:
    - ".*adult.*"

# Connection management (max number of clients allowed to pull streams from this app)
max_total_connections: 100
bind_host: "0.0.0.0"
bind_port: 8080
public_url: "http://localhost:8080"
log_level: "INFO"
# User-Agent sent on all requests to providers (optional)
user_agent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

# Xtream Codes API compatibility (optional)
xtream_auth:
  enabled: false
  username: "admin"
  password: "admin"
```

### Configuration Options

#### Sources
- **name**: Unique identifier for the source
- **type**: `xtream` for Xtream Codes API or `m3u` for M3U playlists
- **url**: Base URL of the stream source
- **urls**: Additional base URLs for the same provider (optional). All URLs are used round-robin, failing over to the next on DNS or connection errors
- **order**: Provider priority within a channel, lowest first. Providers with the same order are tie-broken by available connections. Defaults to position in the config
- **epg_url**: Optional explicit XMLTV URL. Xtream sources derive a guide URL for each endpoint when this setting is omitted.
- **username/password**: Credentials for Xtream sources (required for `xtream` type)
- **max_connections**: Maximum concurrent connections per source, shared across all of its URLs
- **refresh_interval**: How often to refresh the stream list (seconds)
- **enabled**: Whether this source is active
- **stream_name_prefix**: Text to prepend to all stream names from this source (optional). It is added before the filters run, so filter patterns see the prefixed name and channels group by it
- **stream_name_suffix**: Text to append to all stream names from this source (optional)

#### Application
- **user_agent**: User-Agent sent on all requests to providers (optional, defaults to a current Chrome browser string)

#### Filters
All filter patterns use Python regex syntax:
- **include_name_patterns**: Only include streams matching these name patterns
- **include_stream_patterns**: Only include streams matching these URL patterns
- **exclude_name_patterns**: Exclude streams matching these name patterns
- **exclude_stream_patterns**: Exclude streams matching these URL patterns

#### Xtream API Authentication
- **enabled**: Enable/disable Xtream API authentication
- **username**: Username for Xtream API access
- **password**: Password for Xtream API access
- **max_failed_attempts**: Failed attempts allowed per client IP within the configured window. The default `0` disables throttling. When enabled, further authentication attempts return HTTP `429` with `Retry-After` until the window expires.
- **failure_window_seconds**: Length of the failure window in seconds. The default is `60`.

The limit is shared across the protected Xtream and native routes in each running process. Clients behind the same IP share the limit, so choose a threshold that accommodates shared networks. Behind a reverse proxy, the limit uses the client address supplied by Uvicorn.

## API Endpoints

### Core Endpoints

- `GET /` - API information and available endpoints
- `GET /playlist.m3u8` - Get unified M3U8 playlist of all streams
- `GET /epg.xml` - Get unified XMLTV EPG from all sources
- `GET /stream/{stream_id}` - Stream a specific channel with failover
- `GET /status` - Get service status and connection information

### Management Endpoints

- `GET /streams` - List all available streams with metadata
- `GET /active-streams` - Get information about currently active streams
- `GET /cache-status` - Get detailed stream cache information

### Debug Endpoints

- `GET /debug/mappings` - View name-to-ID mappings
- `GET /debug/streams/{source_name}` - View streams from specific source
- `GET /debug/grouped-streams` - View internally grouped streams

### Xtream Codes API Endpoints

The restreamer keeps existing stream IDs when they identify a single catalog entry. When a name identifies different streams, the refreshed playlist publishes a separate ID for each entry. A saved native URL for an ambiguous name returns HTTP `409`; refresh the playlist to choose the intended entry. Live entries can share failover when they have the same name and channel ID, or the same name and group when no channel ID is supplied.

The restreamer exposes these Xtream-compatible endpoints. Category IDs are generated deterministically from category names. Reopen the catalog in a client that cached IDs from an older version.

- `GET /player_api.php` - Main Xtream API endpoint
  - `?action=get_live_streams` - Get all live streams
  - `?action=get_vod_streams` - Get all VOD content
  - `?action=get_series` - Get all series
  - `?action=get_series_info&series_id=ID` - Get seasons and playable episodes for one Xtream series
  - `?action=get_live_categories` - Get live stream categories
  - `?action=get_vod_categories` - Get VOD categories
  - `?action=get_series_categories` - Get series categories
  - No action - Get user info

- `GET /live/{username}/{password}/{stream_id}.ts` - Stream live content. Request `.m3u8` for the provider's HLS rendition when available. If a `.ts` upstream request returns an HLS manifest, the restreamer serves a rewritten playlist with the HLS content type. The client must support HLS.
- `GET /movie/{username}/{password}/{stream_id}.mp4` - Stream VOD content
- `GET /series/{username}/{password}/{episode_id}.{ext}` - Stream an episode using the ID and extension returned by `get_series_info`. Refresh the series details after a server restart to restore episode lookups.

### Response Examples

#### Status Endpoint
```json
{
  "status": "running",
  "total_streams": 1250,
  "sources": 2,
  "connections": {
    "total_connections": 15,
    "max_total": 100,
    "available_total": 85,
    "source_connections": {
      "primary_xtream": 12,
      "backup_m3u": 3
    },
    "source_limits": {
      "primary_xtream": 10,
      "backup_m3u": 5
    }
  },
  "source_details": {
    "primary_xtream": {
      "enabled": true,
      "streams": 800,
      "connections": {
        "current": 12,
        "max": 10,
        "available": -2
      },
      "last_refresh": "2025-01-15T10:30:00"
    }
  }
}
```

#### Streams List
```json
{
  "streams": [
    {
      "id": "CNNHDNews",
      "name": "CNN HD News",
      "group": "News",
      "logo": "http://example.com/cnn-logo.png",
      "sources": 2,
      "source_names": ["primary_xtream", "backup_m3u"],
      "url": "http://localhost:8080/stream/CNNHDNews"
    }
  ]
}
```

#### Cache Status
```json
{
  "total_cached_streams": 5,
  "cached_streams": [
    {
      "stream_name": "CNN HD",
      "source_id": "primary_xtream",
      "source_url": "[redacted]",
      "is_active": true,
      "consumer_count": 3,
      "consumers": [0, 1, 2],
      "buffer_size": 250,
      "last_access": 1642248000.0,
      "has_error": false,
      "error": null
    }
  ],
  "connection_info": {
    "total_connections": 5,
    "max_total": 100
  },
  "note": "Each cached stream represents 1 connection to the provider, served to multiple consumers"
}
```

## Docker Deployment

GitHub Actions publishes images for Linux amd64 and arm64. The `main` branch publishes `:latest`, and `develop` publishes `:dev`. Both also publish an image tagged with the full commit SHA.

### Building the Image

```bash
# Build locally
docker build -t kptv-restreamer .

# Or use GitHub Container Registry
docker pull ghcr.io/kpirnie/kptv-restreamer:latest
```

### Environment Variables

The Docker container supports these environment variables:

- `PYTHONUNBUFFERED=1` - Disable Python output buffering
- `PYTHONDONTWRITEBYTECODE=1` - Don't generate .pyc files
- `KPTV_DATA_DIR=/app/data` - Directory for the management database

### Volume Mounts

- `/app/config` - YAML import or YAML-only configuration directory
- `/app/data` - Writable persistent management data directory. Add a named volume here when upgrading an existing Compose deployment to retain the database across container replacements.

### Docker Compose

```yaml
services:
  kptv-restreamer:
    image: ghcr.io/kpirnie/kptv-restreamer:latest
    container_name: kptv_restreamer
    hostname: kptv_restreamer
    restart: unless-stopped
    ports:
      - "9000:8080"
    volumes:
      - ./config:/app/config:ro
      - kptv-data:/app/data
    environment:
      - PYTHONUNBUFFERED=1
      - PYTHONDONTWRITEBYTECODE=1

volumes:
  kptv-data:
```

## Architecture

### Stream Caching
The application implements intelligent stream caching to optimize connections:

1. **Single Upstream Connection**: Only one connection per stream to the provider
2. **Multiple Consumers**: Multiple clients can watch the same stream
3. **Buffer Management**: In-memory circular buffer of recent chunks
4. **Automatic Cleanup**: Stale streams are automatically cleaned up

### Stream Aggregation
The application groups streams by name across multiple sources, enabling automatic failover. When a client requests a stream:

1. **Source Selection**: Providers are tried by ascending `order`, with `config.yaml` order breaking ties. Providers with no available connection slots are skipped.
2. **Connection Management**: Respects per-source connection limits
3. **Automatic Failover**: Switches to backup sources on connection failure
4. **Cache Reuse**: If stream is already cached, serves from cache regardless of source

New upstream connections rotate through each provider's eligible mirrors. The shared producer tries the provider's remaining mirrors before switching to another provider. Cached viewers reuse the producer without advancing rotation or taking another slot. A failed live mirror cools down for 30 seconds. When every matching mirror is cooling down, a new connection tries one mirror before moving to the next provider. Mirrors share the provider's credentials and connection limit. The first available catalog supplies the published entries, and another mirror is used only when its catalog contains a unique match by channel name, group, channel ID, and media type. Configure mirrors that carry the same content and compatible media.

### Connection Management
- Global limit on client connections to this app
- Per-source limits on connections to each provider (hard limits, shared by playlist refreshes and streams)
- Real-time connection tracking
- Graceful connection cleanup
- API call rate limiting per source

### Stream Types Supported
- **HLS (.m3u8)**: The server rewrites child playlists, media segments, initialization maps, and key URLs into expiring playback links. Playlist references and redirects must stay within the upstream origin or an explicit per-source `hls_allowed_origins` list, such as `["https://cdn.example.org"]`. Keep issued links private while they are valid.
- **Transport Stream (.ts)**: MPEG-2 Transport Stream
- **MP4**: Direct video files use one upstream connection per viewer and forward byte-range requests when supported by the provider.
- **Generic streams**: Any streamable content

## Monitoring and Debugging

### Health Checks
Use the `/status` endpoint for service health monitoring:

```bash
curl http://localhost:8080/status
```

### Cache Status
Monitor active cached streams and consumer counts:

```bash
curl http://localhost:8080/cache-status
```

### Stream Debugging
Debug specific stream mappings and sources. The diagnostic endpoints redact upstream URLs and report connection failures with a generic message.

```bash
# View all name mappings
curl http://localhost:8080/debug/mappings

# View streams from specific source
curl http://localhost:8080/debug/streams/primary_xtream

# View grouped streams
curl http://localhost:8080/debug/grouped-streams
```

### Logs
The application logs stream and connection events. The bundled CLI disables Uvicorn access logs because Xtream clients send credentials in request paths and query strings.

- Stream cache creation and cleanup
- Connection acquisition and release
- Failover events
- Consumer connections and disconnections
- Configuration issues

## Performance Tuning

### Connection Limits
- Set `max_total_connections` to the number of clients you want to allow at once
- Adjust per-source `max_connections` based on source reliability
- Monitor connection usage via `/active-streams` and `/cache-status` endpoints

### Refresh Intervals
- Increase `refresh_interval` for stable sources to reduce API calls
- Decrease for frequently changing playlists
- Balance between freshness and performance

### Cache Management
- Streams are automatically cached when first requested
- Cached streams remain active while consumers are connected
- Stale streams (no consumers for 60 seconds) are automatically cleaned up
- Each shared stream buffers up to 1,000 chunks or 8 MiB of media. A viewer that falls behind the retained data is disconnected.

### Resource Usage
- The application uses async I/O for efficient connection handling
- Memory usage scales with the number of actively cached streams
- Each cached stream maintains a circular buffer of recent chunks
- CPU usage is minimal during normal operation

## Stream Name Branding

You can customize how stream names appear in playlists by using the `stream_name_prefix` and `stream_name_suffix` options on a per-source basis. This is useful for:

- **Source Identification**: Prefix streams with source name (e.g., "[Provider A] CNN")
- **Quality Indicators**: Add quality suffixes (e.g., "ESPN HD")
- **Branding**: Apply consistent branding across streams from a source
- **Testing**: Easily identify which source streams come from during testing

Example:
```yaml
sources:
  - name: "provider_a"
    type: "xtream"
    url: "http://provider-a.com:8080"
    stream_name_prefix: "[Provider A] "
    stream_name_suffix: ""
    
  - name: "provider_b"
    type: "m3u"
    url: "http://provider-b.com/playlist.m3u"
    stream_name_prefix: ""
    stream_name_suffix: " [Backup]"
```

This would produce stream names like:
- From provider_a: `[Provider A] CNN`, `[Provider A] ESPN`
- From provider_b: `CNN [Backup]`, `ESPN [Backup]`

## Development

### Management stylesheet

The browser loads the compiled stylesheet and JavaScript from the restreamer.
Rebuild the stylesheet from the repository root after changing the management
markup or styles:

```sh
npx --yes tailwindcss@3.4.19 -i app/management_ui/input.css -o app/management_ui/app.css --content app/management_ui/index.html,app/management_ui/app.js --minify
```

### Setting Up Development Environment

```bash
# Clone repository
git clone https://github.com/kpirnie/kptv-restreamer.git
cd kptv-restreamer

# Create virtual environment
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows

# Install dependencies
pip install -r requirements.txt

# Run in development mode
python -m app.main --config config/config.yaml
```

### Project Structure

```
kptv-restreamer/
├── app/
│   ├── __init__.py
│   ├── main.py                 # Application entry point
│   ├── config.py              # Configuration loader
│   ├── api/                   # API route definitions
│   │   ├── routes.py          # Core API endpoints
│   │   └── xtream_routes.py   # Xtream API compatibility
│   ├── core/                  # Core application logic
│   │   └── restreamer.py      # Main orchestrator
│   ├── models/                # Data models
│   │   └── stream.py          # Stream and config models
│   ├── services/              # Service layer
│   │   ├── connection_manager.py
│   │   ├── stream_cache.py
│   │   ├── stream_aggregator.py
│   │   ├── stream_filter.py
│   │   ├── stream_mapper.py
│   │   └── stream_service.py
│   └── sources/               # Stream source implementations
│       ├── base.py            # Base source class
│       ├── xtream.py          # Xtream Codes API
│       └── m3u.py             # M3U playlist parser
├── config/                    # Configuration files
├── Dockerfile
├── docker-compose-example.yaml
├── requirements.txt
└── readme.md
```

### Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature-name`
3. Make your changes and test thoroughly
4. Commit your changes: `git commit -am 'Add feature'`
5. Push to the branch: `git push origin feature-name`
6. Submit a pull request

## Troubleshooting

### Common Issues

**"Service not initialized" errors**
- Check if the configuration file exists and is valid
- Verify source credentials and URLs
- Check logs for initialization errors

**Streams not loading**
- Verify source URLs are accessible
- Check connection limits aren't exceeded
- Use `/debug/streams/{source_name}` to diagnose specific sources
- Check `/cache-status` to see if streams are cached and active

**High memory usage**
- Reduce the number of sources
- Monitor via `/cache-status` to see active cached streams
- Each cached stream maintains a buffer - many concurrent streams = more memory

**Connection errors**
- Verify firewall settings
- Check if sources are rate-limiting connections
- Adjust `max_connections` per source
- Monitor connection usage via `/status` endpoint

**Cache not working**
- Check `/cache-status` to verify streams are being cached
- Look for error messages in cached stream entries
- Verify source connections are successful
- Check logs for cache-related errors

### Debug Mode
Set `log_level: "DEBUG"` in configuration for verbose logging.

## Security Considerations

- Keep configuration files secure (contains credentials)
- Restrict access to the YAML configuration file and keep it out of version control
- Consider running behind a reverse proxy (nginx, apache)
- Regularly update dependencies
- Set `protect_native_routes: true` together with `xtream_auth.enabled: true` to require the configured Xtream account over HTTP Basic on native playlist, playback, EPG, status, and diagnostic routes. With protection enabled, `/xmltv.php` accepts the Xtream account in its usual `username` and `password` query parameters. Use TLS when sending credentials.
- Review and restrict network access to the service

## License

MIT License - See LICENSE file for details

## Acknowledgments

Built with:
- [FastAPI](https://fastapi.tiangolo.com/) - Web framework
- [aiohttp](https://docs.aiohttp.org/) - Async HTTP client
- [uvicorn](https://www.uvicorn.org/) - ASGI server
- [PyYAML](https://pyyaml.org/) - YAML parser
- [Pydantic](https://pydantic.dev/) - Data validation
