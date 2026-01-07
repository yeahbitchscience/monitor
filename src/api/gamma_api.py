"""Polymarket Gamma API client.

Handles interactions with https://gamma-api.polymarket.com for:
- Market discovery and metadata
- User profile information
"""

import logging
from typing import Any, Optional

from .base import BaseAPIClient

logger = logging.getLogger(__name__)


class GammaAPIClient(BaseAPIClient):
    """Client for Polymarket Gamma API.
    
    The Gamma API provides access to:
    - Market discovery (events, markets, categories)
    - Market metadata (titles, outcomes, slugs)
    - User public profiles
    """
    
    def __init__(
        self,
        base_url: str = "https://gamma-api.polymarket.com",
        requests_per_second: float = 10.0,
    ):
        """Initialize the Gamma API client.
        
        Args:
            base_url: Gamma API base URL.
            requests_per_second: Rate limit for requests.
        """
        super().__init__(base_url, requests_per_second)
    
    async def get_market_by_condition_id(
        self,
        condition_id: str,
    ) -> Optional[dict[str, Any]]:
        """Get market information by condition ID.
        
        Args:
            condition_id: The market's condition ID.
            
        Returns:
            Market data dictionary or None if not found.
        """
        if not condition_id:
            return None
        
        # Try different query approaches
        params = {"id": condition_id}
        
        try:
            response = await self.get("/markets", params=params)
            
            if isinstance(response, list) and len(response) > 0:
                return response[0]
            elif isinstance(response, dict):
                if "data" in response and len(response["data"]) > 0:
                    return response["data"][0]
                elif "question" in response or "title" in response:
                    return response
            
            # Try searching by clob_token_ids
            params = {"clob_token_ids": condition_id}
            response = await self.get("/markets", params=params)
            
            if isinstance(response, list) and len(response) > 0:
                return response[0]
            elif isinstance(response, dict) and "data" in response:
                if len(response["data"]) > 0:
                    return response["data"][0]
            
            logger.debug(f"Market not found for condition_id: {condition_id}")
            return None
            
        except Exception as e:
            logger.error(f"Error fetching market {condition_id}: {e}")
            return None
    
    async def get_market_by_token_id(
        self,
        token_id: str,
    ) -> Optional[dict[str, Any]]:
        """Get market information by token ID.
        
        Args:
            token_id: The token/asset ID from a trade.
            
        Returns:
            Market data dictionary or None if not found.
        """
        if not token_id:
            return None
        
        params = {"clob_token_ids": token_id}
        
        try:
            response = await self.get("/markets", params=params)
            
            if isinstance(response, list) and len(response) > 0:
                return response[0]
            elif isinstance(response, dict) and "data" in response:
                if len(response["data"]) > 0:
                    return response["data"][0]
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching market by token {token_id}: {e}")
            return None
    
    async def get_user_profile(
        self,
        address: str,
    ) -> Optional[dict[str, Any]]:
        """Get a user's public profile.
        
        Args:
            address: User's wallet address (0x-prefixed).
            
        Returns:
            User profile dictionary or None if not found.
        """
        if not address:
            return None
        
        params = {"address": address}
        
        try:
            response = await self.get("/public-profile", params=params)
            
            if isinstance(response, dict):
                return response
            elif isinstance(response, list) and len(response) > 0:
                return response[0]
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching profile for {address}: {e}")
            return None
    
    async def search_markets(
        self,
        query: Optional[str] = None,
        active: bool = True,
        closed: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Search for markets.
        
        Args:
            query: Search query string.
            active: Include active markets.
            closed: Include closed markets.
            limit: Maximum number of results.
            offset: Pagination offset.
            
        Returns:
            List of market dictionaries.
        """
        params = {
            "limit": limit,
            "offset": offset,
            "active": str(active).lower(),
            "closed": str(closed).lower(),
        }
        
        if query:
            params["query"] = query
        
        try:
            response = await self.get("/markets", params=params)
            
            if isinstance(response, list):
                return response
            elif isinstance(response, dict) and "data" in response:
                return response["data"]
            else:
                return []
                
        except Exception as e:
            logger.error(f"Error searching markets: {e}")
            return []
    
    async def get_event(
        self,
        event_id: str,
    ) -> Optional[dict[str, Any]]:
        """Get event information by ID.
        
        Args:
            event_id: The event ID.
            
        Returns:
            Event data dictionary or None if not found.
        """
        if not event_id:
            return None
        
        try:
            response = await self.get(f"/events/{event_id}")
            
            if isinstance(response, dict):
                return response
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching event {event_id}: {e}")
            return None
