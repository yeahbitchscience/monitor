"""Polymarket Data API client.

Handles interactions with https://data-api.polymarket.com for:
- Fetching recent trades
- Getting user trade counts
- Getting user activity history
"""

import logging
from datetime import datetime
from typing import Any, Optional

from .base import BaseAPIClient

logger = logging.getLogger(__name__)


class DataAPIClient(BaseAPIClient):
    """Client for Polymarket Data API.
    
    The Data API provides access to:
    - Trade history and recent trades
    - User positions and activity
    - User trade counts (markets traded)
    """
    
    def __init__(
        self,
        base_url: str = "https://data-api.polymarket.com",
        requests_per_second: float = 10.0,
    ):
        """Initialize the Data API client.
        
        Args:
            base_url: Data API base URL.
            requests_per_second: Rate limit for requests.
        """
        super().__init__(base_url, requests_per_second)
    
    async def get_recent_trades(
        self,
        limit: int = 100,
        offset: int = 0,
        min_bet_usd: float = 0,
        side: str = "",
    ) -> list[dict[str, Any]]:
        """Fetch recent trades from the platform.
        
        Args:
            limit: Maximum number of trades to return (max 500).
            offset: Pagination offset.
            min_bet_usd: Minimum bet amount in USD (uses server-side filtering).
            side: Filter by trade side ("BUY" or "SELL"). Empty for all.
            
        Returns:
            List of trade dictionaries.
        """
        params = {
            "limit": min(limit, 500),
            "offset": offset,
        }
        
        # Use server-side filtering if min_bet_usd is specified
        if min_bet_usd > 0:
            params["filterType"] = "CASH"
            params["filterAmount"] = min_bet_usd
        
        # Filter by side (BUY or SELL)
        if side:
            params["side"] = side.upper()
        
        try:
            response = await self.get("/trades", params=params)
            
            if isinstance(response, list):
                return response
            elif isinstance(response, dict) and "data" in response:
                return response["data"]
            else:
                logger.warning(f"Unexpected trades response format: {type(response)}")
                return []
                
        except Exception as e:
            logger.error(f"Error fetching recent trades: {e}")
            return []
    
    async def get_user_trade_count(self, user_address: str) -> int:
        """Get the number of markets a user has traded in.
        
        Args:
            user_address: User's wallet address (0x-prefixed).
            
        Returns:
            Number of markets traded (used as proxy for lifetime bets).
        """
        if not user_address:
            return 0
            
        params = {"user": user_address}
        
        try:
            response = await self.get("/traded", params=params)
            
            if isinstance(response, dict):
                return int(response.get("traded", 0))
            elif isinstance(response, list) and len(response) > 0:
                return int(response[0].get("traded", 0))
            else:
                logger.warning(f"Unexpected traded response format: {response}")
                return 0
                
        except Exception as e:
            logger.error(f"Error fetching trade count for {user_address}: {e}")
            return 0
    
    async def get_user_first_activity(
        self,
        user_address: str,
    ) -> Optional[datetime]:
        """Get the timestamp of a user's first activity.
        
        Used to calculate account age.
        
        Args:
            user_address: User's wallet address.
            
        Returns:
            Datetime of first activity, or None if not found.
        """
        if not user_address:
            return None
            
        params = {
            "user": user_address,
            "sortBy": "TIMESTAMP",
            "sortDirection": "ASC",
            "limit": 1,
        }
        
        try:
            response = await self.get("/activity", params=params)
            
            activities = []
            if isinstance(response, list):
                activities = response
            elif isinstance(response, dict) and "data" in response:
                activities = response["data"]
            
            if not activities:
                return None
            
            first_activity = activities[0]
            timestamp = first_activity.get("timestamp") or first_activity.get("createdAt")
            
            if timestamp:
                if isinstance(timestamp, str):
                    try:
                        return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                    except ValueError:
                        return datetime.utcfromtimestamp(float(timestamp))
                elif isinstance(timestamp, (int, float)):
                    return datetime.utcfromtimestamp(timestamp)
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching first activity for {user_address}: {e}")
            return None
    
    async def get_user_activity(
        self,
        user_address: str,
        activity_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Get user activity history.
        
        Args:
            user_address: User's wallet address.
            activity_type: Filter by type (TRADE, SPLIT, MERGE, REDEEM, REWARD, CONVERSION).
            limit: Maximum number of activities to return.
            offset: Pagination offset.
            
        Returns:
            List of activity dictionaries.
        """
        if not user_address:
            return []
            
        params = {
            "user": user_address,
            "limit": min(limit, 500),
            "offset": offset,
        }
        
        if activity_type:
            params["type"] = activity_type
        
        try:
            response = await self.get("/activity", params=params)
            
            if isinstance(response, list):
                return response
            elif isinstance(response, dict) and "data" in response:
                return response["data"]
            else:
                return []
                
        except Exception as e:
            logger.error(f"Error fetching activity for {user_address}: {e}")
            return []
