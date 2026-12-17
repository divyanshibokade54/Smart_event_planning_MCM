from pathlib import Path
import os


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DB = PROJECT_ROOT / "medical_camp.db"


class Settings:
    database_url = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{DEFAULT_DB.as_posix()}",
    )


settings = Settings()