
import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Load environment variables if a local .env file exists.
# No .env file needs to be committed to GitHub.
load_dotenv()


def normalize_database_url(value: str) -> str:
    """Use the installed psycopg 3 driver for provider-issued PostgreSQL URLs."""
    for prefix in ("postgres://", "postgresql://"):
        if value.startswith(prefix):
            return "postgresql+psycopg://" + value[len(prefix):]
    return value


@dataclass(frozen=True)
class Settings:
    APP_NAME: str = os.getenv(
        "APP_NAME",
        "RetainCart Backend"
    )

    APP_VERSION: str = os.getenv(
        "APP_VERSION",
        "1.0.0"
    )

    DATABASE_URL: str = normalize_database_url(os.getenv(
        "DATABASE_URL",
        "sqlite:///./retaincart-demo.db"
    ))

    REVERSE_SHIPPING_FEE: float = float(
        os.getenv("REVERSE_SHIPPING_FEE", "140.0")
    )

    RESTOCKING_REFURBISHMENT_LOSS: float = float(
        os.getenv("RESTOCKING_REFURBISHMENT_LOSS", "80.0")
    )

    OUTBOUND_FULFILMENT_FEE: float = float(os.getenv("OUTBOUND_FULFILMENT_FEE", "0"))
    INVENTORY_RECOVERY_RATE: float = float(os.getenv("INVENTORY_RECOVERY_RATE", "1"))

    FRONTEND_DIST: str = os.getenv("FRONTEND_DIST", "")
    AUTO_INIT_DATABASE: bool = os.getenv("AUTO_INIT_DATABASE", "0") == "1"
    ALLOWED_ORIGINS: tuple = tuple(os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:5180,http://localhost:5180,http://localhost:5173").split(","))

    COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "0") == "1"
    NEW_CUSTOMER_RETURN_PRIOR: float = 0.15

    # Keep projected intervention uplift disabled until project economics are validated.
    NUDGE_SUCCESS_RATE: float = float(os.getenv("NUDGE_SUCCESS_RATE", "0"))
    NUDGE_INCENTIVE: float = float(os.getenv("NUDGE_INCENTIVE", "0"))

    HIGH_RISK_THRESHOLD: float = float(
        os.getenv("HIGH_RISK_THRESHOLD", "0.65")
    )

    MEDIUM_RISK_THRESHOLD: float = float(
        os.getenv("MEDIUM_RISK_THRESHOLD", "0.35")
    )

    def __post_init__(self):
        if self.OUTBOUND_FULFILMENT_FEE < 0 or not 0 <= self.INVENTORY_RECOVERY_RATE <= 1:
            raise ValueError("Fulfilment cost must be nonnegative and recovery rate in [0, 1].")
        if not 0 <= self.NUDGE_SUCCESS_RATE <= 1 or self.NUDGE_INCENTIVE < 0:
            raise ValueError("Intervention effectiveness must be in [0, 1] and cost nonnegative.")


settings = Settings()
