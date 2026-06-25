import logging
import httpx
from datetime import datetime, timezone
from app.config import settings

logger = logging.getLogger(__name__)

POINTS_URL = "https://api.weather.gov/points/{lat},{lon}"
HEADERS = {"User-Agent": f"weather-tracker ({settings.contact_email})"}


async def poll_forecasts(lat: float, lon: float, hourly_url: str | None = None) -> tuple[list[dict], str]:
    try:
        async with httpx.AsyncClient(follow_redirects=True) as client:
            if hourly_url is None:
                hourly_url = await resolve_hourly_url(client, lat, lon)

            forecast_resp = await client.get(hourly_url, headers=HEADERS)

            if forecast_resp.status_code == 404:
                logger.warning(f"Hourly URL returned 404 for ({lat}, {lon}), re-resolving")
                hourly_url = await resolve_hourly_url(client, lat, lon)
                forecast_resp = await client.get(hourly_url, headers=HEADERS)

            forecast_resp.raise_for_status()
            periods = forecast_resp.json()["properties"]["periods"]

    except httpx.HTTPStatusError as e:
        logger.error(f"HTTP error fetching forecast for ({lat}, {lon}): {e.response.status_code}")
        raise
    except httpx.RequestError as e:
        logger.error(f"Network error fetching forecast for ({lat}, {lon}): {e}")
        raise
    except (KeyError, ValueError) as e:
        logger.error(f"Unexpected response format from weather.gov for ({lat}, {lon}): {e}")
        raise

    if not periods:
        logger.warning(f"No forecast periods returned for ({lat}, {lon})")
        return [], hourly_url

    retrieved_at = datetime.now(timezone.utc)

    forecasts = []
    for period in periods:
        try:
            start = datetime.fromisoformat(period["startTime"])
            start_utc = start.astimezone(timezone.utc)
            if (start_utc - retrieved_at).total_seconds() > 72 * 3600:
                break
            forecasts.append({
                "lat": lat,
                "lon": lon,
                "retrieved_at": retrieved_at.isoformat(),
                "forecast_time": start_utc.isoformat(),
                "temperature": period["temperature"],
                "temperature_unit": period["temperatureUnit"],
            })
        except (KeyError, ValueError) as e:
            logger.warning(f"Skipping malformed forecast period for ({lat}, {lon}): {e}")
            continue

    return forecasts, hourly_url


async def resolve_hourly_url(client: httpx.AsyncClient, lat: float, lon: float) -> str:
    logger.info(f"Resolving forecast URL for ({lat}, {lon})")
    try:
        resp = await client.get(
            POINTS_URL.format(lat=lat, lon=lon),
            headers=HEADERS,
        )
        resp.raise_for_status()
        return resp.json()["properties"]["forecastHourly"]
    except httpx.HTTPStatusError as e:
        logger.error(f"HTTP error resolving points URL for ({lat}, {lon}): {e.response.status_code}")
        raise
    except httpx.RequestError as e:
        logger.error(f"Network error resolving points URL for ({lat}, {lon}): {e}")
        raise
    except (KeyError, ValueError) as e:
        logger.error(f"Unexpected response format from points URL for ({lat}, {lon}): {e}")
        raise