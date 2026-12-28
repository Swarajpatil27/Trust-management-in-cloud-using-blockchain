import os
from pathlib import Path
from dotenv import load_dotenv

# Load root .env if present
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT_DIR / ".env")


class Settings:
    PROJECT_NAME: str = "TrustCloud: Blockchain Cloud Trust Management"
    VERSION: str = "1.0.0"

    # Detects Render or explicit ENVIRONMENT=production
    ENVIRONMENT: str = os.getenv(
        "ENVIRONMENT", "production" if os.getenv("RENDER") else "development"
    ).lower()
    IS_PRODUCTION: bool = ENVIRONMENT == "production"

    # CORS (comma-separated allowed origins, e.g. https://your-app.vercel.app)
    CORS_ORIGINS: str = os.getenv("CORS_ORIGINS", "").strip()

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "" if IS_PRODUCTION else "postgresql+psycopg://trustuser:trustpass123@localhost:5432/trustcloud",
    ).strip()
    REDIS_URL: str = os.getenv(
        "REDIS_URL",
        "" if IS_PRODUCTION else "redis://localhost:6379/0",
    ).strip()

    # S3 / MinIO Object Storage (optional; falls back to local disk when unconfigured)
    S3_ENDPOINT_URL: str = os.getenv(
        "S3_ENDPOINT_URL",
        "" if IS_PRODUCTION else "http://localhost:9000",
    ).strip()
    S3_ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY", "" if IS_PRODUCTION else "minioadmin").strip()
    S3_SECRET_KEY: str = os.getenv("S3_SECRET_KEY", "" if IS_PRODUCTION else "minioadmin123").strip()
    S3_BUCKET_NAME: str = os.getenv("S3_BUCKET_NAME", "trustcloud-encrypted-files").strip()
    S3_REGION: str = os.getenv("S3_REGION", "us-east-1").strip()
    LOCAL_S3_FALLBACK_DIR: Path = ROOT_DIR / "backend" / "s3_storage"

    # Demo account seeding (DISABLED in production so default passwords never exist)
    SEED_DEMO_USERS: bool = os.getenv(
        "SEED_DEMO_USERS", "false" if IS_PRODUCTION else "true"
    ).strip().lower() in ("1", "true", "yes")

    # KMS Master Key (32 bytes = 64 hex chars) for Envelope Encryption
    KMS_MASTER_KEY_HEX: str = os.getenv(
        "KMS_MASTER_KEY_HEX",
        "" if IS_PRODUCTION else "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    ).strip()

    # JWT Auth
    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY",
        "" if IS_PRODUCTION else "super-secret-jwt-key-for-trust-cloud-blockchain-2026",
    ).strip()
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256").strip()
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES") or "15")
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS") or "7")

    # Blockchain (no local RPC/address defaults in production)
    BLOCKCHAIN_RPC_URL: str = os.getenv(
        "BLOCKCHAIN_RPC_URL",
        "" if IS_PRODUCTION else "http://127.0.0.1:8545",
    ).strip()
    CHAIN_ID: int = int(os.getenv("CHAIN_ID") or ("0" if IS_PRODUCTION else "31337"))
    CONTRACT_ADDRESS: str = os.getenv("CONTRACT_ADDRESS", "").strip()
    ORACLE_PRIVATE_KEY: str = os.getenv(
        "ORACLE_PRIVATE_KEY",
        ""
        if IS_PRODUCTION
        else "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80",
    ).strip()
    PROVIDER_ENTITY_ADDRESS: str = os.getenv(
        "PROVIDER_ENTITY_ADDRESS", "0x9965507D1a55bcC2695C58ba16FB37d819B0A4dc"
    ).strip()
    DEPLOYMENT_JSON_PATH: Path = ROOT_DIR / "contracts" / "deployment.json"

    # Upload Limits
    MAX_FILE_SIZE_BYTES: int = 100 * 1024 * 1024  # 100 MB per PRD F2


settings = Settings()

if settings.IS_PRODUCTION:
    if not settings.JWT_SECRET_KEY:
        raise RuntimeError("JWT_SECRET_KEY environment variable is required in production.")
    if not settings.KMS_MASTER_KEY_HEX:
        raise RuntimeError(
            "KMS_MASTER_KEY_HEX environment variable (64 hex chars) is required in production."
        )
