from pydantic import BaseModel
from datetime import date


class ForecastExtremesResponse(BaseModel):
    lat: float
    lon: float
    day: str
    hour: int
    max_temp: float
    min_temp: float
    temperature_unit: str