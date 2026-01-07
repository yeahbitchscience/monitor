"""Main monitoring service that orchestrates the polling loop."""

import asyncio
import logging
from datetime import datetime
from typing import Any, Optional

from ..api import DataAPIClient, GammaAPIClient
from ..config import Config
from ..models import EnrichedTrade, EnrichedAlertData, MarketInfo, UserInfo
from .cache import Cache, ProcessedTradesCache
from .discord import TieredDiscordNotifier
from .filter import EnrichedBetFilter

logger = logging.getLogger(__name__)


class PolymarketMonitor:
    """Main monitoring service for Polymarket bets.
    
    Orchestrates:
    - Polling for new trades
    - Filtering based on criteria
    - Enriching with user trade count and account age
    - Sending tiered Discord notifications
    """
    
    def __init__(self, config: Config):
        """Initialize the monitor.
        
        Args:
            config: Application configuration.
        """
        self.config = config
        
        # API clients
        self.data_api = DataAPIClient(
            base_url=config.data_api_base_url,
            requests_per_second=config.requests_per_second,
        )
        self.gamma_api = GammaAPIClient(
            base_url=config.gamma_api_base_url,
            requests_per_second=config.requests_per_second,
        )
        
        # Services
        self.filter = EnrichedBetFilter(
            min_bet_usd=config.min_bet_usd,
            max_user_bets=config.max_user_bets,
            max_price=config.max_price,
        )
        self.notifier = TieredDiscordNotifier(
            default_webhook=config.discord_webhook_url,
            high_confidence_webhook=config.discord_webhook_high_confidence,
            whale_webhook=config.discord_webhook_whale,
            high_confidence_price=config.high_confidence_price,
            whale_bet_threshold=config.whale_bet_threshold,
            dry_run=config.dry_run,
        )
        
        # Caches
        self.processed_trades = ProcessedTradesCache(
            max_size=10000,
            ttl_hours=24,
        )
        self.user_trade_count_cache: Cache[int] = Cache(
            ttl_seconds=config.cache_ttl_seconds,
        )
        self.user_first_activity_cache: Cache[Optional[datetime]] = Cache(
            ttl_seconds=config.cache_ttl_seconds,
        )
        
        # State
        self._running = False
        self._stats = {
            "trades_seen": 0,
            "trades_filtered": 0,
            "alerts_sent": 0,
            "errors": 0,
        }
    
    async def start(self) -> None:
        """Start the monitoring loop."""
        logger.info("Starting Polymarket Monitor")
        logger.info(f"Filter criteria: {self.filter.describe_criteria()}")
        logger.info(f"Poll interval: {self.config.poll_interval_seconds}s, Trades per fetch: {self.config.trades_per_fetch}")
        logger.info(f"Dry run: {self.config.dry_run}")
        
        self._running = True
        
        # Send startup notification
        await self.notifier.send_status(
            f"🚀 Polymarket Monitor started\n"
            f"Filter: {self.filter.describe_criteria()}"
        )
        
        try:
            while self._running:
                try:
                    await self._poll_cycle()
                except Exception as e:
                    self._stats["errors"] += 1
                    logger.error(f"Error in poll cycle: {e}", exc_info=True)
                
                await asyncio.sleep(self.config.poll_interval_seconds)
                
        except asyncio.CancelledError:
            logger.info("Monitor stopped by cancellation")
        finally:
            await self.stop()
    
    async def stop(self) -> None:
        """Stop the monitoring loop and cleanup."""
        self._running = False
        logger.info("Stopping Polymarket Monitor")
        
        # Close API clients
        await self.data_api.close()
        await self.gamma_api.close()
        await self.notifier.close()
        
        # Log final stats
        logger.info(
            f"Final stats: "
            f"trades_seen={self._stats['trades_seen']}, "
            f"alerts_sent={self._stats['alerts_sent']}, "
            f"errors={self._stats['errors']}"
        )
    
    async def _poll_cycle(self) -> None:
        """Execute a single polling cycle."""
        logger.debug("Starting poll cycle")
        
        # Fetch recent BUY trades with server-side filtering
        # Only BUY trades are monitored (not sells)
        trades_data = await self.data_api.get_recent_trades(
            limit=self.config.trades_per_fetch,
            min_bet_usd=self.config.min_bet_usd,
            side="BUY",
        )
        
        if not trades_data:
            logger.debug("No trades returned from API")
            return
        
        logger.debug(f"Fetched {len(trades_data)} BUY trades (>${self.config.min_bet_usd})")
        
        for trade_data in trades_data:
            await self._process_trade(trade_data)
    
    async def _process_trade(self, trade_data: dict[str, Any]) -> None:
        """Process a single trade.
        
        Args:
            trade_data: Raw trade data from API (enriched format).
        """
        try:
            # Parse the enriched trade
            trade = EnrichedTrade.from_api_response(trade_data)
            self._stats["trades_seen"] += 1
            
            # Log every trade above a certain amount for debugging
            if trade.bet_usd > 5:
                logger.debug(
                    f"Processing trade: ${trade.bet_usd:.2f} by {trade.display_name} "
                    f"on '{trade.title[:40]}...' (ID: {trade.id[:16]}...)"
                )
            
            # Basic validation
            if not trade.id or not trade.proxy_wallet:
                logger.debug(f"Invalid trade data: missing id or wallet")
                return
            
            # Check for duplicate
            if self.processed_trades.is_processed(trade.id):
                if trade.bet_usd > 10:  # Only log for potentially interesting trades
                    logger.debug(f"Trade {trade.id[:16]}... already processed (${trade.bet_usd:.2f})")
                return
            
            # Quick filter on bet amount first
            if not self.filter.passes_bet_threshold(trade):
                self._stats["trades_filtered"] += 1
                return
            
            # Log that we found a potential match
            logger.info(
                f"🔍 Potential match: ${trade.bet_usd:.2f} bet by {trade.display_name} "
                f"on '{trade.title[:50]}...'"
            )
            
            # Get user trade count (this requires an API call)
            trade_count = await self._get_user_trade_count(trade.proxy_wallet)
            logger.debug(f"User trade count for {trade.display_name}: {trade_count}")
            
            # Check user bet count filter
            if not self.filter.passes_user_bet_count(trade_count):
                self._stats["trades_filtered"] += 1
                self.processed_trades.mark_processed(trade.id)
                logger.info(f"❌ Filtered: User {trade.display_name} has {trade_count} bets (max={self.filter.max_user_bets})")
                return
            
            # Get first activity for account age
            first_activity = await self._get_user_first_activity(trade.proxy_wallet)
            
            # Create enriched alert data
            alert = EnrichedAlertData(
                trade=trade,
                trade_count=trade_count,
                first_activity=first_activity,
            )
            
            logger.info(
                f"📤 Sending alert: ${alert.bet_usd:.2f} by {alert.user_display_name} "
                f"({alert.lifetime_bets} bets, {alert.account_age_days} days old)"
            )
            
            # Send notification
            success = await self.notifier.send_enriched_alert(alert)
            
            if success:
                self._stats["alerts_sent"] += 1
                logger.info(
                    f"✅ Alert sent: ${alert.bet_usd:.2f} by {alert.user_display_name} "
                    f"on '{alert.market_title[:40]}...'"
                )
            else:
                logger.error(f"❌ Failed to send alert for ${alert.bet_usd:.2f} bet")
            
            # Mark as processed regardless of send success
            self.processed_trades.mark_processed(trade.id)
            
        except Exception as e:
            self._stats["errors"] += 1
            logger.error(f"Error processing trade: {e}", exc_info=True)
    
    async def _get_user_trade_count(self, address: str) -> int:
        """Get user trade count, using cache when available.
        
        Args:
            address: User wallet address.
            
        Returns:
            Number of markets the user has traded.
        """
        # Check cache first
        cached = self.user_trade_count_cache.get(address)
        if cached is not None:
            logger.debug(f"Trade count from cache for {address[:10]}...: {cached}")
            return cached
        
        try:
            trade_count = await self.data_api.get_user_trade_count(address)
            logger.debug(f"Trade count from API for {address[:10]}...: {trade_count}")
            self.user_trade_count_cache.set(address, trade_count)
            return trade_count
        except Exception as e:
            logger.error(f"Error fetching trade count for {address}: {e}")
            return 0
    
    async def _get_user_first_activity(self, address: str) -> Optional[datetime]:
        """Get user's first activity timestamp, using cache when available.
        
        Args:
            address: User wallet address.
            
        Returns:
            Datetime of first activity or None.
        """
        # Check cache first
        cached = self.user_first_activity_cache.get(address)
        if cached is not None:
            return cached
        
        try:
            first_activity = await self.data_api.get_user_first_activity(address)
            self.user_first_activity_cache.set(address, first_activity)
            return first_activity
        except Exception as e:
            logger.error(f"Error fetching first activity for {address}: {e}")
            return None
    
    @property
    def stats(self) -> dict[str, int]:
        """Get current monitoring statistics."""
        return self._stats.copy()
    
    @property
    def is_running(self) -> bool:
        """Check if the monitor is currently running."""
        return self._running
