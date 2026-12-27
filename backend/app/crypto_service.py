import os
import json
import hashlib
from typing import Tuple, Dict
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .config import settings


class CryptoService:
    """
    Implements PRD F2:
    - Random 256-bit Data Encryption Key (DEK) per file
    - File encrypted with AES-256-GCM
    - Envelope encryption: DEK wrapped with KMS Master Key (AES-256-GCM)
    - SHA-256 computed on both plaintext and encrypted payload
    """

    def __init__(self, master_key_hex: str = None):
        hex_key = master_key_hex or settings.KMS_MASTER_KEY_HEX
        self.master_key = bytes.fromhex(hex_key)
        if len(self.master_key) != 32:
            raise ValueError("KMS Master Key must be exactly 32 bytes (256 bits).")

    @staticmethod
    def sha256_bytes32_hex(data: bytes) -> str:
        """Returns 0x-prefixed 32-byte SHA-256 hex digest."""
        return "0x" + hashlib.sha256(data).hexdigest()

    def wrap_data_key(self, dek: bytes) -> str:
        """Wraps a 256-bit DEK using the KMS Master Key (AES-256-GCM envelope encryption)."""
        kms_aes = AESGCM(self.master_key)
        wrap_iv = os.urandom(12)
        wrapped_ct_with_tag = kms_aes.encrypt(wrap_iv, dek, b"trustcloud-envelope-v1")
        return json.dumps(
            {
                "alg": "AES-256-GCM-ENVELOPE",
                "iv": wrap_iv.hex(),
                "ciphertext": wrapped_ct_with_tag.hex(),
            }
        )

    def unwrap_data_key(self, wrapped_json: str) -> bytes:
        """Unwraps the envelope-encrypted 256-bit DEK using the KMS Master Key."""
        payload = json.loads(wrapped_json)
        kms_aes = AESGCM(self.master_key)
        wrap_iv = bytes.fromhex(payload["iv"])
        wrapped_ct = bytes.fromhex(payload["ciphertext"])
        return kms_aes.decrypt(wrap_iv, wrapped_ct, b"trustcloud-envelope-v1")

    def encrypt_file(self, plaintext: bytes) -> Dict[str, any]:
        """
        Generates a fresh 256-bit DEK, encrypts the file with AES-256-GCM,
        wraps the DEK with the master key, and computes SHA-256 digests.
        """
        dek = AESGCM.generate_key(bit_length=256)
        file_iv = os.urandom(12)
        aesgcm = AESGCM(dek)

        # cryptography's AESGCM.encrypt returns ciphertext || 16-byte auth tag
        ct_with_tag = aesgcm.encrypt(file_iv, plaintext, None)
        ciphertext = ct_with_tag[:-16]
        tag = ct_with_tag[-16:]

        # Full stored blob is iv (12B) + ciphertext + tag (16B)
        encrypted_blob = file_iv + ct_with_tag

        plaintext_sha256 = self.sha256_bytes32_hex(plaintext)
        encrypted_sha256 = self.sha256_bytes32_hex(encrypted_blob)
        wrapped_dek = self.wrap_data_key(dek)

        return {
            "encrypted_blob": encrypted_blob,
            "wrapped_data_key": wrapped_dek,
            "file_iv_hex": file_iv.hex(),
            "file_tag_hex": tag.hex(),
            "plaintext_sha256": plaintext_sha256,
            "sha256_hash": encrypted_sha256,
        }

    def decrypt_file(self, encrypted_blob: bytes, wrapped_data_key: str) -> bytes:
        """
        Unwraps the DEK and decrypts the AES-256-GCM encrypted blob.
        Raises InvalidTag if any byte of the ciphertext, IV, or tag was tampered with.
        """
        dek = self.unwrap_data_key(wrapped_data_key)
        file_iv = encrypted_blob[:12]
        ct_with_tag = encrypted_blob[12:]
        aesgcm = AESGCM(dek)
        return aesgcm.decrypt(file_iv, ct_with_tag, None)


crypto_service = CryptoService()
