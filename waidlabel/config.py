from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Konfiguration über `.env` bzw. Umgebungsvariablen mit Präfix `WAIDLABEL_`."""

    model_config = SettingsConfigDict(env_prefix="WAIDLABEL_", env_file=".env", extra="ignore")

    data_dir: Path = Path("data")
    # Leer = SQLite in data_dir/waidlabel.db
    database_url: str = ""
    host: str = "0.0.0.0"
    port: int = 8080
    # Gebautes Frontend (Vite-Ausgabe). Leer = waidlabel/web/dist im Paket
    frontend_dir: Path | None = None
    backup_keep_days: int = 14
    # Reverse Proxys (IP oder Netz, mit Komma getrennt), deren X-Forwarded-*-Angaben gelten.
    # Nur die des eigenen Proxys eintragen: Wer hier steht, kann jede Absender-IP vorgeben.
    trusted_proxies: str = "127.0.0.1"
    # Obergrenze für hochgeladene Sicherungen
    max_backup_mb: int = 2048

    @property
    def db_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'waidlabel.db').resolve()}"

    @property
    def dist_dir(self) -> Path:
        return self.frontend_dir or Path(__file__).parent / "web" / "dist"


@lru_cache
def get_settings() -> Settings:
    return Settings()
