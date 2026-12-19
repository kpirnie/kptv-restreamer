#!/usr/bin/env python3
"""
Xtream Codes API Routes Module - FIXED VERSION

This module provides Xtream Codes API compatibility endpoints for the KPTV Restreamer.
It implements the standard Xtream Codes API interface for IPTV player compatibility.

@package KPTV Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2025
"""

# setup the imports
import logging, hashlib, hmac
from fastapi import APIRouter, HTTPException, Request, Query
from typing import Optional
from app.services.episode_store import EpisodeStore
from app.models import StreamInfo

# setup the logger
logger = logging.getLogger(__name__)

# setup the router
router = APIRouter()

# initialize persistent episode storage
episode_store = EpisodeStore()

"""
Build a stable category ID
Derived from the category name, so it survives restarts and doesn't collide.

@param name: str Category name
@return str: Category ID
"""
def get_category_id(name: str) -> str:
    return str(int.from_bytes(hashlib.blake2b(name.encode('utf-8'), digest_size=6).digest(), 'big'))


"""
Limit a stream listing to one category

@param items: list Stream listing in Xtream format
@param category_id: str Category ID to keep, or None for everything
@return list: Listing limited to the category
"""
def filter_by_category(items: list, category_id: Optional[str]) -> list:
    if not category_id:
        return items
    return [item for item in items if item.get("category_id") == category_id]

"""
Get restreamer instance from application state

@param request: Request FastAPI request object
@return StreamRestreamer: Restreamer instance from app state
"""
def get_restreamer(request: Request):
    """Get restreamer instance from app state"""
    return request.app.state.restreamer

"""
Check Xtream API authentication credentials

@param restreamer: StreamRestreamer Restreamer instance
@param username: str Username for authentication
@param password: str Password for authentication
@return bool: True if authentication successful or disabled
"""
def check_auth(restreamer, username: str, password: str) -> bool:
    """Check if credentials are valid"""
    auth = restreamer.config.xtream_auth
    if not auth.enabled:
        return True
    if auth.primary_enabled and isinstance(auth.username, str) and hmac.compare_digest(
            username.encode(), auth.username.encode()):
        expected = auth.password
    else:
        expected = auth.additional_users.get(username)
    return isinstance(expected, str) and hmac.compare_digest(password.encode(), expected.encode())

