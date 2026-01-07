"""Utility helper functions."""

from datetime import datetime
from typing import Optional


def format_address(address: str, prefix_len: int = 6, suffix_len: int = 4) -> str:
    """Format a wallet address for display.
    
    Args:
        address: Full wallet address.
        prefix_len: Number of characters to show at start.
        suffix_len: Number of characters to show at end.
        
    Returns:
        Truncated address like "0x1234...abcd".
    """
    if not address:
        return "Unknown"
    
    if len(address) <= prefix_len + suffix_len + 3:
        return address
    
    return f"{address[:prefix_len]}...{address[-suffix_len:]}"


def format_usd(amount: float) -> str:
    """Format a USD amount for display.
    
    Args:
        amount: Amount in USD.
        
    Returns:
        Formatted string like "$1,234.56".
    """
    return f"${amount:,.2f}"


def parse_timestamp(
    value: str | int | float | None,
    default: Optional[datetime] = None,
) -> Optional[datetime]:
    """Parse various timestamp formats to datetime.
    
    Args:
        value: Timestamp as ISO string, Unix timestamp, or None.
        default: Default value if parsing fails.
        
    Returns:
        Parsed datetime or default.
    """
    if value is None:
        return default
    
    if isinstance(value, datetime):
        return value
    
    if isinstance(value, (int, float)):
        try:
            # Assume Unix timestamp in seconds
            return datetime.utcfromtimestamp(value)
        except (ValueError, OSError):
            return default
    
    if isinstance(value, str):
        # Try ISO format
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            pass
        
        # Try as Unix timestamp string
        try:
            return datetime.utcfromtimestamp(float(value))
        except (ValueError, OSError):
            pass
    
    return default


def calculate_days_since(dt: Optional[datetime]) -> int:
    """Calculate days since a given datetime.
    
    Args:
        dt: The datetime to calculate from.
        
    Returns:
        Number of days since dt, or 0 if dt is None.
    """
    if dt is None:
        return 0
    
    delta = datetime.utcnow() - dt
    return max(0, delta.days)


def is_valid_eth_address(address: str) -> bool:
    """Check if a string is a valid Ethereum address.
    
    Args:
        address: The address to validate.
        
    Returns:
        True if valid.
    """
    if not address:
        return False
    
    if not address.startswith("0x"):
        return False
    
    if len(address) != 42:
        return False
    
    # Check that all characters after 0x are hex
    try:
        int(address[2:], 16)
        return True
    except ValueError:
        return False


def truncate_string(s: str, max_len: int = 100, suffix: str = "...") -> str:
    """Truncate a string to a maximum length.
    
    Args:
        s: String to truncate.
        max_len: Maximum length including suffix.
        suffix: Suffix to add if truncated.
        
    Returns:
        Truncated string.
    """
    if len(s) <= max_len:
        return s
    
    return s[:max_len - len(suffix)] + suffix
