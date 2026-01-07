"""Data models for Polymarket Monitor Bot."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class EnrichedTrade:
    """Represents a single trade with enriched data from Polymarket API.
    
    The Polymarket trades API returns trades with embedded user and market info.
    
    Attributes:
        id: Unique trade identifier (transactionHash).
        proxy_wallet: User's proxy wallet address.
        side: Trade side (BUY or SELL).
        asset: Token ID.
        condition_id: Market condition ID.
        size: Number of tokens traded.
        price: Price per token (0-1 range).
        timestamp: Timestamp when the trade was executed.
        title: Market title/question.
        slug: Market URL slug.
        event_slug: Event URL slug.
        icon: Market icon URL.
        outcome: The outcome name (Yes/No or specific outcome).
        outcome_index: Index of the outcome.
        name: User's display name.
        pseudonym: User's pseudonym.
        transaction_hash: Transaction hash.
    """
    
    id: str  # transactionHash
    proxy_wallet: str
    side: str
    asset: str
    condition_id: str
    size: float
    price: float
    timestamp: datetime
    title: str = ""
    slug: str = ""
    event_slug: str = ""
    icon: str = ""
    outcome: str = ""
    outcome_index: int = 0
    name: str = ""
    pseudonym: str = ""
    bio: str = ""
    transaction_hash: str = ""
    
    @property
    def bet_usd(self) -> float:
        """Calculate the USD value of this trade.
        
        The bet value is size * price, representing the cost basis.
        """
        return self.size * self.price
    
    @property
    def display_name(self) -> str:
        """Get the best available display name for the user."""
        if self.name:
            return self.name
        if self.pseudonym:
            return self.pseudonym
        # Truncate wallet address for display
        if self.proxy_wallet:
            return f"{self.proxy_wallet[:6]}...{self.proxy_wallet[-4:]}"
        return "Unknown"
    
    @property
    def market_url(self) -> str:
        """Get the Polymarket URL for this market."""
        if self.event_slug:
            return f"https://polymarket.com/event/{self.event_slug}"
        if self.slug:
            return f"https://polymarket.com/market/{self.slug}"
        return "https://polymarket.com"
    
    @property
    def profile_url(self) -> str:
        """Get the Polymarket profile URL for this user."""
        return f"https://polymarket.com/profile/{self.proxy_wallet}"
    
    @classmethod
    def from_api_response(cls, data: dict) -> "EnrichedTrade":
        """Create an EnrichedTrade instance from API response data.
        
        Args:
            data: Dictionary from the Polymarket trades API.
            
        Returns:
            EnrichedTrade instance.
        """
        # Handle timestamp
        timestamp_raw = data.get("timestamp")
        if isinstance(timestamp_raw, (int, float)):
            timestamp = datetime.utcfromtimestamp(timestamp_raw)
        elif isinstance(timestamp_raw, str):
            try:
                timestamp = datetime.fromisoformat(timestamp_raw.replace("Z", "+00:00"))
            except ValueError:
                try:
                    timestamp = datetime.utcfromtimestamp(float(timestamp_raw))
                except:
                    timestamp = datetime.utcnow()
        else:
            timestamp = datetime.utcnow()
        
        transaction_hash = data.get("transactionHash", "")
        
        return cls(
            id=transaction_hash or str(data.get("id", "")),
            proxy_wallet=data.get("proxyWallet", ""),
            side=data.get("side", "").upper(),
            asset=str(data.get("asset", "")),
            condition_id=data.get("conditionId", ""),
            size=float(data.get("size", 0)),
            price=float(data.get("price", 0)),
            timestamp=timestamp,
            title=data.get("title", ""),
            slug=data.get("slug", ""),
            event_slug=data.get("eventSlug", ""),
            icon=data.get("icon", ""),
            outcome=data.get("outcome", ""),
            outcome_index=int(data.get("outcomeIndex", 0)),
            name=data.get("name", ""),
            pseudonym=data.get("pseudonym", ""),
            bio=data.get("bio", ""),
            transaction_hash=transaction_hash,
        )


@dataclass
class Trade:
    """Represents a single trade on Polymarket (legacy model).
    
    Attributes:
        id: Unique trade identifier.
        taker: Taker's wallet address.
        maker: Maker's wallet address.
        market: Market condition ID.
        asset: Token ID.
        side: Trade side (BUY or SELL).
        size: Number of tokens traded.
        price: Price per token (0-1 range).
        match_time: Timestamp when the trade was executed.
        outcome: The outcome name (Yes/No or specific outcome).
    """
    
    id: str
    taker: str
    maker: str
    market: str  # conditionId
    asset: str   # tokenId
    side: str    # BUY or SELL
    size: float
    price: float
    match_time: datetime
    outcome: str = ""
    
    @property
    def bet_usd(self) -> float:
        """Calculate the USD value of this trade.
        
        The bet value is size * price, representing the cost basis.
        """
        return self.size * self.price
    
    @classmethod
    def from_api_response(cls, data: dict) -> "Trade":
        """Create a Trade instance from API response data.
        
        Args:
            data: Dictionary from the Polymarket trades API.
            
        Returns:
            Trade instance.
            
        Note:
            The actual API response includes enriched data:
            - proxyWallet: User's wallet address
            - transactionHash: Unique transaction hash (used as ID)
            - title, slug, eventSlug: Market info
            - name, pseudonym: User info
        """
        # Handle different timestamp formats
        match_time_str = data.get("match_time") or data.get("matchTime") or data.get("timestamp")
        if isinstance(match_time_str, str):
            # Try parsing ISO format
            try:
                match_time = datetime.fromisoformat(match_time_str.replace("Z", "+00:00"))
            except ValueError:
                # Try Unix timestamp as string
                match_time = datetime.utcfromtimestamp(float(match_time_str))
        elif isinstance(match_time_str, (int, float)):
            match_time = datetime.utcfromtimestamp(match_time_str)
        else:
            match_time = datetime.utcnow()
        
        # API uses proxyWallet for the user address, transactionHash as unique ID
        trade_id = data.get("id") or data.get("transactionHash") or ""
        taker = data.get("taker") or data.get("proxyWallet") or ""
        
        return cls(
            id=str(trade_id),
            taker=taker,
            maker=data.get("maker", ""),
            market=data.get("market", "") or data.get("conditionId", ""),
            asset=str(data.get("asset", "") or data.get("tokenId", "")),
            side=data.get("side", "").upper(),
            size=float(data.get("size", 0)),
            price=float(data.get("price", 0)),
            match_time=match_time,
            outcome=data.get("outcome", ""),
        )


@dataclass
class UserInfo:
    """Represents user profile and statistics.
    
    Attributes:
        address: User's wallet address.
        username: Display name (if set).
        pseudonym: Auto-generated pseudonym.
        trade_count: Number of markets the user has traded in.
        first_activity: Timestamp of user's first activity.
    """
    
    address: str
    username: Optional[str] = None
    pseudonym: Optional[str] = None
    trade_count: int = 0
    first_activity: Optional[datetime] = None
    
    @property
    def display_name(self) -> str:
        """Get the best available display name for this user."""
        if self.username:
            return self.username
        if self.pseudonym:
            return self.pseudonym
        # Truncate wallet address for display
        return f"{self.address[:6]}...{self.address[-4:]}"
    
    @property
    def account_age_days(self) -> int:
        """Calculate account age in days from first activity."""
        if not self.first_activity:
            return 0
        delta = datetime.utcnow() - self.first_activity
        return max(0, delta.days)
    
    @property
    def profile_url(self) -> str:
        """Get the Polymarket profile URL for this user."""
        return f"https://polymarket.com/profile/{self.address}"


@dataclass
class MarketInfo:
    """Represents market metadata.
    
    Attributes:
        condition_id: Market's condition ID.
        title: Market question/title.
        slug: URL slug for the market.
        event_slug: Event URL slug (if part of an event).
        outcomes: List of outcome names.
        image_url: Market image URL.
    """
    
    condition_id: str
    title: str
    slug: str
    event_slug: Optional[str] = None
    outcomes: list[str] = field(default_factory=list)
    image_url: Optional[str] = None
    
    @property
    def url(self) -> str:
        """Get the Polymarket URL for this market."""
        if self.event_slug:
            return f"https://polymarket.com/event/{self.event_slug}"
        return f"https://polymarket.com/market/{self.slug}"
    
    @classmethod
    def from_api_response(cls, data: dict) -> "MarketInfo":
        """Create a MarketInfo instance from API response data.
        
        Args:
            data: Dictionary from the Polymarket Gamma API.
            
        Returns:
            MarketInfo instance.
        """
        # Handle outcomes - could be a string or list
        outcomes_raw = data.get("outcomes", [])
        if isinstance(outcomes_raw, str):
            # Parse JSON string if needed
            import json
            try:
                outcomes = json.loads(outcomes_raw)
            except (json.JSONDecodeError, TypeError):
                outcomes = [outcomes_raw]
        else:
            outcomes = outcomes_raw if outcomes_raw else []
        
        return cls(
            condition_id=data.get("conditionId", "") or data.get("condition_id", ""),
            title=data.get("question", "") or data.get("title", ""),
            slug=data.get("slug", ""),
            event_slug=data.get("eventSlug", "") or data.get("event_slug", ""),
            outcomes=outcomes,
            image_url=data.get("image", "") or data.get("icon", ""),
        )


@dataclass
class AlertData:
    """Complete data for a bet alert notification.
    
    Combines trade, user, and market information for sending notifications.
    """
    
    trade: Trade
    user: UserInfo
    market: MarketInfo
    
    @property
    def bet_usd(self) -> float:
        """Get the bet amount in USD."""
        return self.trade.bet_usd
    
    @property
    def market_title(self) -> str:
        """Get the market title."""
        return self.market.title or "Unknown Market"
    
    @property
    def market_url(self) -> str:
        """Get the market URL."""
        return self.market.url
    
    @property
    def user_display_name(self) -> str:
        """Get the user's display name."""
        return self.user.display_name
    
    @property
    def user_profile_url(self) -> str:
        """Get the user's profile URL."""
        return self.user.profile_url
    
    @property
    def account_age_days(self) -> int:
        """Get the user's account age in days."""
        return self.user.account_age_days
    
    @property
    def lifetime_bets(self) -> int:
        """Get the user's lifetime bet count (markets traded)."""
        return self.user.trade_count
    
    @property
    def timestamp(self) -> datetime:
        """Get the trade timestamp."""
        return self.trade.match_time


@dataclass 
class EnrichedAlertData:
    """Alert data using the enriched trade format.
    
    This uses the EnrichedTrade which contains all data in one object.
    """
    
    trade: EnrichedTrade
    trade_count: int  # User's lifetime trade count
    first_activity: Optional[datetime] = None  # For account age
    
    @property
    def bet_usd(self) -> float:
        return self.trade.bet_usd
    
    @property
    def market_title(self) -> str:
        return self.trade.title or "Unknown Market"
    
    @property
    def market_url(self) -> str:
        return self.trade.market_url
    
    @property
    def user_display_name(self) -> str:
        return self.trade.display_name
    
    @property
    def user_profile_url(self) -> str:
        return self.trade.profile_url
    
    @property
    def account_age_days(self) -> int:
        if not self.first_activity:
            return 0
        delta = datetime.utcnow() - self.first_activity
        return max(0, delta.days)
    
    @property
    def lifetime_bets(self) -> int:
        return self.trade_count
    
    @property
    def timestamp(self) -> datetime:
        return self.trade.timestamp
    
    @property
    def side(self) -> str:
        return self.trade.side
    
    @property
    def outcome(self) -> str:
        return self.trade.outcome
    
    @property
    def icon(self) -> str:
        return self.trade.icon
