"""HTTP transport for a separately authorized, explicitly configured machine-readable feed."""
import asyncio
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx
from scrapy.robotstxt import ProtegoRobotParser

AGENT = "PropertyDataCollector"


def retry_delay(value, default):
    if value is None:
        return default
    try:
        return max(default, int(value))
    except ValueError:
        try:
            return max(default, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return default


async def fetch_feed(url, *, timeout=15, retries=2, delay=2, max_bytes=10_000_000, transport=None):
    target = urlsplit(url)
    if target.scheme != "https" or not target.hostname or target.username or target.fragment:
        raise ValueError("Authorized feed requires an HTTPS URL without embedded credentials or fragments")
    extension = target.path.rsplit(".", 1)[-1].lower()
    if extension not in {"csv", "json"}:
        raise ValueError("Authorized feed URL must end in .csv or .json")
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, transport=transport,
                                 headers={"User-Agent": AGENT}) as client:
        async def download(address):
            for attempt in range(retries + 1):
                wait = delay * 2 ** attempt
                try:
                    async with client.stream("GET", address) as response:
                        if response.status_code in {429, 502, 503, 504} and attempt < retries:
                            wait = retry_delay(response.headers.get("Retry-After"), wait)
                        else:
                            response.raise_for_status()
                            body = bytearray()
                            async for chunk in response.aiter_bytes():
                                body.extend(chunk)
                                if len(body) > max_bytes:
                                    raise ValueError("Feed exceeds size limit")
                            return bytes(body)
                except (httpx.TimeoutException, httpx.NetworkError):
                    if attempt >= retries:
                        raise
                if wait > 120:
                    raise ValueError("Server requires a longer retry delay")
                await asyncio.sleep(wait)
            raise RuntimeError("Retry budget exhausted")

        robots = await download(f"https://{target.netloc}/robots.txt")
        if robots.lstrip().startswith(b"<") or not ProtegoRobotParser.from_crawler(None, robots).allowed(url, AGENT):
            raise ValueError("Feed access could not be verified against robots.txt")
        await asyncio.sleep(delay)
        body = await download(url)
        if body.lstrip().startswith(b"<"):
            raise ValueError("Authorized feed returned HTML instead of data")
        return "feed." + extension, body
