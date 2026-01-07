"""Bet filtering logic."""

import logging
from typing import Optional

from ..models import Trade, UserInfo, EnrichedTrade

logger = logging.getLogger(__name__)


class BetFilter:
    """Filter bets based on configurable criteria.
    
    Implements the filtering logic:
    - Bet amount must be > min_bet_usd
    - User lifetime bets must be <= max_user_bets
    """
    
    def __init__(
        self,
        min_bet_usd: float = 10.0,
        max_user_bets: int = 20,
    ):
        """Initialize the filter.
        
        Args:
            min_bet_usd: Minimum bet amount in USD (exclusive).
            max_user_bets: Maximum user lifetime bets (inclusive).
        """
        self.min_bet_usd = min_bet_usd
        self.max_user_bets = max_user_bets
    
    def passes_bet_threshold(self, trade: Trade) -> bool:
        """Check if trade amount exceeds the minimum threshold.
        
        Args:
            trade: The trade to check.
            
        Returns:
            True if bet_usd > min_bet_usd.
        """
        bet_amount = trade.bet_usd
        passes = bet_amount > self.min_bet_usd
        
        if not passes:
            logger.debug(
                f"Trade {trade.id} rejected: bet ${bet_amount:.2f} <= ${self.min_bet_usd}"
            )
        
        return passes
    
    def passes_user_bet_count(self, user: UserInfo) -> bool:
        """Check if user's bet count is within threshold.
        
        Args:
            user: The user to check.
            
        Returns:
            True if trade_count <= max_user_bets.
        """
        passes = user.trade_count <= self.max_user_bets
        
        if not passes:
            logger.debug(
                f"User {user.address} rejected: {user.trade_count} bets > {self.max_user_bets}"
            )
        
        return passes
    
    def should_alert(
        self,
        trade: Trade,
        user: Optional[UserInfo] = None,
    ) -> bool:
        """Check if a trade should trigger an alert.
        
        This is the main filtering method that checks all conditions.
        
        Args:
            trade: The trade to evaluate.
            user: User information (optional, but required for full filtering).
            
        Returns:
            True if all conditions are met.
        """
        # Check bet threshold first (cheap check)
        if not self.passes_bet_threshold(trade):
            return False
        
        # If no user info, we can't check user criteria
        if user is None:
            logger.warning(f"No user info for trade {trade.id}, skipping user filter")
            return False
        
        # Check user bet count
        if not self.passes_user_bet_count(user):
            return False
        
        return True
    
    def describe_criteria(self) -> str:
        """Get a human-readable description of the filter criteria."""
        return (
            f"Bet amount > ${self.min_bet_usd:.2f} USD AND "
            f"User lifetime bets ≤ {self.max_user_bets}"
        )


class EnrichedBetFilter:
    """Filter for enriched trades with simplified interface.
    
    Works with EnrichedTrade objects and separate trade_count.
    """
    
    def __init__(
        self,
        min_bet_usd: float = 950.0,
        max_user_bets: int = 20,
        max_price: float = 0.70,
    ):
        """Initialize the filter.
        
        Args:
            min_bet_usd: Minimum bet amount in USD (exclusive).
            max_user_bets: Maximum user lifetime bets (inclusive).
            max_price: Maximum price per share (exclusive). Only alert if price < max_price.
        """
        self.min_bet_usd = min_bet_usd
        self.max_user_bets = max_user_bets
        self.max_price = max_price
    
    def passes_bet_threshold(self, trade: EnrichedTrade) -> bool:
        """Check if trade amount exceeds the minimum threshold.
        
        Args:
            trade: The enriched trade to check.
            
        Returns:
            True if bet_usd > min_bet_usd.
        """
        bet_amount = trade.bet_usd
        passes = bet_amount > self.min_bet_usd
        
        if not passes:
            logger.debug(
                f"Trade rejected: bet ${bet_amount:.2f} <= ${self.min_bet_usd}"
            )
        
        return passes
    
    def passes_price_threshold(self, trade: EnrichedTrade) -> bool:
        """Check if trade price is below the maximum threshold.
        
        Args:
            trade: The enriched trade to check.
            
        Returns:
            True if price < max_price.
        """
        passes = trade.price < self.max_price
        
        if not passes:
            logger.debug(
                f"Trade rejected: price ${trade.price:.2f} >= ${self.max_price}"
            )
        
        return passes
    
    def passes_user_bet_count(self, trade_count: int) -> bool:
        """Check if user's bet count is within threshold.
        
        Args:
            trade_count: Number of markets the user has traded.
            
        Returns:
            True if trade_count <= max_user_bets.
        """
        passes = trade_count <= self.max_user_bets
        
        if not passes:
            logger.debug(
                f"User rejected: {trade_count} bets > {self.max_user_bets}"
            )
        
        return passes
    
    def should_alert(
        self,
        trade: EnrichedTrade,
        trade_count: int,
    ) -> bool:
        """Check if a trade should trigger an alert.
        
        Args:
            trade: The enriched trade to evaluate.
            trade_count: User's total market trade count.
            
        Returns:
            True if all conditions are met.
        """
        if not self.passes_bet_threshold(trade):
            return False
        
        if not self.passes_price_threshold(trade):
            return False
        
        if not self.passes_user_bet_count(trade_count):
            return False
        
        return True
    
    def describe_criteria(self) -> str:
        """Get a human-readable description of the filter criteria."""
        return (
            f"Bet > ${self.min_bet_usd:.0f} AND "
            f"Price < ${self.max_price:.2f} AND "
            f"User bets ≤ {self.max_user_bets}"
        )


def validate_trade_data(trade: Trade) -> tuple[bool, Optional[str]]:
    """Validate that a trade has all required data.
    
    Args:
        trade: The trade to validate.
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not trade.id:
        return False, "Missing trade ID"
    
    if not trade.taker:
        return False, "Missing taker address"
    
    if trade.size <= 0:
        return False, f"Invalid trade size: {trade.size}"
    
    if trade.price < 0 or trade.price > 1:
        return False, f"Invalid trade price: {trade.price}"
    
    return True, None


def validate_user_data(user: UserInfo) -> tuple[bool, Optional[str]]:
    """Validate that user data is complete.
    
    Args:
        user: The user to validate.
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not user.address:
        return False, "Missing user address"
    
    if user.trade_count < 0:
        return False, f"Invalid trade count: {user.trade_count}"
    
    return True, None
