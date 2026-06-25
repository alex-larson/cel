from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    poll_interval_minutes: int = 60
    contact_email: str
    db_path: str = "/data/weather.db"

    class Config:
        env_file = ".env"


settings = Settings()