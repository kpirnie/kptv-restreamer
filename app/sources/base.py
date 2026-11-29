#!/usr/bin/env python3
"""
Base Stream Source Module

This module defines the abstract base class for all stream sources.
It provides common functionality for refresh timing and stream management.

@package KPTV Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2025
"""

# setup the imports
import asyncio, logging, aiohttp
from datetime import datetime
from typing import Dict, List
from urllib.parse import urlparse
from app.models import StreamInfo, SourceConfig

# setup the logger
logger = logging.getLogger(__name__)

"""
Base class for stream sources

Provides common functionality for source management, refresh logic, and stream storage.
"""
class StreamSource:
   
    """
    Initialize the StreamSource
    Sets up source configuration, HTTP session, and stream storage.

    @param config: SourceConfig Source configuration object
    @param session: aiohttp.ClientSession HTTP session for requests
    """
    def __init__(self, config: SourceConfig, session: aiohttp.ClientSession, connection_manager=None):

        # setup the internals
        self.config = config
        self.session = session
        self.connection_manager = connection_manager
        self.streams: Dict[tuple, StreamInfo] = {}
        self.last_refresh = None
        self._refresh_lock = asyncio.Lock()
        self._fetch_index = 0
        self._stream_index = 0
    
    """
    Check if source needs refreshing
    Determines if enough time has elapsed since last refresh based on refresh interval.

    @return bool: True if refresh is needed, False otherwise
    """
    async def should_refresh(self) -> bool:
        
        # if we have not refreshed yet, return true
        if self.last_refresh is None:
            return True
        
        # check the last refresh time and return the comparison
        elapsed = datetime.now() - self.last_refresh
        return elapsed.total_seconds() >= self.config.refresh_interval
    
    """
    Refresh stream list from source
    Fetches latest streams if refresh interval has elapsed, updates internal storage.

    @return bool: True if refresh successful, False on error
    """
    async def refresh_streams(self, force: bool = False) -> bool:
        
        # do we have a look
        async with self._refresh_lock:
            if not force and not await self.should_refresh():
                return True
            
            # Acquire connection for API/playlist fetch
            if self.connection_manager:
                
                # try to acquire a connection
                acquired = await self.connection_manager.acquire_connection(self.config.name)
                
                # if we don't have one, we've reached the limit... log it and return false
                if not acquired:
                    logger.warning(f"Cannot refresh {self.config.name}: connection limit reached")
                    return False
            
            # try to fetch the streams with timeout
            try:

                # hold the streams with a 60 second timeout
                streams = await asyncio.wait_for(self._fetch_streams(), timeout=60)

                # an empty result means the fetch failed, so keep what we have and retry next cycle
                if not streams:
                    logger.warning(f"No streams returned from {self.config.name}, keeping the previous list")
                    return False
                    
                self.streams = {(s.name, s.url): s for s in streams}
                self.last_refresh = datetime.now()
                
                # log it and return true
                logger.info(f"Refreshed {len(self.streams)} streams from {self.config.name}")
                return True
            
            # timeout fetching streams
            except asyncio.TimeoutError:
                logger.error(f"Timeout fetching streams from {self.config.name}")
                return False
            
            # whoops... there was an exception, and return false
            except Exception as e:
                logger.error(f"Failed to refresh streams from {self.config.name}: {type(e).__name__}")
                return False
            
            # when all is said and done...
            finally:

                # Release connection after fetch
                if self.connection_manager:
                    await self.connection_manager.release_connection(self.config.name)

    """
    Fetch streams from source (implemented by subclasses)
    Abstract method to be implemented by concrete source types.

    @return list: List of StreamInfo objects
    @throws NotImplementedError: Must be implemented by subclasses
    """
    async def _fetch_streams(self) -> List[StreamInfo]:
        """Fetch streams from source (implemented by subclasses)"""
        raise NotImplementedError


    """
    Pick a reachable URL for fetching
    Rotates through the configured URLs round-robin, failing over to the next
    one on DNS lookup or connect failures.

    @return str: First reachable URL, or the first in rotation if none are
    """
    async def _pick_url(self) -> str:

        # grab the urls and rotate to where we are
        urls = self.config.urls or [self.config.url]
        start = self._fetch_index % len(urls)
        self._fetch_index += 1
        rotated = urls[start:] + urls[:start]

        # a single url needs no checking
        if len(rotated) == 1:
            return rotated[0]

        # try each one until we find one that resolves and connects
        for url in rotated:
            if await self._is_reachable(url):
                return url
            logger.warning(f"{self.config.name}: upstream URL unreachable, trying next URL")

        # nothing worked, hand back the first so the normal error handling logs it
        logger.error(f"{self.config.name}: no reachable URLs")
        return rotated[0]

    """
    Check that a URL's host resolves and accepts a connection

    @param url: str URL to check
    @return bool: True if reachable, False on DNS or connect failure
    """
    async def _is_reachable(self, url: str) -> bool:

        # work out the host and port
        parsed = urlparse(url)
        if not parsed.hostname:
            return False
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)

        # a plain tcp connect covers the dns lookup too
        try:
            _, writer = await asyncio.wait_for(asyncio.open_connection(parsed.hostname, port), timeout=10)
            writer.close()
            await writer.wait_closed()
            return True
        except (OSError, asyncio.TimeoutError):
            return False

    """
    Build the round-robin URL list for a stream
    Re-points a stream built from the primary URL at each configured URL,
    starting at the next one in rotation.

    @param stream_url: str Stream URL built from the primary URL
    @param advance: bool Move the rotation on, False to just peek
    @return list: Candidate stream URLs in the order to try them
    """
    def get_stream_urls(self, stream_url: str, advance: bool = True) -> List[str]:

        # only streams built from the primary url can be re-pointed
        urls = self.config.urls
        if len(urls) < 2 or not stream_url.startswith(self.config.url):
            return [stream_url]

        # swap the base for each url, starting at the next in rotation
        path = stream_url[len(self.config.url):]
        start = self._stream_index % len(urls)
        if advance:
            self._stream_index += 1
        return [urls[(start + i) % len(urls)] + path for i in range(len(urls))]
