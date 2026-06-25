import sqlite3
from datetime import date
from app.config import settings

DB_PATH = settings.db_path


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                hourly_url TEXT NOT NULL,
                UNIQUE(lat, lon)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS forecasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                retrieved_at TEXT NOT NULL,
                forecast_time TEXT NOT NULL,
                temperature REAL NOT NULL,
                temperature_unit TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_forecasts_lookup
            ON forecasts (lat, lon, forecast_time)
        """)


def store_forecasts(forecasts: list[dict]):
    with get_connection() as conn:
        conn.executemany("""
            INSERT INTO forecasts (lat, lon, retrieved_at, forecast_time, temperature, temperature_unit)
            VALUES (:lat, :lon, :retrieved_at, :forecast_time, :temperature, :temperature_unit)
        """, forecasts)

def get_forecast_extremes(lat: float, lon: float, day: date, hour: int) -> dict | None:
    # match on forecast_time for the given date and hour (stored as ISO strings in UTC)
    time_pattern = f"{day.isoformat()}T{hour:02d}:%"

    with get_connection() as conn:
        row = conn.execute("""
            SELECT
                MAX(temperature) as max_temp,
                MIN(temperature) as min_temp,
                temperature_unit
            FROM forecasts
            WHERE lat = ? AND lon = ?
            AND forecast_time LIKE ?
        """, (lat, lon, time_pattern)).fetchone()

    if row is None or row["max_temp"] is None:
        return None

    return {
        "lat": lat,
        "lon": lon,
        "day": day.isoformat(),
        "hour": hour,
        "max_temp": row["max_temp"],
        "min_temp": row["min_temp"],
        "temperature_unit": row["temperature_unit"],
    }

def get_hourly_url(lat: float, lon: float) -> str | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT hourly_url FROM locations WHERE lat = ? AND lon = ?",
            (lat, lon)
        ).fetchone()
    return row["hourly_url"] if row else None

def upsert_location(lat: float, lon: float, hourly_url: str):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO locations (lat, lon, hourly_url)
            VALUES (?, ?, ?)
            ON CONFLICT(lat, lon) DO UPDATE SET hourly_url = excluded.hourly_url
        """, (lat, lon, hourly_url))

def get_all_locations() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT lat, lon FROM locations").fetchall()
    return [{"lat": row["lat"], "lon": row["lon"]} for row in rows]