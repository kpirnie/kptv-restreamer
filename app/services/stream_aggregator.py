#!/usr/bin/env python3
"""
Stream Aggregator Module

This module aggregates and groups streams from multiple sources into unified channels.
It handles source management, stream filtering, and grouping by stream name.

@package KPTV Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2025
"""

# fire up the imports
import asyncio, json, logging
from hashlib import sha256
from typing import Dict, List
from app.models import StreamInfo
from app.services.stream_filter import StreamFilter

# setup the logger
logger = logging.getLogger(__name__)

"""
Aggregates and groups streams from multiple sources

Combines streams from different sources under unified names for failover support.
"""
class StreamAggregator:

    """
    Initialize the StreamAggregator
    Sets up source tracking, filtering, and grouped stream storage.

    @param stream_filter: StreamFilter Filter instance for stream inclusion/exclusion
    """
    def __init__(self, stream_filter: StreamFilter):

        # setup the internals
        self.sources: Dict[str, any] = {}
        self.filter = stream_filter
        self.grouped_streams: Dict[str, List[StreamInfo]] = {}
        self.stream_variants: Dict[str, StreamInfo] = {}
        self.xtream_variants: Dict[str, str] = {}
        self._lock = asyncio.Lock()

    """
    Add a stream source
    Registers a new source to be aggregated.

    @param source: StreamSource Source instance to add
    @return None
    """
    def add_source(self, source):
        
        # hold the sources
        self.sources[source.config.name] = source
    
    """
    Refresh all sources and rebuild grouped streams
    Fetches latest stream data from all enabled sources and regroups them.

    @return None
    """
    async def refresh_all_sources(self):
        
        # setup the tasks to refresh the source
        tasks = []

        # loop over each source
        for source in self.sources.values():

            # of the source is marked enable append it to the source
            if source.config.enabled:
                tasks.append(source.refresh_streams())
        
        # gather up all tasks if there are any
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        # now rebould the grouping
        await self._rebuild_grouped_streams()
    
    """
    Rebuild grouped streams from all sources
    Aggregates streams by name from all enabled sources, applying filters.

    @return None
    """
    async def _rebuild_grouped_streams(self):
        
        # make sure we have a lock
        async with self._lock:

            # clear the initial groupings
            self.grouped_streams.clear()
            self.stream_variants.clear()
            self.xtream_variants.clear()
            seen_pairs = set()
            
            # for each source we have, in provider order
            for source in sorted(self.sources.values(), key=lambda s: s.config.order):

                # make sure it's actually enabled
                if not source.config.enabled:
                    continue
                
                # loop the streams in each source
                for stream in source.streams.values():

                    # prepend the source's prefix to the name before filtering and grouping
                    name = f"{source.config.stream_name_prefix}{stream.name}"

                    # check if it needs to be filtered
                    if self.filter.should_include_stream(stream, name):

                        # identify each distinct stream without exposing its upstream url
                        pair = (name, stream.url)
                        if pair in seen_pairs:
                            continue
                        seen_pairs.add(pair)
                        identity = json.dumps(pair).encode()
                        variant_id = f"variant-{sha256(identity).hexdigest()}"
                        self.stream_variants[variant_id] = stream

                        # now group create the new stream grouping if it's not already in the groups
                        if name not in self.grouped_streams:
                            self.grouped_streams[name] = []

                        # append the stream to the group
                        self.grouped_streams[name].append(stream)

            # assign numeric Xtream ids in a fixed order so collisions resolve consistently
            numeric_ids: Dict[str, str] = {}
            used_ids = set()
            max_id = 2**31 - 1
            for variant_id in sorted(self.stream_variants):
                digest = variant_id.removeprefix('variant-')
                numeric_id = int(digest[:8], 16) % max_id + 1
                while numeric_id in used_ids:
                    numeric_id = numeric_id % max_id + 1
                used_ids.add(numeric_id)
                numeric_ids[variant_id] = str(numeric_id)

            # keep the listings in provider order
            self.xtream_variants = {numeric_ids[variant_id]: variant_id for variant_id in self.stream_variants}
            
            # logging
            logger.info(f"Grouped {len(self.grouped_streams)} unique streams")
    
    """
    Get current grouped streams
    Returns a copy of the current stream groupings.

    @return dict: Dictionary mapping stream names to lists of StreamInfo objects
    """
    def get_grouped_streams(self) -> Dict[str, List[StreamInfo]]:

        # return the dict mapped groupings
        return self.grouped_streams.copy()
