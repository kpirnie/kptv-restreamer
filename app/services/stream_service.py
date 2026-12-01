#!/usr/bin/env python3
"""
Stream Service Module

This module handles stream processing and delivery to clients.
It manages playlist generation, stream resolution, failover logic, and content streaming.

@package KPTV Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2025
"""

# setup the imports
import logging, asyncio
import aiohttp
import secrets, time
from contextlib import aclosing
from typing import Optional
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from app.models import AppConfig
from app.models import StreamInfo
from app.services import (
    ConnectionManager,
    StreamCache,
    StreamNameMapper,
    StreamAggregator
)

# setup the logger
logger = logging.getLogger(__name__)

"""
Handles stream processing and delivery

Manages stream resolution, failover, caching, and delivery to clients.
"""
class StreamService:
    
    """
    Initialize the StreamService
    Sets up all service dependencies for stream processing and delivery.

    @param config: AppConfig Application configuration
    @param session: aiohttp.ClientSession HTTP session
    @param connection_manager: ConnectionManager Connection limit manager
    @param stream_cache: StreamCache Stream caching manager
    @param name_mapper: StreamNameMapper Stream ID mapper
    @param aggregator: StreamAggregator Stream aggregator
    """
    def __init__(
        self,
        config: AppConfig,
        session,
        connection_manager: ConnectionManager,
        stream_cache: StreamCache,
        name_mapper: StreamNameMapper,
        aggregator: StreamAggregator
    ):
        
        # setup the internals
        self.config = config
        self.session = session
        self.connection_manager = connection_manager
        self.stream_cache = stream_cache
        self.name_mapper = name_mapper
        self.aggregator = aggregator
        self.clients: dict[str, dict] = {}
        self.bytes_sent = 0
    
    """
    Generate M3U8 playlist of all grouped streams
    Creates unified M3U8 playlist with all available streams and metadata.

    @return str: M3U8 playlist content
    """
    async def get_m3u8_playlist(self) -> str:
        
        # set the first line that we need to output
        lines = [f'#EXTM3U url-tvg="{self.config.public_url.rstrip("/")}/epg.xml"']
        
        # export every distinct upstream stream
        for stream_id, primary_stream in self.aggregator.stream_variants.items():
            name = primary_stream.name

            # Use the display_name from the stream (already has prefix/suffix applied)
            display_name = primary_stream.display_name or name
            
            # start up the ext-inf string line
            extinf = f'#EXTINF:-1'
            if primary_stream.tvg_id:
                extinf += f' tvg-id="{primary_stream.tvg_id}"'
            if primary_stream.tvg_name:
                extinf += f' tvg-name="{primary_stream.tvg_name}"'
            if primary_stream.tvg_language:
                extinf += f' tvg-language="{primary_stream.tvg_language}"'
            if primary_stream.tvg_country:
                extinf += f' tvg-country="{primary_stream.tvg_country}"'
            if primary_stream.tvg_url:
                extinf += f' tvg-url="{primary_stream.tvg_url}"'
            if primary_stream.group:
                extinf += f' group-title="{primary_stream.group}"'
            if primary_stream.logo:
                extinf += f' tvg-logo="{primary_stream.logo}"'
            if primary_stream.radio:
                extinf += f' radio="{primary_stream.radio}"'
            if primary_stream.aspect_ratio:
                extinf += f' aspect-ratio="{primary_stream.aspect_ratio}"'
            if primary_stream.audio_track:
                extinf += f' audio-track="{primary_stream.audio_track}"'
            
            # now we need to append the name
            extinf += f', {display_name}'
            
            # append it to our list
            lines.append(extinf)
            
            # grab our stream id and the full url
            full_url = f"{self.config.public_url.rstrip('/')}/stream/{stream_id}"
            
            # append the streams url line
            lines.append(full_url)
        
        # return all lines
        return '\n'.join(lines)
    
    """
    Resolve stream ID to stream name
    Looks up stream name from ID, falling back to full search if needed.

    @param stream_id: str Stream identifier to resolve
    @return str: Resolved stream name
    @throws HTTPException: 404 if stream ID not found
    """
    async def resolve_stream_name(self, stream_id: str) -> str:
        """Resolve stream ID to stream name"""
        stream_name = await self.name_mapper.get_stream_name(stream_id)
        if not stream_name:
            grouped_streams = self.aggregator.get_grouped_streams()
            for name in grouped_streams.keys():
                test_id = await self.name_mapper.get_stream_id(name)
                if test_id == stream_id:
                    stream_name = name
                    break
            
            if not stream_name:
                raise HTTPException(status_code=404, detail=f"Stream ID '{stream_id}' not found")
        
        return stream_name
    
    """
    Get target streams for a given stream name
    Retrieves all source streams for the specified stream name.

    @param stream_name: str Name of stream to retrieve
    @return tuple: (target_streams, resolved_stream_name)
    @throws HTTPException: 404 if stream not found
    """
    def get_target_streams(self, stream_name: str):
        """Get target streams for a given stream name"""
        grouped_streams = self.aggregator.get_grouped_streams()
        target_streams = grouped_streams.get(stream_name)
        
        if target_streams is None:
            stream_name_lower = stream_name.lower()
            for name, streams in grouped_streams.items():
                if name.lower() == stream_name_lower:
                    target_streams = streams
                    stream_name = name
                    break
            
            if target_streams is None:
                raise HTTPException(status_code=404, detail=f"Stream '{stream_name}' not found")
        
        return target_streams, stream_name
    
    """
    Sort streams by source availability
    Orders streams prioritizing sources with most available connections.

    @param streams: list List of StreamInfo objects to sort
    @return list: Sorted list of streams
    """
    def sort_streams_by_availability(self, streams):
        """Sort streams by source availability"""
        def get_source_availability(stream):
            source_id = stream.source_id
            return self.connection_manager.source_limits.get(source_id, 5) - \
                   self.connection_manager.source_connections.get(source_id, 0)
        
        indexed_streams = [(i, stream) for i, stream in enumerate(streams)]
        source_orders = {s.name: s.order for s in self.config.sources}
        indexed_streams.sort(key=lambda x: (source_orders.get(x[1].source_id, 0), -get_source_availability(x[1]), x[0]))
        return [stream for _, stream in indexed_streams]


    """
    Get the candidate URLs for a stream
    Expands a stream into one URL per configured provider URL, in round-robin order.

    @param stream: StreamInfo Stream to expand
    @param advance: bool Move the provider's rotation on
    @return list: URLs to try, in order
    """
    def _get_stream_urls(self, stream, advance: bool = True):

        # no source means nothing to rotate
        source = self.aggregator.sources.get(stream.source_id)
        if not source:
            return [stream.url]

        # let the source build the rotated urls
        return source.get_stream_urls(stream.url, advance)
    
    """
    Stream content using cache
    Resolves stream, handles failover, and delivers cached stream to client.

    @param stream_id: str Stream identifier to stream
    @return StreamingResponse: Streaming response with content
    @throws HTTPException: 503 if all sources fail, 404 if stream not found
    """
    async def _open_stream(self, stream_id: str, episode: Optional[StreamInfo] = None) -> tuple[StreamingResponse, str]:
        """Stream content using cache with active failover"""
        # variant playback has its own upstream and cache entry
        variant = episode if episode is not None else self.aggregator.stream_variants.get(stream_id)
        if variant is not None:
            stream_name = variant.name
            target_streams = [variant]
            cache_key = stream_id
        else:
            stream_name = await self.resolve_stream_name(stream_id)
            target_streams, stream_name = self.get_target_streams(stream_name)
            cache_key = stream_name
        
        logger.info(f"Request for stream '{stream_name}' with {len(target_streams)} sources")
        
        target_streams = self.sort_streams_by_availability(target_streams)
        
        last_error = None
        
        # Try to get or create cached stream
        for stream_idx, stream in enumerate(target_streams):
            source_id = stream.source_id
            
            # if it's already cached and healthy we can share it, otherwise make sure we can open a new connection
            if not self.stream_cache.has_active_stream(cache_key) and \
               not await self.connection_manager.can_acquire_connection(source_id):
                logger.debug(f"Source {source_id} at connection limit, trying next")
                continue
            
            try:
                urls = self._get_stream_urls(stream)
                cached_stream = await self.stream_cache.get_or_create_stream(
                    stream_name=cache_key,
                    stream_url=urls[0],
                    source_id=source_id,
                    media_type=self._get_media_type(stream.url),
                    fallback_sources=[(u, source_id) for u in urls[1:]] + [
                        (u, s.source_id)
                        for s in target_streams[stream_idx + 1:] + target_streams[:stream_idx]
                        for u in self._get_stream_urls(s, False)
                    ]
                )
                
                if cached_stream.connection_error:
                    raise Exception(cached_stream.connection_error)
                
                consumer_id = cached_stream.get_next_consumer_id()
                
                logger.info(f"Serving stream '{stream_name}' from cache (consumer {consumer_id})")
                
                async def generate_with_failover():
                    """Generator that streams from the cache; failover is handled by the cache's source reader"""
                    
                    try:

                        # start a little behind the live edge so the client gets a startup burst
                        start_pos = max(0, cached_stream.buffer.buffer_position - 64)

                        # stream the buffered chunks out to the client
                        async with aclosing(cached_stream.buffer.consume_from(consumer_id, start_pos)) as consumer:
                            async for chunk in consumer:
                                yield chunk
                            
                    except asyncio.CancelledError:
                        logger.info(f"Consumer {consumer_id} cancelled for '{stream_name}'")
                        raise
                    except Exception as e:
                        logger.error(f"Error in consumer {consumer_id}: {type(e).__name__}")
                        raise
                                        
                media_type = self._get_media_type(stream.url)
                
                return StreamingResponse(
                    generate_with_failover(),
                    media_type=media_type,
                    headers={
                        "Cache-Control": "no-cache, no-store, must-revalidate",
                        "Pragma": "no-cache",
                        "Expires": "0",
                        "Access-Control-Allow-Origin": "*",
                        "Access-Control-Allow-Headers": "*",
                        "Access-Control-Allow-Methods": "GET, HEAD",
                    }
                ), stream_name
            
            except Exception as e:
                last_error = type(e).__name__
                logger.warning(f"Source {stream_idx + 1} failed: {last_error}")
                continue
        
        error_msg = f"All {len(target_streams)} sources failed for '{stream_name}'. Last error: {last_error}"
        logger.error(error_msg)
        raise HTTPException(status_code=503, detail=error_msg)

    """
    Open an independent episode stream

    Supports byte-range requests without utilizing the live stream cache.

    @param episode: StreamInfo Resolved upstream episode
    @param range_header: str Optional client byte range
    @return tuple: Streaming response and episode name
    """
    async def _open_episode(
        self,
        episode: StreamInfo,
        range_header: Optional[str] = None
    ) -> tuple[StreamingResponse, str]:

        # acquire a provider connection
        if not await self.connection_manager.try_acquire_connection(episode.source_id):
            raise HTTPException(status_code=503, detail="Provider connection limit reached")

        # setup the upstream headers
        headers = {"Accept-Encoding": "identity"}

        if range_header:
            headers["Range"] = range_header

        upstream = None

        # release the upstream connection only once
        release_task = None

        async def release():

            nonlocal release_task

            if release_task is None:

                if upstream is not None:
                    upstream.close()

                release_task = asyncio.create_task(
                    self.connection_manager.release_connection(episode.source_id)
                )

            await asyncio.shield(release_task)

        try:

            # try each configured provider URL
            for url in self._get_stream_urls(episode):

                try:
                    upstream = await self.session.get(
                        url,
                        headers=headers,
                        allow_redirects=True,
                        auto_decompress=False,
                        timeout=aiohttp.ClientTimeout(
                            total=None,
                            connect=15,
                            sock_read=30
                        )
                    )

                    if upstream.status in (200, 206, 416):
                        break

                    upstream.close()
                    upstream = None

                except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                    logger.warning(f"Episode source failed: {type(e).__name__}")

            if upstream is None:
                raise HTTPException(status_code=502, detail="Episode source unavailable")

            # forward only the necessary response headers
            response_headers = {
                key: upstream.headers[key]
                for key in (
                    "Content-Type",
                    "Content-Length",
                    "Content-Range",
                    "Content-Encoding",
                    "Accept-Ranges"
                )
                if key in upstream.headers
            }

            # prevent intermediary caching
            response_headers["Cache-Control"] = "no-cache, no-store, must-revalidate"

            # stream directly to the requesting client
            async def generate():
                try:
                    async for chunk in upstream.content.iter_chunked(65536):
                        yield chunk
                finally:
                    await release()

            response = StreamingResponse(
                generate(),
                status_code=upstream.status,
                headers=response_headers,
                background=BackgroundTask(release)
            )

            return response, episode.name

        except BaseException:
            await release()
            raise

    """
    Stream content with a client connection limit
    Enforces the global limit on clients, releasing the slot once the client is done.

    @param stream_id: str Stream identifier to stream
    @return StreamingResponse: Streaming response with content
    @throws HTTPException: 503 if the client limit is reached or all sources fail, 404 if stream not found
    """
    async def stream_content(self, stream_id: str, client_ip: str | None = None, episode: Optional[StreamInfo] = None, range_header: Optional[str] = None):

        # only allow so many clients to pull from us
        if not await self.connection_manager.try_acquire_client():
            raise HTTPException(status_code=503, detail="Maximum client connections reached")

        # open the stream, giving the slot back if that fails
        try:
            if episode is not None:
                response, stream_name = await self._open_episode(episode, range_header)
            else:
                response, stream_name = await self._open_stream(stream_id)
        except BaseException:
            await self.connection_manager.release_client()
            raise

        # release the slot once, whenever the client finishes or disconnects
        release_task: asyncio.Task | None = None
        client_id = secrets.token_urlsafe(16)
        stop = asyncio.Event()
        closed = asyncio.Event()
        # retain the upstream response cleanup callback
        upstream_background = response.background

        async def release():
            async def finish() -> None:

                try:

                    # release any upstream resources
                    if upstream_background is not None:
                        await upstream_background()

                finally:

                    # release the downstream client connection
                    await self.connection_manager.release_client()
                    self.clients.pop(client_id, None)
                    closed.set()

            nonlocal release_task
            if release_task is None:
                release_task = asyncio.create_task(finish())
            await asyncio.shield(release_task)

        # wrap the body so the slot is released when the stream ends
        body = response.body_iterator

        async def guarded_body():
            try:
                async with aclosing(body):
                    async for chunk in body:
                        yield chunk
            finally:
                await release()

        if client_ip is None:
            response.body_iterator = guarded_body()
            response.background = BackgroundTask(release)
            return response

        service = self

        class ManagedResponse(StreamingResponse):
            async def __call__(self, scope, receive, send):
                # only register clients once their response starts serving
                service.clients[client_id] = {"ip": client_ip, "stream": stream_name,
                                              "start": time.monotonic(), "stop": stop, "closed": closed}
                try:
                    await super().__call__(scope, receive, send)
                finally:
                    await release()

            async def stream_response(self, send):
                # a local disconnect closes only this downstream body
                await send({"type": "http.response.start", "status": self.status_code,
                            "headers": self.raw_headers})

                async def send_body():
                    async for chunk in self.body_iterator:
                        await send({"type": "http.response.body", "body": chunk, "more_body": True})
                        service.bytes_sent += len(chunk)

                async with aclosing(self.body_iterator):
                    sending = asyncio.create_task(send_body())
                    stopping = asyncio.create_task(stop.wait())
                    try:
                        done, _ = await asyncio.wait((sending, stopping), return_when=asyncio.FIRST_COMPLETED)
                        if sending in done:
                            await sending
                    finally:
                        sending.cancel()
                        stopping.cancel()
                        await asyncio.gather(sending, stopping, return_exceptions=True)
                await send({"type": "http.response.body", "body": b"", "more_body": False})

        tracked = ManagedResponse(guarded_body(), status_code=response.status_code)
        tracked.raw_headers = response.raw_headers
        return tracked
    
    """
    Determine media type from URL
    Examines URL extension to determine appropriate MIME type.

    @param url: str Stream URL to analyze
    @return str: MIME type for the stream
    """
    def _get_media_type(self, url: str) -> str:
        """Determine media type from URL"""
        url_lower = url.lower()
        if any(ext in url_lower for ext in ['.ts', '.m2ts']):
            return "video/mp2t"
        elif any(ext in url_lower for ext in ['.m3u8', '.m3u']):
            return "application/vnd.apple.mpegurl"
        elif '.mp4' in url_lower:
            return "video/mp4"
        else:
            return "video/mp2t"