"""
Xtream Codes API endpoint

Main API endpoint that handles all Xtream Codes API actions including
stream listings, categories, and user information.

@param request: Request FastAPI request object
@param username: str Xtream API username
@param password: str Xtream API password
@param action: str API action to perform
@param category_id: str Optional category to limit stream listings to
@return dict: Response data based on requested action
@throws HTTPException: 503 if service not initialized, 401 if auth failed
"""
@router.get("/player_api.php")
async def player_api(
    request: Request,
    username: Optional[str] = Query(None),
    password: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    category_id: Optional[str] = Query(None),
    series_id: Optional[str] = Query(None)
):
    """Xtream Codes API endpoint"""
    restreamer = get_restreamer(request)
    if not restreamer:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    # Authentication check
    if not username or not password:
        raise HTTPException(status_code=401, detail="Missing credentials")
    
    if not check_auth(restreamer, username, password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if action == "get_live_streams":
        return filter_by_category(await get_live_streams(restreamer), category_id)
    elif action == "get_vod_streams":
        return filter_by_category(await get_vod_streams(restreamer), category_id)
    elif action == "get_series":
        return filter_by_category(await get_series(restreamer), category_id)
    elif action == "get_series_info":
        if not series_id:
            raise HTTPException(status_code=400, detail="Missing series ID")
        return await get_series_info(restreamer, series_id)
    elif action == "get_live_categories":
        return await get_live_categories(restreamer)
    elif action == "get_vod_categories":
        return await get_vod_categories(restreamer)
    elif action == "get_series_categories":
        return await get_series_categories(restreamer)
    else:
        # Return user info when no action specified
        return get_user_info(restreamer, username)

def get_stream_type(stream: StreamInfo) -> str:
    """Classify a stream consistently for Xtream listings and playback."""
    path = stream.url.split("?", 1)[0].lower()
    if "(Series)" in stream.name or "/series/" in path:
        return "series"
    if "/movie/" in path or path.endswith((".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm")):
        return "vod"
    return "live"


"""
Get all live streams in Xtream format

Returns live streams formatted for Xtream Codes API compatibility.
Exports each distinct upstream stream.

@param restreamer: StreamRestreamer Restreamer instance
@return list: Formatted live streams data
"""
async def get_live_streams(restreamer):
    """Get all live streams in Xtream format"""
    streams = []
    
    for xtream_stream_id, variant_id in restreamer.aggregator.xtream_variants.items():
        primary_stream = restreamer.aggregator.stream_variants[variant_id]
        name = primary_stream.name

        # Use the display_name from the stream (already has prefix/suffix applied)
        display_name = primary_stream.display_name if primary_stream.display_name else name

        if get_stream_type(primary_stream) == "live":
            streams.append({
                "num": len(streams) + 1,
                "name": display_name,
                "stream_type": "live",
                "stream_id": int(xtream_stream_id),
                "stream_icon": primary_stream.logo or "",
                "epg_channel_id": primary_stream.epg_channel_id or "",
                "added": "0",
                "category_name": primary_stream.group or "Uncategorized",
                "category_id": get_category_id(primary_stream.group or "Uncategorized"),
                "series_no": None,
                "live": "1",
                "container_extension": "ts",
                "custom_sid": "",
                "tv_archive": 0,
                "direct_source": "",
                "tv_archive_duration": 0
            })
    
    return streams

"""
Get all VOD streams in Xtream format

Returns video-on-demand streams formatted for Xtream Codes API.
Exports each distinct upstream stream.

@param restreamer: StreamRestreamer Restreamer instance
@return list: Formatted VOD streams data
"""
async def get_vod_streams(restreamer):
    """Get all VOD streams in Xtream format"""
    streams = []
    
    for xtream_stream_id, variant_id in restreamer.aggregator.xtream_variants.items():
        primary_stream = restreamer.aggregator.stream_variants[variant_id]
        name = primary_stream.name

        # Use the display_name from the stream (already has prefix/suffix applied)
        display_name = primary_stream.display_name if primary_stream.display_name else name
        
        if get_stream_type(primary_stream) == "vod":
            streams.append({
                "num": len(streams) + 1,
                "name": display_name,
                "stream_type": "movie",
                "stream_id": int(xtream_stream_id),
                "stream_icon": primary_stream.logo or "",
                "rating": "0",
                "rating_5based": 0,
                "added": "0",
                "category_name": primary_stream.group or "Uncategorized",
                "category_id": get_category_id(primary_stream.group or "Uncategorized"),
                "container_extension": "mp4",
                "custom_sid": "",
                "direct_source": ""
            })
    
    return streams

"""
Get all series in Xtream format

Returns series content formatted for Xtream Codes API.
Exports each distinct upstream stream.

@param restreamer: StreamRestreamer Restreamer instance
@return list: Formatted series data
"""
async def get_series(restreamer):
    """Get all series in Xtream format"""
    series = []
    
    for xtream_stream_id, variant_id in restreamer.aggregator.xtream_variants.items():
        primary_stream = restreamer.aggregator.stream_variants[variant_id]
        name = primary_stream.name
        
        if get_stream_type(primary_stream) == "series":
            
            # Use the display_name from the stream (already has prefix/suffix applied)
            # Remove the " (Series)" suffix that was added during fetch
            if primary_stream.display_name:
                display_name = primary_stream.display_name.replace(" (Series)", "")
            else:
                display_name = name.replace(" (Series)", "")
                
            series.append({
                "num": len(series) + 1,
                "name": display_name,
                "series_id": int(xtream_stream_id),
                "cover": primary_stream.logo or "",
                "plot": "",
                "cast": "",
                "director": "",
                "genre": primary_stream.group or "Uncategorized",
                "releaseDate": "",
                "last_modified": "0",
                "rating": "0",
                "rating_5based": 0,
                "backdrop_path": [],
                "youtube_trailer": "",
                "episode_run_time": "0",
                "category_id": get_category_id(primary_stream.group or "Uncategorized"),
                "category_name": primary_stream.group or "Uncategorized"
            })
    
    return series

"""
Generate a stable episode identifier

@param source_id: str Provider source identifier
@param series_id: str Original provider series identifier
@param episode_id: str Original provider episode identifier
@return str: Unique episode identifier
"""
def get_episode_id(source_id: str, series_id: str, episode_id: str) -> str:

    # generate a stable identifier across providers and restarts
    value = f"{source_id}:{series_id}:{episode_id}"
    return hashlib.sha256(value.encode('utf-8')).hexdigest()

"""
Get series information from an upstream Xtream provider

@param restreamer: StreamRestreamer Restreamer instance
@param series_id: str Requested series identifier
@return dict: Series information, seasons, and episodes
"""
async def get_series_info(restreamer, series_id: str):

    # resolve the requested series variant
    variant_id = restreamer.aggregator.xtream_variants.get(series_id, series_id)
    variant = restreamer.aggregator.stream_variants.get(variant_id)

    if variant is None or get_stream_type(variant) != "series":
        raise HTTPException(status_code=404, detail="Series not found")

    # preserve the selected provider
    for stream_list in [[variant]]:

        # try each provider in the series group
        for stream in stream_list:

            source = restreamer.aggregator.sources.get(stream.source_id)

            if not source or not hasattr(source, 'fetch_series_info') or not stream.stream_id:
                continue

            # retrieve the upstream episode information
            data = await source.fetch_series_info(str(stream.stream_id))

            if data.get('episodes'):
                # hold the episode mappings for batch storage
                mappings = []

                # normalize the season collection
                seasons = data['episodes']
                if isinstance(seasons, dict):
                    seasons = seasons.values()

                # map each episode to its upstream provider
                for episodes in seasons:

                    if not isinstance(episodes, list):
                        continue

                    for episode in episodes:

                        if not isinstance(episode, dict):
                            continue

                        original_id = str(episode.get('id') or '')

                        if not original_id:
                            continue

                        episode_id = get_episode_id(
                            stream.source_id,
                            str(stream.stream_id),
                            original_id
                        )

                        # retain the original provider information
                        mappings.append((
                            episode_id,
                            stream.source_id,
                            str(stream.stream_id),
                            original_id,
                            episode.get('container_extension') or 'mkv'
                        ))

                        # expose our identifier without upstream credentials
                        episode['id'] = episode_id
                        episode['direct_source'] = ''

                # persist the episode mappings
                episode_store.save(mappings)

                return data

        raise HTTPException(status_code=502, detail="Unable to retrieve series information")


"""
Get all live stream categories

Returns live stream categories for Xtream Codes API.

@param restreamer: StreamRestreamer Restreamer instance
@return list: Live stream categories
"""
async def get_live_categories(restreamer):
    """Get all live stream categories"""
    categories = {}
    
    for primary_stream in restreamer.aggregator.stream_variants.values():
        if get_stream_type(primary_stream) == "live":
            category = primary_stream.group or "Uncategorized"
            if category not in categories:
                categories[category] = {
                    "category_id": get_category_id(category),
                    "category_name": category,
                    "parent_id": 0
                }
    
    return list(categories.values())

"""
Get all VOD categories

Returns video-on-demand categories for Xtream Codes API.

@param restreamer: StreamRestreamer Restreamer instance
@return list: VOD categories
"""
async def get_vod_categories(restreamer):
    """Get all VOD categories"""
    categories = {}
    
    for primary_stream in restreamer.aggregator.stream_variants.values():
        if get_stream_type(primary_stream) == "vod":
            category = primary_stream.group or "Uncategorized"
            if category not in categories:
                categories[category] = {
                    "category_id": get_category_id(category),
                    "category_name": category,
                    "parent_id": 0
                }
    
    return list(categories.values())

"""
Get all series categories

Returns series categories for Xtream Codes API.

@param restreamer: StreamRestreamer Restreamer instance
@return list: Series categories
"""
async def get_series_categories(restreamer):
    """Get all series categories"""
    categories = {}
    
    for primary_stream in restreamer.aggregator.stream_variants.values():
        if get_stream_type(primary_stream) == "series":
            category = primary_stream.group or "Uncategorized"
            if category not in categories:
                categories[category] = {
                    "category_id": get_category_id(category),
                    "category_name": category,
                    "parent_id": 0
                }
    
    return list(categories.values())

"""
Get Xtream API user information

Returns user and server information for Xtream Codes API.

@param restreamer: StreamRestreamer Restreamer instance
@return dict: User and server information
"""
def get_user_info(restreamer, username: str | None = None):

    # preserve the legacy response and identify additional users when auth is enabled
    auth = restreamer.config.xtream_auth
    if auth.enabled and username in auth.additional_users:
        account_name, account_password = username, auth.additional_users[username]
    else:
        account_name, account_password = auth.username, auth.password

    # Get exp_date from first available Xtream source
    exp_date = "9999999999"
    for source_name, source in restreamer.aggregator.sources.items():
        if hasattr(source.config, 'exp_date') and source.config.exp_date:
            exp_date = source.config.exp_date
            break

    return {
        "user_info": {
            "username": account_name,
            "password": account_password,
            "message": "Welcome to KPTV Restreamer",
            "auth": 1,
            "status": "Active",
            "exp_date": exp_date,
            "is_trial": "0",
            "active_cons": "0",
            "created_at": "0",
            "max_connections": str(restreamer.config.max_total_connections),
            # the live route forwards transport stream data without generating HLS playlists
            "allowed_output_formats": ["ts"]
        },
        "server_info": {
            "url": restreamer.config.public_url,
            "port": str(restreamer.config.bind_port),
            "https_port": "",
            "server_protocol": "http",
            "rtmp_port": "",
            "timezone": "UTC",
            "timestamp_now": 0,
            "time_now": ""
        }
    }

"""
Stream live content via Xtream format URL

FIXED: Now properly resolves Xtream stream IDs

@param username: str Xtream API username
@param password: str Xtream API password
@param stream_id: str Stream identifier (Xtream ID)
@param ext: str File extension (ts, m3u8, etc)
@param request: Request FastAPI request object
@return StreamingResponse: Stream content
@throws HTTPException: 503 if service not initialized, 401 if auth failed
"""
@router.get("/live/{username}/{password}/{stream_id}.{ext}")
async def stream_live(
    username: str,
    password: str,
    stream_id: str,
    ext: str,
    request: Request
):
    """Stream live content via Xtream format URL"""
    restreamer = get_restreamer(request)
    if not restreamer:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    if not check_auth(restreamer, username, password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Find the stream by original Xtream ID
    internal_stream_id = await find_internal_stream_id(restreamer, stream_id, "live")
    if not internal_stream_id:
        raise HTTPException(status_code=404, detail=f"Stream {stream_id} not found")
    
    return await restreamer.stream_content(internal_stream_id, request.client.host if request.client else "")

"""
Stream VOD content via Xtream format URL

FIXED: Now properly resolves Xtream stream IDs

@param username: str Xtream API username
@param password: str Xtream API password
@param stream_id: str Stream identifier (Xtream ID)
@param ext: str File extension
@param request: Request FastAPI request object
@return StreamingResponse: Stream content
@throws HTTPException: 503 if service not initialized, 401 if auth failed
"""
@router.get("/movie/{username}/{password}/{stream_id}.{ext}")
async def stream_movie(
    username: str,
    password: str,
    stream_id: str,
    ext: str,
    request: Request
):
    """Stream VOD content via Xtream format URL"""
    restreamer = get_restreamer(request)
    if not restreamer:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    if not check_auth(restreamer, username, password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Find the stream by original Xtream ID
    internal_stream_id = await find_internal_stream_id(restreamer, stream_id, "vod")
    if not internal_stream_id:
        raise HTTPException(status_code=404, detail=f"Stream {stream_id} not found")
    
    return await restreamer.stream_content(internal_stream_id, request.client.host if request.client else "")

"""
Stream series content via Xtream format URL

FIXED: Now properly resolves Xtream stream IDs

@param username: str Xtream API username
@param password: str Xtream API password
@param stream_id: str Stream identifier (Xtream ID)
@param ext: str File extension
@param request: Request FastAPI request object
@return StreamingResponse: Stream content
@throws HTTPException: 503 if service not initialized, 401 if auth failed
"""
@router.get("/series/{username}/{password}/{stream_id}.{ext}")
async def stream_series(
    username: str,
    password: str,
    stream_id: str,
    ext: str,
    request: Request
):
    """Stream series content via Xtream format URL"""
    restreamer = get_restreamer(request)
    if not restreamer:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    if not check_auth(restreamer, username, password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # resolve the persistent episode mapping
    mapping = episode_store.get(stream_id)

    if mapping is not None:

        # resolve the original provider
        source = restreamer.aggregator.sources.get(mapping['source_id'])

        if source is None or not source.config.enabled:
            raise HTTPException(status_code=404, detail="Episode source unavailable")

        # verify the parent series is still available and permitted
        parent = next((
            stream for stream in restreamer.aggregator.stream_variants.values()
            if stream.source_id == mapping['source_id']
            and str(stream.stream_id) == mapping['series_id']
            and get_stream_type(stream) == "series"
        ), None)

        if parent is None:
            raise HTTPException(status_code=404, detail="Episode series unavailable")

        # validate the stored upstream identifiers
        episode_id = mapping['episode_id']
        extension = mapping['extension']

        if not episode_id or not all(c.isascii() and (c.isalnum() or c in '-_') for c in episode_id):
            raise HTTPException(status_code=502, detail="Invalid upstream episode identifier")

        if not extension or not extension.isascii() or not extension.isalnum():
            raise HTTPException(status_code=502, detail="Invalid episode extension")

        # construct the upstream episode stream
        episode = StreamInfo(
            name=f"{parent.name} - Episode {episode_id}",
            url=f"{source.config.url.rstrip('/')}/series/{source.config.username}/{source.config.password}/{episode_id}.{extension}",
            source_id=mapping['source_id'],
            stream_id=episode_id
        )

        # utilize the existing stream service
        return await restreamer.stream_service.stream_content(
            stream_id,
            request.client.host if request.client else "",
            episode,
            request.headers.get("range")
        )
    
    # Find the stream by original Xtream ID
    internal_stream_id = await find_internal_stream_id(restreamer, stream_id, "series")
    if not internal_stream_id:
        raise HTTPException(status_code=404, detail=f"Stream {stream_id} not found")
    
    return await restreamer.stream_content(internal_stream_id, request.client.host if request.client else "")

"""
Find internal stream ID from Xtream stream ID

Helper function to map Xtream stream IDs back to internal IDs

@param restreamer: StreamRestreamer instance
@param xtream_id: str Original Xtream stream ID
@param stream_type: str Type of stream (live, vod, series)
@return str: Internal stream ID or None if not found
"""
async def find_internal_stream_id(restreamer, xtream_id: str, stream_type: str) -> Optional[str]:
    """Map Xtream stream ID to internal stream ID"""
    variant_id = restreamer.aggregator.xtream_variants.get(xtream_id, xtream_id)
    variant = restreamer.aggregator.stream_variants.get(variant_id)
    if variant is not None:
        return variant_id if get_stream_type(variant) == stream_type else None

    grouped_streams = restreamer.aggregator.get_grouped_streams()
    
    for name, stream_list in grouped_streams.items():
        for stream in stream_list:
            # Check if this stream has the matching Xtream ID
            if stream.stream_id == xtream_id:
                # Verify it's the right type
                if stream_type == "live" and "(Series)" not in name and not any(ext in stream.url.lower() for ext in ['.mp4', '.mkv', '.avi']):
                    return await restreamer.name_mapper.get_stream_id(name)
                elif stream_type == "vod" and any(ext in stream.url.lower() for ext in ['.mp4', '.mkv', '.avi']):
                    return await restreamer.name_mapper.get_stream_id(name)
                elif stream_type == "series" and "(Series)" in name:
                    return await restreamer.name_mapper.get_stream_id(name)
    
    # If no Xtream ID match found, try treating it as an internal ID (for non-Xtream sources)
    # This maintains compatibility with M3U sources
    return xtream_id
