"""Configuration management for Polymarket Monitor Bot."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv


@dataclass
class Config:
    """Application configuration loaded from environment variables."""
    
    # Discord webhooks
    discord_webhook_url: str  # Default/standard alerts
    discord_webhook_high_confidence: Optional[str]  # Price < 0.20
    discord_webhook_whale: Optional[str]  # Bet > $9999
    
    # Filtering thresholds
    min_bet_usd: float
    max_user_bets: int
    max_price: float
    
    # Tier thresholds
    high_confidence_price: float  # Alert to high confidence channel if price < this
    whale_bet_threshold: float  # Alert to whale channel if bet > this
    
    # Polling
    poll_interval_seconds: int
    trades_per_fetch: int
    cache_ttl_seconds: int
    
    # Logging
    log_level: str
    
    # Mode
    dry_run: bool
    
    # API Base URLs (not configurable, but centralized here)
    data_api_base_url: str = "https://data-api.polymarket.com"
    gamma_api_base_url: str = "https://gamma-api.polymarket.com"
    
    # Rate limiting
    requests_per_second: float = 10.0  # Conservative rate limit
    
    @classmethod
    def from_env(cls, env_file: str | None = None) -> "Config":
        """Load configuration from environment variables.
        
        Args:
            env_file: Optional path to .env file. If None, looks for .env in current dir.
            
        Returns:
            Config instance with loaded values.
            
        Raises:
            ValueError: If required environment variables are missing.
        """
        # Load .env file if it exists
        if env_file:
            load_dotenv(env_file)
        else:
            # Look for .env in the project root
            project_root = Path(__file__).parent.parent
            env_path = project_root / ".env"
            if env_path.exists():
                load_dotenv(env_path)
            else:
                load_dotenv()  # Try default locations
        
        # Get required values
        discord_webhook_url = os.getenv("DISCORD_WEBHOOK_URL")
        if not discord_webhook_url:
            raise ValueError("DISCORD_WEBHOOK_URL environment variable is required")
        
        return cls(
            # Discord webhooks
            discord_webhook_url=discord_webhook_url,
            discord_webhook_high_confidence=os.getenv("DISCORD_WEBHOOK_HIGH_CONFIDENCE"),
            discord_webhook_whale=os.getenv("DISCORD_WEBHOOK_WHALE"),
            
            # Filtering thresholds
            min_bet_usd=float(os.getenv("MIN_BET_USD", "950.0")),
            max_user_bets=int(os.getenv("MAX_USER_BETS", "20")),
            max_price=float(os.getenv("MAX_PRICE", "0.70")),
            
            # Tier thresholds
            high_confidence_price=float(os.getenv("HIGH_CONFIDENCE_PRICE", "0.20")),
            whale_bet_threshold=float(os.getenv("WHALE_BET_THRESHOLD", "9999.0")),
            
            # Polling
            poll_interval_seconds=int(os.getenv("POLL_INTERVAL_SECONDS", "5")),
            trades_per_fetch=int(os.getenv("TRADES_PER_FETCH", "500")),
            cache_ttl_seconds=int(os.getenv("CACHE_TTL_SECONDS", "300")),
            
            # Other
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            dry_run=os.getenv("DRY_RUN", "false").lower() in ("true", "1", "yes"),
        )


def get_config() -> Config:
    """Get the application configuration.
    
    This is a convenience function that loads config from environment.
    
    Returns:
        Config instance.
    """
    return Config.from_env()
