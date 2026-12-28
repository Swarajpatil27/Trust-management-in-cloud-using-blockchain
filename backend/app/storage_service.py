import logging
from pathlib import Path
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from .config import settings

logger = logging.getLogger("trustcloud.storage")


class StorageService:
    """
    S3-compatible object storage layer (MinIO / AWS S3) with automatic local S3 bucket
    persistence so objects are always verifiable and accessible in development and tests.
    Never stores plaintext—only AES-256-GCM encrypted blobs.
    """

    def __init__(self):
        self.bucket_name = settings.S3_BUCKET_NAME
        self.local_bucket_dir: Path = settings.LOCAL_S3_FALLBACK_DIR / self.bucket_name
        self.local_bucket_dir.mkdir(parents=True, exist_ok=True)
        self.s3_client = None
        self.s3_online = False
        self._init_s3()

    def _init_s3(self):
        if not settings.S3_ENDPOINT_URL:
            self.s3_online = False
            logger.info("S3_ENDPOINT_URL not configured; using local encrypted bucket store.")
            return
        try:
            fast_cfg = Config(
                connect_timeout=1,
                read_timeout=2,
                retries={"max_attempts": 0},
            )
            self.s3_client = boto3.client(
                "s3",
                endpoint_url=settings.S3_ENDPOINT_URL,
                aws_access_key_id=settings.S3_ACCESS_KEY,
                aws_secret_access_key=settings.S3_SECRET_KEY,
                region_name=settings.S3_REGION,
                config=fast_cfg,
            )
            try:
                self.s3_client.head_bucket(Bucket=self.bucket_name)
                self.s3_online = True
            except ClientError:
                self.s3_client.create_bucket(Bucket=self.bucket_name)
                self.s3_online = True
            except Exception:
                self.s3_online = False
        except Exception as exc:
            logger.info("Using local S3 object store bucket (%s)", exc)
            self.s3_online = False

    def _local_object_path(self, storage_key: str) -> Path:
        safe_name = storage_key.replace("/", "__").replace("\\", "__")
        return self.local_bucket_dir / safe_name

    def put_encrypted_object(self, storage_key: str, encrypted_blob: bytes) -> str:
        """Uploads encrypted bytes to S3/MinIO and persists in the local S3 mirror."""
        local_path = self._local_object_path(storage_key)
        local_path.write_bytes(encrypted_blob)

        if self.s3_client and self.s3_online:
            try:
                self.s3_client.put_object(
                    Bucket=self.bucket_name,
                    Key=storage_key,
                    Body=encrypted_blob,
                    ContentType="application/octet-stream",
                )
            except Exception:
                self.s3_online = False

        return f"s3://{self.bucket_name}/{storage_key}"

    def get_encrypted_object(self, storage_key: str) -> bytes:
        """Reads encrypted bytes from S3/MinIO or local S3 bucket store."""
        local_path = self._local_object_path(storage_key)
        if local_path.exists():
            return local_path.read_bytes()

        if self.s3_client and self.s3_online:
            resp = self.s3_client.get_object(Bucket=self.bucket_name, Key=storage_key)
            data = resp["Body"].read()
            local_path.write_bytes(data)
            return data

        raise FileNotFoundError(f"Encrypted object {storage_key} not found in bucket {self.bucket_name}")

    def simulate_tamper_object(self, storage_key: str) -> bytes:
        """
        Demo helper (PRD F5 / Section 16): Simulates bit-rot or malicious cloud provider tampering
        by flipping bytes in the stored ciphertext in object storage while saving a backup for restoration.
        """
        current_bytes = self.get_encrypted_object(storage_key)
        backup_path = self._local_object_path(storage_key + ".orig")
        if not backup_path.exists():
            backup_path.write_bytes(current_bytes)

        mutable = bytearray(current_bytes)
        mid = len(mutable) // 2
        mutable[mid] ^= 0xFF
        if len(mutable) > mid + 1:
            mutable[mid + 1] ^= 0xAA

        tampered_bytes = bytes(mutable)
        self.put_encrypted_object(storage_key, tampered_bytes)
        return tampered_bytes

    def restore_tampered_object(self, storage_key: str) -> bool:
        """Restores original uncorrupted ciphertext from backup if it was tampered during a demo."""
        backup_path = self._local_object_path(storage_key + ".orig")
        if backup_path.exists():
            orig = backup_path.read_bytes()
            self.put_encrypted_object(storage_key, orig)
            backup_path.unlink()
            return True
        return False


storage_service = StorageService()
