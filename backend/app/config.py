import os
from pathlib import Path
from dotenv import load_dotenv

# Load root .env if present
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT_DIR / ".env")


class Settings:
    PROJECT_NAME: str = "TrustCloud: Blockchain Cloud Trust Management"
    VERSION: str = "1.0.0"

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://trustuser:trustpass123@localhost:5432/trustcloud",
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # S3 / MinIO Object Storage
    S3_ENDPOINT_URL: str = os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
    S3_ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY", "minioadmin")
    S3_SECRET_KEY: str = os.getenv("S3_SECRET_KEY", "minioadmin123")
    S3_BUCKET_NAME: str = os.getenv("S3_BUCKET_NAME", "trustcloud-encrypted-files")
    S3_REGION: str = os.getenv("S3_REGION", "us-east-1")
    LOCAL_S3_FALLBACK_DIR: Path = ROOT_DIR / "backend" / "s3_storage"

    # KMS Master Key (32 bytes = 64 hex chars) for Envelope Encryption
    KMS_MASTER_KEY_HEX: str = os.getenv(
        "KMS_MASTER_KEY_HEX",
        "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    )

    # JWT Auth
    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY", "super-secret-jwt-key-for-trust-cloud-blockchain-2026"
    )
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

    # Blockchain (Hardhat Local EVM Node)
    BLOCKCHAIN_RPC_URL: str = os.getenv("BLOCKCHAIN_RPC_URL", "http://127.0.0.1:8545")
    CHAIN_ID: int = int(os.getenv("CHAIN_ID", "31337"))
    ORACLE_PRIVATE_KEY: str = os.getenv(
        "ORACLE_PRIVATE_KEY",
        "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80",
    )
    PROVIDER_ENTITY_ADDRESS: str = os.getenv(
        "PROVIDER_ENTITY_ADDRESS", "0x9965507D1a55bcC2695C58ba16FB37d819B0A4dc"
    )
    DEPLOYMENT_JSON_PATH: Path = ROOT_DIR / "contracts" / "deployment.json"

    # Upload Limits
    MAX_FILE_SIZE_BYTES: int = 100 * 1024 * 1024  # 100 MB per PRD F2


settings = Settings()
