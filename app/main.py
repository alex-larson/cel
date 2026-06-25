import logging
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Query, HTTPException
from datetime import date
from app.config import settings
from app.database import init_db, get_forecast_extremes, get_all_locations, upsert_location, get_hourly_url, store_forecasts
from app.poll import poll_forecasts
from app.models import ForecastExtremesResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


def schedule_location(lat: float, lon: float):
    job_id = f"poll_{lat}_{lon}"
    if scheduler.get_job(job_id):
        return
    scheduler.add_job(
        poll_and_store,
        "interval",
        minutes=settings.poll_interval_minutes,
        args=[lat, lon],
        id=job_id,
    )
    logger.info(f"Scheduled polling for ({lat}, {lon}) every {settings.poll_interval_minutes} minutes")


async def poll_and_store(lat: float, lon: float):
    logger.info(f"Polling forecast for ({lat}, {lon})")
    try:
        hourly_url = get_hourly_url(lat, lon)
        forecasts, hourly_url = await poll_forecasts(lat, lon, hourly_url)
        upsert_location(lat, lon, hourly_url)
        if forecasts:
            store_forecasts(forecasts)
            logger.info(f"Stored {len(forecasts)} forecast records for ({lat}, {lon})")
        else:
            logger.warning(f"No forecast records to store for ({lat}, {lon})")
    except Exception as e:
        logger.error(f"Failed to poll forecast for ({lat}, {lon}): {e}")
        raise


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler.start()
    for location in get_all_locations():
        schedule_location(location["lat"], location["lon"])
    yield
    scheduler.shutdown()


app = FastAPI(title="Weather Forecast Tracker", lifespan=lifespan)


@app.get("/forecast/extremes", response_model=ForecastExtremesResponse)
async def forecast_extremes(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude"),
    day: date = Query(..., description="Date (YYYY-MM-DD)"),
    hour: int = Query(..., ge=0, le=23, description="UTC hour of day (0-23)"),
):
    if get_hourly_url(lat, lon) is None:
        logger.info(f"New location ({lat}, {lon}), triggering initial poll")
        try:
            await poll_and_store(lat, lon)
            schedule_location(lat, lon)
        except Exception as e:
            logger.error(f"Initial poll failed for ({lat}, {lon}): {e}")
            raise HTTPException(status_code=503, detail="Unable to retrieve forecast data for this location")

    result = get_forecast_extremes(lat, lon, day, hour)
    if result is None:
        raise HTTPException(status_code=404, detail="No forecast data found for the specified parameters")
    return result