# Weather Forecast Tracker

A Dockerized Python application that tracks variation in weather temperature forecasts over time for a given location, using the [weather.gov API](https://www.weather.gov/documentation/services-web-api) and a local SQLite datastore.

---

## Requirements

- Docker
- Docker Compose

---

## Configuration

Create a `.env` file in the project root. An example is provided in `.env.example`.

| Variable | Required | Default | Description |
|---|---|---|---|
| `CONTACT_EMAIL` | Yes | | Email included in weather.gov API requests per their requirements |
| `POLL_INTERVAL_MINUTES` | No | 60 | How often to re-fetch forecasts for tracked locations |
| `DB_PATH` | No | `/data/weather.db` | Path to the SQLite database file |

---

## Building and Running

```bash
docker-compose up --build
```

The API will be available at `http://localhost:8000`. Interactive documentation is available at `http://localhost:8000/docs`.

---

## Usage

### `GET /forecast/extremes`

Returns the highest and lowest recorded forecast temperature for a given location, date, and hour across all stored forecast snapshots.

| Parameter | Type | Description |
|---|---|---|
| `lat` | float | Latitude |
| `lon` | float | Longitude |
| `day` | string | Date in `YYYY-MM-DD` format |
| `hour` | integer | UTC hour of day (0-23) |

**Example request:**

```bash
curl "http://localhost:8000/forecast/extremes?lat=48.7747&lon=-122.4818&day=2026-05-15&hour=14"
```

**Example response:**

```json
{
  "lat": 48.7747,
  "lon": -122.4818,
  "day": "2026-05-15",
  "hour": 14,
  "max_temp": 68.0,
  "min_temp": 63.0,
  "temperature_unit": "F"
}
```

On the first request for a new location, the application will immediately poll weather.gov and begin scheduling recurring polls at the configured interval. Subsequent requests use data already in the database.

---

## Assumptions

1. **Forecast window:** The application stores hourly forecasts for the next 72 hours at the time of each retrieval. Forecast snapshots are retained indefinitely, which is what makes the min/max comparison meaningful over time.

2. **Location registration:** Locations are not pre-configured. Polling begins automatically on the first API request for a given lat/lon and recurs at the configured interval thereafter. On container restart, all previously seen locations resume polling.

3. **Coordinate normalization:** The weather.gov API normalizes coordinates to reduced decimal precision and issues a 301 redirect. The application follows redirects transparently.

4. **Two-step API lookup:** The weather.gov API does not accept lat/lon directly for forecast queries. The application first resolves a lat/lon to a forecast office URL via `/points/{lat},{lon}`, then fetches the hourly forecast from that URL. The resolved URL is cached per location to avoid redundant lookups.

5. **Temperature units:** Temperatures are stored alongside their unit as returned by weather.gov (Fahrenheit by default). No unit conversion is performed.

6. **Single location per poll cycle:** All known locations are polled on the same interval. A production implementation would use a proper job queue with per-location scheduling to handle scale.

7. **Data store:** SQLite is used for simplicity and portability. A production implementation would use a more robust database such as PostgreSQL, with a connection pool managed by SQLAlchemy or similar.

8. **Schema normalization:** Latitude and longitude are stored directly on the `forecasts` table rather than as a foreign key to the `locations` table. This avoids a join on every forecast query at the cost of some redundancy.
