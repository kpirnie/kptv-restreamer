#!/usr/bin/env python3
"""
KPTV Restreamer - Main Application Entry Point

This module serves as the main entry point for the KPTV Restreamer application.
It initializes the FastAPI server with HLS/TS stream restreaming capabilities,
including caching and multiple source support.

@package KPTV_Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2025
"""
# setup the imports necessary
import logging
import argparse
import os
from pathlib import Path
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import load_config
from app.models import AppConfig
from app.management_monitor import AccessLogFilter, OperationalLogs
from app.management_store import ManagementStore
from app.core import StreamRestreamer

# setup the logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

"""
Create and configure FastAPI application with restreamer instance

Initializes the StreamRestreamer core component and sets up the FastAPI
application with proper lifespan management, CORS middleware, and route registration.

@param config: AppConfig Application configuration object
@return tuple[FastAPI, StreamRestreamer] Configured app and restreamer instance
"""
def create_app(
    config: AppConfig,
    store: ManagementStore | None = None,
    bind_overrides: tuple[str, ...] = (),
) -> tuple[FastAPI, StreamRestreamer]:
    """Create FastAPI app and restreamer instance"""
    restreamer_instance = StreamRestreamer(config)
    logs = OperationalLogs() if store is not None else None
    access_filter = AccessLogFilter()
    
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """
        Application lifespan context manager
        
        Handles initialization and cleanup of restreamer resources
        during application startup and shutdown.
        
        @param app: FastAPI The FastAPI application instance
        @yields Control to application runtime
        """
        logging.getLogger('uvicorn.access').addFilter(access_filter)
        if logs is not None:
            logging.getLogger().addHandler(logs)
        try:
            await restreamer_instance.initialize()
            yield
        finally:
            try:
                await restreamer_instance.cleanup()
            finally:
                logging.getLogger('uvicorn.access').removeFilter(access_filter)
                if logs is not None:
                    logging.getLogger().removeHandler(logs)
    
    # setup the FastAPI app
    app = FastAPI(
        title="KPTV Restreamer",
        description="Restream HLS/TS streams from multiple sources with caching",
        version="1.0.0",
        lifespan=lifespan
    )
    
    # add in the initial middlewares
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # setup the state of the app
    app.state.restreamer = restreamer_instance
    
    # import our routers
    from app.api.routes import router
    from app.api.xtream_routes import router as xtream_router
    app.include_router(router)
    app.include_router(xtream_router)
    if store is not None:
        restreamer_instance.manage_clients = True
        from app.api.management import create_management_app
        app.mount('/manage', create_management_app(store, restreamer_instance, logs, bind_overrides))
        
    # return the app and the instance
    return app, restreamer_instance

"""
Main application entry point

Parses command line arguments, loads configuration, initializes
the application, and starts the Uvicorn server.

@throws FileNotFoundError When configuration file is not found
@throws Exception For any other startup failures
"""
def main():

    # setup the argument parser
    parser = argparse.ArgumentParser(description="IPTV Stream Restreamer")
    parser.add_argument(
        "--config", 
        default="config.yaml", 
        help="Path to configuration file"
    )
    parser.add_argument("--host", help="Override bind host")
    parser.add_argument("--port", type=int, help="Override bind port")
    
    parser.add_argument("--data-dir", default=os.environ.get("KPTV_DATA_DIR", "data"),
                        help="Private directory for management state")
    parser.add_argument("--yaml-only", action="store_true",
                        help="Use YAML directly and disable management")
    parser.add_argument("--admin", choices=("setup-token", "reset-password", "reset-totp"),
                        help="Run a local management command and exit")

    # parse the arguments
    args = parser.parse_args()
    
    # try error block
    try:

        # fire up the configuration
        if args.yaml_only and args.admin:
            parser.error("--admin requires management storage")
        store = None if args.yaml_only else ManagementStore(Path(args.data_dir))
        config = store.initialize(Path(args.config)) if store else load_config(args.config)
        if args.admin:
            from app.management_auth import run_admin_command
            run_admin_command(store, args.admin)
            return
        
        # setup the defaults
        if args.host:
            config.bind_host = args.host
        if args.port:
            config.bind_port = args.port
        
        # sete the logging level thats configured
        logging.getLogger().setLevel(getattr(logging, config.log_level.upper()))
        
        # create our actual app
        overrides = tuple(key for key, value in (("bind_host", args.host), ("bind_port", args.port)) if value)
        app, restreamer = create_app(config, store, overrides)
        
        # some info logging
        logger.info(f"Starting server on {config.bind_host}:{config.bind_port}")
        logger.info("Stream caching enabled")

        # run the uvicorn app as it's setup
        uvicorn.run(
            app,
            host=config.bind_host,
            port=config.bind_port,
            log_level=config.log_level.lower()
        )
    
    # catch and log the config file not found
    except FileNotFoundError as e:
        logger.error(f"Configuration error: {e}")
    
    # catch and log other errors
    except Exception as e:
        logger.error(f"Failed to start: {e}")
        raise

"""
Direct script execution entry point
"""
if __name__ == "__main__":
    main()
