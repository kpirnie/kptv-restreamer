#!/usr/bin/env python3
"""
Xtream Codes API Source Module

This module implements Xtream Codes API integration for fetching live streams,
VOD content, and series information from Xtream-compatible providers.

@package KPTV Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2025
"""

# setup the imports
import logging
from typing import List, Dict, Any
from urllib.parse import urlencode

from aiohttp import ClientResponse

from app.models import StreamInfo
from app.sources.base import StreamSource

# setup the logger
logger = logging.getLogger(__name__)

"""
XStream Codes API source

Fetches streams from Xtream Codes API providers including live, VOD, and series.
"""
class XtreamSource(StreamSource):
    
    """
    Initialize the XtreamSource
    
    Sets up API endpoint and authentication parameters.
    
    @param args: Positional arguments passed to parent class
    @param kwargs: Keyword arguments passed to parent class
    """
    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)
        self.api_url = f"{self.config.url}/player_api.php"
        self.base_url = self.config.url
        self.configured_epg_url = self.config.epg_url
        self.base_params = {
            'username': self.config.username,
            'password': self.config.password
        }
    
    """
    Fetch streams from Xtream API
    Retrieves user info, live streams, VOD streams, and series from the provider.
    
    @return list: List of StreamInfo objects from all Xtream API endpoints
    """
    async def _fetch_streams(self) -> List[StreamInfo]:

        # hold the streams
        streams = []

        # pick a reachable url for this refresh
        self.base_url = await self._pick_url()
        self.api_url = f"{self.base_url}/player_api.php"
        
        # Fetch user info first
        await self._fetch_user_info()
        
        # Fetch all stream types
        streams.extend(await self._fetch_live_streams())
        streams.extend(await self._fetch_vod_streams())
        streams.extend(await self._fetch_series_streams())
        
        # return them
        return streams
    
    """
    Fetch user information from Xtream API
    
    Retrieves user account details including expiration date.
    
    @return None
    """
    async def _fetch_user_info(self):

        # let's try to fetch
        try:

            # use our session to get the user data
            async with self.session.get(self.api_url, params=self.base_params) as resp:

                # log anything that isn't a usable response
                if resp.status not in (200, 206, 304):
                    logger.warning(f"{self.config.name}: user info returned HTTP {resp.status}")

                # if we have a valid response code
                if resp.status in (200, 206, 304):

                    # hold the data
                    user_data = await resp.json()

                    # make sure what we need is in the response, and then set it up
                    if 'user_info' in user_data:
                        self.config.exp_date = user_data['user_info'].get('exp_date', '9999999999')

        # whoopsie... log the exception and set a default expiry
        except Exception as e:
            logger.error(f"Failed to fetch user info: {type(e).__name__}")
            self.config.exp_date = '9999999999'

        # Build EPG URL
        self.config.epg_url = self.configured_epg_url or (
            f"{self.base_url}/xmltv.php?{urlencode(self.base_params)}"
        )


    """
    Fetch category names from Xtream API

    The stream lists usually only carry category ids, so this maps each id to its name.

    @param action: str API action for the category list
    @return dict: Category id to category name
    """
    async def _fetch_categories(self, action: str) -> Dict[str, str]:

        # setup the parameters
        params = self.base_params.copy()
        params['action'] = action

        # try to get the categories
        try:

            # utilize our session and get the categories
            async with self.session.get(self.api_url, params=params) as resp:

                # log anything that isn't a usable response
                if resp.status not in (200, 206, 304):
                    logger.warning(f"{self.config.name}: categories ({action}) returned HTTP {resp.status}")

                # make sure we have a valid response
                if resp.status in (200, 206, 304):

                    # we do, so hold the data
                    data = await resp.json()

                    # map the id to the name
                    if isinstance(data, list):
                        return {
                            str(cat.get('category_id', '')): cat.get('category_name', '')
                            for cat in data if isinstance(cat, dict)
                        }

        # whoopsie.. log the error
        except Exception as e:
            logger.error(f"Failed to fetch categories ({action}): {type(e).__name__}")

        # nothing to map
        return {}

    """
    Log the shape of an unexpected Xtream catalog response

    @param catalog: str Catalog name for the warning
    @param action: str Requested Xtream API action
    @param resp: ClientResponse HTTP response
    @param data: Any Decoded JSON response
    """
    def _log_unexpected_catalog(self, catalog: str, action: str, resp: ClientResponse, data: Any) -> None:

        # only log known field names and the types of their values
        shape = type(data).__name__
        if isinstance(data, dict):
            known_fields = (
                'data', 'results', 'items', 'streams', 'live_streams', 'vod_streams',
                'series', 'user_info', 'server_info', 'auth', 'status', 'error',
                'message', 'detail', 'stream_id', 'series_id', 'name',
            )
            fields = [f"{key}={type(data[key]).__name__}" for key in known_fields if key in data]
            numeric_keys = sum(key.isascii() and key.isdecimal() for key in data)
            shape = f"dict with {len(data)} keys ({numeric_keys} numeric), known fields: {', '.join(fields) or 'none'}"

            # this may be an account response, so only log recognized auth and account states
            user_info = data.get('user_info')
            if isinstance(user_info, dict):
                auth = str(user_info.get('auth', '')).lower()
                if auth in ('0', 'false'):
                    shape += ', auth=denied'
                elif auth in ('1', 'true'):
                    shape += ', auth=accepted'
                else:
                    shape += ', auth=unknown'

                status = str(user_info.get('status', '')).lower()
                if status in ('active', 'expired', 'disabled', 'banned', 'inactive'):
                    shape += f", account status={status}"

        # check the final action without logging the url or query values
        action_preserved = resp.url.query.get('action') == action
        logger.warning(
            f"Unexpected {catalog} response format from {self.config.name}: HTTP {resp.status}, "
            f"{shape}, redirects={len(resp.history)}, action preserved={action_preserved}"
        )

    """
    Fetch live streams from Xtream API
    
    Retrieves all available live TV channels from the provider.
    
    @return list: List of StreamInfo objects for live streams
    """
    async def _fetch_live_streams(self) -> List[StreamInfo]:

        # hold the streams
        streams = []
        
        # setup the parameters
        params = self.base_params.copy()
        params['action'] = 'get_live_streams'

        # grab the category names, since the stream list only has the ids
        categories = await self._fetch_categories('get_live_categories')
        
        # try to get all live streams
        try:
        
            # utilize our session and get all live streams
            async with self.session.get(self.api_url, params=params) as resp:
        
                # log anything that isn't a usable response
                if resp.status not in (200, 206, 304):
                    logger.warning(f"{self.config.name}: live streams returned HTTP {resp.status}")
                
                # make sure we have a valid response
                if resp.status in (200, 206, 304):

                    # we do, so hold the data
                    data = await resp.json()

                    # validate response is a list
                    if not isinstance(data, list):
                        self._log_unexpected_catalog('live streams', params['action'], resp, data)
                        return []

                    # for each stream item in the response
                    for stream in data:

                        # skip if not a dict
                        if not isinstance(stream, dict):
                            continue

                        # format the stream url
                        stream_url = f"{self.config.url}/live/{self.config.username}/{self.config.password}/{stream.get('stream_id', '')}.ts"
                        
                        # Get the base name and apply prefix/suffix
                        base_name = stream.get('name', '')
                        display_name = f"{self.config.stream_name_prefix}{base_name}{self.config.stream_name_suffix}"

                        # the stream list usually only has the category id, so look the name up
                        category_name = stream.get('category_name') or categories.get(str(stream.get('category_id', '')), '')

                        # append it all to the stream info
                        streams.append(StreamInfo(
                            name=base_name,
                            url=stream_url,
                            source_id=self.config.name,
                            category=category_name,
                            group=category_name,
                            logo=stream.get('stream_icon', ''),
                            stream_id=str(stream.get('stream_id', '')),
                            tvg_id=stream.get('epg_channel_id', ''),
                            tvg_name=base_name,
                            epg_channel_id=stream.get('epg_channel_id', ''),
                            parent_code=str(stream.get('parent_code', '')),
                            display_name=display_name
                        ))

        # whoopsie.. log the error
        except Exception as e:
            logger.error(f"Failed to fetch live streams: {type(e).__name__}")
        
        # return the streams
        return streams

    """
    Fetch VOD (Video on Demand) streams from Xtream API
    Retrieves all available movies and video content from the provider.
    
    @return list: List of StreamInfo objects for VOD content
    """
    async def _fetch_vod_streams(self) -> List[StreamInfo]:

        # hold the streams
        streams = []
        
        # hold the parameters
        params = self.base_params.copy()
        params['action'] = 'get_vod_streams'

        # grab the category names, since the stream list only has the ids
        categories = await self._fetch_categories('get_vod_categories')
        
        # try to get all vod streams
        try:

            # utilize our session and get all live streams
            async with self.session.get(self.api_url, params=params) as resp:

                # log anything that isn't a usable response
                if resp.status not in (200, 206, 304):
                    logger.warning(f"{self.config.name}: VOD streams returned HTTP {resp.status}")

                # make sure we have a valid response
                if resp.status in (200, 206, 304):
            
                    # we do, so hold the data
                    data = await resp.json()

                    # validate response is a list
                    if not isinstance(data, list):
                        self._log_unexpected_catalog('VOD streams', params['action'], resp, data)
                        return []

                    # loop the streams in the response
                    for stream in data:

                        # skip if not a dict
                        if not isinstance(stream, dict):
                            continue

                        # setup the stream URL
                        stream_url = f"{self.config.url}/movie/{self.config.username}/{self.config.password}/{stream.get('stream_id', '')}.mp4"
                        
                        # Get the base name and apply prefix/suffix
                        base_name = stream.get('name', '')
                        display_name = f"{self.config.stream_name_prefix}{base_name}{self.config.stream_name_suffix}"

                        # the stream list usually only has the category id, so look the name up
                        category_name = stream.get('category_name') or categories.get(str(stream.get('category_id', '')), '')

                        # append the stream data
                        streams.append(StreamInfo(
                            name=base_name,
                            url=stream_url,
                            source_id=self.config.name,
                            category=category_name,
                            group=category_name,
                            logo=stream.get('stream_icon', ''),
                            stream_id=str(stream.get('stream_id', '')),
                            tvg_name=base_name,
                            display_name=display_name
                        ))

        # whoopsie.. log the error
        except Exception as e:
            logger.error(f"Failed to fetch VOD streams: {type(e).__name__}")
        
        # return the streams
        return streams

    """
    Fetch season and episode information from Xtream API

    @param series_id: str Original provider series identifier
    @return dict: Series information, seasons, and episodes
    """
    async def fetch_series_info(self, series_id: str) -> Dict[str, Any]:

        # setup the parameters
        params = self.base_params.copy()
        params['action'] = 'get_series_info'
        params['series_id'] = series_id

        # acquire a provider connection
        if self.connection_manager:
            if not await self.connection_manager.acquire_connection(self.config.name):
                return {}

        try:

            # fetch the series information
            async with self.session.get(self.api_url, params=params) as resp:

                if resp.status != 200:
                    logger.warning(f"{self.config.name}: series info returned HTTP {resp.status}")
                    return {}

                # validate the response
                data = await resp.json()

                if isinstance(data, dict) and isinstance(data.get('episodes'), (dict, list)):
                    return data

        except Exception as e:
            logger.error(f"{self.config.name}: failed to fetch series info ({type(e).__name__})")

        finally:

            # release the provider connection
            if self.connection_manager:
                await self.connection_manager.release_connection(self.config.name)

        return {}

    """
    Fetch series from Xtream API
    
    Retrieves all available TV series from the provider.
    
    @return list: List of StreamInfo objects for series content
    """
    async def _fetch_series_streams(self) -> List[StreamInfo]:
    
        # hold the streams
        streams = []
        
        # setup the parameters
        params = self.base_params.copy()
        params['action'] = 'get_series'

        # grab the category names, since the series list only has the ids
        categories = await self._fetch_categories('get_series_categories')
        
        # try to get all series streams
        try:

            # utilize our session and get all live streams
            async with self.session.get(self.api_url, params=params) as resp:

                # log anything that isn't a usable response
                if resp.status not in (200, 206, 304):
                    logger.warning(f"{self.config.name}: series returned HTTP {resp.status}")

                # make sure we have a valid response
                if resp.status in (200, 206, 304):

                    # we do, so hold the data
                    data = await resp.json()

                    # validate response is a list
                    if not isinstance(data, list):
                        self._log_unexpected_catalog('series', params['action'], resp, data)
                        return []

                    # loop the streams in the response
                    for series in data:

                        # skip if not a dict
                        if not isinstance(series, dict):
                            continue

                        # setup the necessary data
                        series_id = series.get('series_id', '')
                        series_name = series.get('name', '')
                        
                        # Get the base name and apply prefix/suffix
                        base_name = f"{series_name} (Series)"
                        display_name = f"{self.config.stream_name_prefix}{series_name}{self.config.stream_name_suffix} (Series)"

                        # the series list usually only has the category id, so look the name up
                        category_name = series.get('category_name') or categories.get(str(series.get('category_id', '')), '')

                        # append to our stream info
                        streams.append(StreamInfo(
                            name=base_name,
                            url=f"{self.config.url}/series/{self.config.username}/{self.config.password}/{series_id}.ts",
                            source_id=self.config.name,
                            category=category_name,
                            group=category_name,
                            logo=series.get('cover', ''),
                            stream_id=str(series_id),
                            tvg_name=series_name,
                            display_name=display_name
                        ))

        # whoopsie.. log the error
        except Exception as e:
            logger.error(f"Failed to fetch series: {type(e).__name__}")
        
        # return the streams
        return streams
