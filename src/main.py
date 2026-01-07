"""Main entry point for Polymarket Monitor Bot."""

import argparse
import asyncio
import logging
import signal
import sys
from typing import Optional

from .config import Config, get_config
from .services import PolymarketMonitor


def setup_logging(level: str = "INFO") -> None:
    """Configure logging for the application.
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR).
    """
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ],
    )
    
    # Reduce noise from HTTP libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Polymarket Monitor Bot - Track insider bets and send Discord alerts",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.main                    # Run with default settings
  python -m src.main --dry-run          # Test without sending notifications
  python -m src.main --log-level DEBUG  # Verbose logging
        """,
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Log notifications instead of sending to Discord",
    )
    
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default=None,
        help="Override logging level from environment",
    )
    
    parser.add_argument(
        "--min-bet",
        type=float,
        default=None,
        help="Override minimum bet threshold (USD)",
    )
    
    parser.add_argument(
        "--max-bets",
        type=int,
        default=None,
        help="Override maximum user bet count",
    )
    
    parser.add_argument(
        "--poll-interval",
        type=int,
        default=None,
        help="Override polling interval (seconds)",
    )
    
    return parser.parse_args()


async def run_monitor(config: Config) -> None:
    """Run the monitoring loop.
    
    Args:
        config: Application configuration.
    """
    monitor = PolymarketMonitor(config)
    
    # Handle shutdown signals
    loop = asyncio.get_running_loop()
    shutdown_event = asyncio.Event()
    
    def signal_handler() -> None:
        logging.info("Shutdown signal received")
        shutdown_event.set()
    
    # Register signal handlers (Unix only, skip on Windows)
    if sys.platform != "win32":
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, signal_handler)
    
    # Start monitoring in a task
    monitor_task = asyncio.create_task(monitor.start())
    
    try:
        # Wait for shutdown signal or task completion
        if sys.platform != "win32":
            await shutdown_event.wait()
            monitor_task.cancel()
        else:
            # On Windows, just run until cancelled
            await monitor_task
    except asyncio.CancelledError:
        pass
    finally:
        await monitor.stop()


def main() -> None:
    """Main entry point."""
    args = parse_args()
    
    # Load configuration
    try:
        config = get_config()
    except ValueError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        print("Please ensure DISCORD_WEBHOOK_URL is set in .env or environment", file=sys.stderr)
        sys.exit(1)
    
    # Apply command line overrides
    if args.dry_run:
        config.dry_run = True
    
    if args.log_level:
        config.log_level = args.log_level
    
    if args.min_bet is not None:
        config.min_bet_usd = args.min_bet
    
    if args.max_bets is not None:
        config.max_user_bets = args.max_bets
    
    if args.poll_interval is not None:
        config.poll_interval_seconds = args.poll_interval
    
    # Setup logging
    setup_logging(config.log_level)
    
    logger = logging.getLogger(__name__)
    logger.info("Polymarket Monitor Bot starting...")
    logger.info(f"Configuration: min_bet=${config.min_bet_usd}, max_bets={config.max_user_bets}")
    
    # Run the async monitor
    try:
        asyncio.run(run_monitor(config))
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
    
    logger.info("Polymarket Monitor Bot stopped")


if __name__ == "__main__":
    main()
