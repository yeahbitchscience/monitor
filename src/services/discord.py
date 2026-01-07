"""Discord webhook notification service with tiered alerts."""

import asyncio
import logging
from datetime import datetime
from typing import Optional, List

import httpx

from ..models import AlertData, EnrichedAlertData

logger = logging.getLogger(__name__)


class TieredDiscordNotifier:
    """Send tiered notifications to multiple Discord webhooks.
    
    Supports:
    - Standard alerts (default webhook)
    - High confidence alerts (price < threshold)
    - Whale alerts (bet > threshold)
    """
    
    def __init__(
        self,
        default_webhook: str,
        high_confidence_webhook: Optional[str] = None,
        whale_webhook: Optional[str] = None,
        high_confidence_price: float = 0.20,
        whale_bet_threshold: float = 9999.0,
        dry_run: bool = False,
        max_retries: int = 3,
    ):
        """Initialize the tiered Discord notifier.
        
        Args:
            default_webhook: Default Discord webhook URL.
            high_confidence_webhook: Webhook for high confidence alerts (price < threshold).
            whale_webhook: Webhook for whale alerts (bet > threshold).
            high_confidence_price: Price threshold for high confidence tier.
            whale_bet_threshold: Bet threshold for whale tier.
            dry_run: If True, log notifications instead of sending.
            max_retries: Maximum retry attempts for failed sends.
        """
        self.default_webhook = default_webhook
        self.high_confidence_webhook = high_confidence_webhook
        self.whale_webhook = whale_webhook
        self.high_confidence_price = high_confidence_price
        self.whale_bet_threshold = whale_bet_threshold
        self.dry_run = dry_run
        self.max_retries = max_retries
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client
    
    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
    
    def _get_tier(self, alert: EnrichedAlertData) -> str:
        """Determine the alert tier based on trade characteristics.
        
        Args:
            alert: The alert data.
            
        Returns:
            Tier name: 'whale', 'high_confidence', or 'standard'
        """
        # Whale tier takes priority
        if alert.bet_usd > self.whale_bet_threshold:
            return "whale"
        
        # High confidence tier
        if alert.trade.price < self.high_confidence_price:
            return "high_confidence"
        
        return "standard"
    
    def _get_webhooks_for_tier(self, tier: str) -> List[str]:
        """Get the webhook URLs for a given tier.
        
        Args:
            tier: The alert tier.
            
        Returns:
            List of webhook URLs to send to.
        """
        webhooks = []
        
        if tier == "whale" and self.whale_webhook:
            webhooks.append(self.whale_webhook)
        elif tier == "high_confidence" and self.high_confidence_webhook:
            webhooks.append(self.high_confidence_webhook)
        
        # Always send to default webhook as well
        webhooks.append(self.default_webhook)
        
        return webhooks
    
    def _format_enriched_embed(self, alert: EnrichedAlertData, tier: str) -> dict:
        """Format an enriched alert as a Discord embed.
        
        Args:
            alert: The enriched alert data to format.
            tier: The alert tier for special formatting.
            
        Returns:
            Discord embed dictionary.
        """
        # Determine embed color and title based on tier
        if tier == "whale":
            color = 0xFF0000  # Red for whale
            title = "🐋 WHALE ALERT!"
        elif tier == "high_confidence":
            color = 0xFFD700  # Gold for high confidence
            title = "🎯 HIGH CONFIDENCE ALERT!"
        else:
            color = 0x00FF00  # Green for standard
            title = "📊 Insider Bet Detected"
        
        # Build the embed
        embed = {
            "title": title,
            "color": color,
            "fields": [
                {
                    "name": "💰 Bet Size",
                    "value": f"**${alert.bet_usd:,.2f} USD**",
                    "inline": True,
                },
                {
                    "name": "💲 Price",
                    "value": f"${alert.trade.price:.2f}",
                    "inline": True,
                },
                {
                    "name": "🎲 Outcome",
                    "value": alert.outcome or "N/A",
                    "inline": True,
                },
                {
                    "name": "📊 Market",
                    "value": f"[{alert.market_title[:80]}]({alert.market_url})",
                    "inline": False,
                },
                {
                    "name": "👤 User",
                    "value": f"[{alert.user_display_name}]({alert.user_profile_url})",
                    "inline": True,
                },
                {
                    "name": "📅 Account Age",
                    "value": f"{alert.account_age_days} days",
                    "inline": True,
                },
                {
                    "name": "📈 Lifetime Bets",
                    "value": str(alert.lifetime_bets),
                    "inline": True,
                },
            ],
            "footer": {
                "text": f"Tier: {tier.upper()} | Trade: {alert.trade.id[:16]}...",
            },
            "timestamp": alert.timestamp.isoformat(),
        }
        
        # Add market image if available
        if alert.icon:
            embed["thumbnail"] = {"url": alert.icon}
        
        return embed
    
    async def _send_to_webhook(self, webhook_url: str, embed: dict, description: str) -> bool:
        """Send an embed to a specific webhook.
        
        Args:
            webhook_url: The Discord webhook URL.
            embed: The embed dictionary.
            description: Description for logging.
            
        Returns:
            True if sent successfully.
        """
        if self.dry_run:
            logger.info(f"[DRY RUN] Would send to {webhook_url[:50]}...: {description}")
            return True
        
        payload = {"embeds": [embed]}
        client = await self._get_client()
        last_error: Optional[Exception] = None
        
        for attempt in range(self.max_retries):
            try:
                response = await client.post(webhook_url, json=payload)
                
                if response.status_code == 204:
                    return True
                
                if response.status_code == 429:
                    retry_after = response.json().get("retry_after", 2 ** attempt)
                    logger.warning(f"Discord rate limit, waiting {retry_after}s")
                    await asyncio.sleep(retry_after)
                    continue
                
                response.raise_for_status()
                return True
                
            except httpx.HTTPStatusError as e:
                last_error = e
                logger.warning(f"Discord webhook error (attempt {attempt + 1}): {e}")
                await asyncio.sleep(2 ** attempt)
                
            except httpx.RequestError as e:
                last_error = e
                logger.warning(f"Discord request error (attempt {attempt + 1}): {e}")
                await asyncio.sleep(2 ** attempt)
        
        logger.error(f"Failed to send to webhook after {self.max_retries} attempts: {last_error}")
        return False
    
    async def send_enriched_alert(self, alert: EnrichedAlertData) -> bool:
        """Send an enriched bet alert to appropriate Discord channels.
        
        Args:
            alert: The enriched alert data to send.
            
        Returns:
            True if sent to at least one webhook successfully.
        """
        tier = self._get_tier(alert)
        webhooks = self._get_webhooks_for_tier(tier)
        embed = self._format_enriched_embed(alert, tier)
        description = f"${alert.bet_usd:.2f} bet at ${alert.trade.price:.2f} by {alert.user_display_name}"
        
        logger.info(f"Sending {tier.upper()} alert: {description}")
        
        # Send to all relevant webhooks
        results = []
        for webhook in webhooks:
            success = await self._send_to_webhook(webhook, embed, description)
            results.append(success)
        
        return any(results)
    
    async def send_status(self, message: str) -> bool:
        """Send a simple status message to the default Discord channel.
        
        Args:
            message: The status message.
            
        Returns:
            True if sent successfully.
        """
        if self.dry_run:
            logger.info(f"[DRY RUN] Would send status: {message}")
            return True
        
        payload = {"content": message}
        
        try:
            client = await self._get_client()
            response = await client.post(self.default_webhook, json=payload)
            return response.status_code == 204
        except Exception as e:
            logger.error(f"Failed to send status message: {e}")
            return False


# Keep backwards compatibility
class DiscordNotifier(TieredDiscordNotifier):
    """Backwards-compatible Discord notifier."""
    
    def __init__(
        self,
        webhook_url: str,
        dry_run: bool = False,
        max_retries: int = 3,
    ):
        super().__init__(
            default_webhook=webhook_url,
            dry_run=dry_run,
            max_retries=max_retries,
        )
