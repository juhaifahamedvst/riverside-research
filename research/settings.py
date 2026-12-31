"""All settings in one place. They come from the environment, and never from the code."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    db_host: str = "127.0.0.1"
    db_port: int = 5486
    db_name: str = "research"
    owner_password: SecretStr = SecretStr("")  # only for migrations and backups
    door_password: SecretStr = SecretStr("")
    helper_password: SecretStr = SecretStr("")
    night_password: SecretStr = SecretStr("")
    redis_url: str = "redis://127.0.0.1:6386/0"
    model_host: str = "http://127.0.0.1:11434"
    model: str = "qwen3:4b-instruct"
    model_threads: int = 0  # 0: Ollama decides. Try the number of logical cores, and measure
    secret: SecretStr = SecretStr("")  # signs the login cookies and makes the pseudonyms
    secure_cookie: bool = True  # false only for http://127.0.0.1
    questions_per_hour: int = 20
    room_in_line: int = 30
    keep_days: int = 30
    embed_threads: int = 4  # processor cores for one worker of the night shift
    traces: str = "file"  # or "langfuse"
    version: str = "dev"

    def database(self, role: str) -> str:
        """The address for one role: owner, door, helper or night."""
        password = getattr(self, f"{role}_password").get_secret_value()
        user = "postgres" if role == "owner" else role
        return (
            f"host={self.db_host} port={self.db_port} dbname={self.db_name}"
            f" user={user} password={password}"
        )


@lru_cache
def settings() -> Settings:
    return Settings()
