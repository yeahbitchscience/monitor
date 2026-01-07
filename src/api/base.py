"""Base HTTP client with rate limiting and error handling."""

import asyncio
import logging
import time
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)


class RateLimiter:
    """Token bucket rate limiter for API requests.
    
    Implements a simple token bucket algorithm to limit request rate.
    """
    
    def __init__(self, requests_per_second: float = 10.0):
        """Initialize the rate limiter.
        
        Args:
            requests_per_second: Maximum requests per second allowed.
        """
        self.requests_per_second = requests_per_second
        self.min_interval = 1.0 / requests_per_second
        self.last_request_time = 0.0
        self._lock = asyncio.Lock()
    
    async def acquire(self) -> None:
        """Wait until a request can be made within rate limits."""
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_request_time
            
            if elapsed < self.min_interval:
                wait_time = self.min_interval - elapsed
                await asyncio.sleep(wait_time)
            
            self.last_request_time = time.monotonic()


class BaseAPIClient:
    """Base HTTP client with rate limiting, retries, and error handling.
    
    Provides common functionality for all Polymarket API clients.
    """
    
    def __init__(
        self,
        base_url: str,
        requests_per_second: float = 10.0,
        max_retries: int = 3,
        timeout: float = 30.0,
    ):
        """Initialize the API client.
        
        Args:
            base_url: Base URL for the API.
            requests_per_second: Rate limit for requests.
            max_retries: Maximum retry attempts for failed requests.
            timeout: Request timeout in seconds.
        """
        self.base_url = base_url.rstrip("/")
        self.rate_limiter = RateLimiter(requests_per_second)
        self.max_retries = max_retries
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "PolymarketMonitorBot/1.0",
                },
            )
        return self._client
    
    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
    
    async def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[dict[str, Any]] = None,
        **kwargs: Any,
    ) -> dict[str, Any] | list[Any]:
        """Make an HTTP request with rate limiting and retries.
        
        Args:
            method: HTTP method (GET, POST, etc.).
            endpoint: API endpoint path.
            params: Query parameters.
            **kwargs: Additional arguments passed to httpx.
            
        Returns:
            Parsed JSON response.
            
        Raises:
            httpx.HTTPError: If the request fails after all retries.
        """
        client = await self._get_client()
        url = f"{endpoint}"
        
        last_error: Optional[Exception] = None
        
        for attempt in range(self.max_retries):
            try:
                # Wait for rate limiter
                await self.rate_limiter.acquire()
                
                response = await client.request(
                    method,
                    url,
                    params=params,
                    **kwargs,
                )
                
                # Handle rate limit responses
                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", 2 ** attempt))
                    logger.warning(
                        f"Rate limited on {endpoint}, waiting {retry_after}s"
                    )
                    await asyncio.sleep(retry_after)
                    continue
                
                # Raise for other HTTP errors
                response.raise_for_status()
                
                return response.json()
                
            except httpx.HTTPStatusError as e:
                last_error = e
                if e.response.status_code >= 500:
                    # Server error, retry with backoff
                    wait_time = 2 ** attempt
                    logger.warning(
                        f"Server error on {endpoint} (attempt {attempt + 1}/{self.max_retries}), "
                        f"waiting {wait_time}s: {e}"
                    )
                    await asyncio.sleep(wait_time)
                else:
                    # Client error, don't retry
                    logger.error(f"Client error on {endpoint}: {e}")
                    raise
                    
            except httpx.RequestError as e:
                last_error = e
                wait_time = 2 ** attempt
                logger.warning(
                    f"Request error on {endpoint} (attempt {attempt + 1}/{self.max_retries}), "
                    f"waiting {wait_time}s: {e}"
                )
                await asyncio.sleep(wait_time)
        
        # All retries exhausted
        if last_error:
            logger.error(f"All retries exhausted for {endpoint}: {last_error}")
            raise last_error
        
        raise RuntimeError(f"Request to {endpoint} failed with no error captured")
    
    async def get(
        self,
        endpoint: str,
        params: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any] | list[Any]:
        """Make a GET request.
        
        Args:
            endpoint: API endpoint path.
            params: Query parameters.
            
        Returns:
            Parsed JSON response.
        """
        return await self._request("GET", endpoint, params=params)
    
    async def post(
        self,
        endpoint: str,
        data: Optional[dict[str, Any]] = None,
        params: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any] | list[Any]:
        """Make a POST request.
        
        Args:
            endpoint: API endpoint path.
            data: Request body data.
            params: Query parameters.
            
        Returns:
            Parsed JSON response.
        """
        return await self._request("POST", endpoint, params=params, json=data)
