import json
import time
import hashlib
import logging
from typing import Dict, Any, Optional
from web3 import Web3
from eth_account import Account
from .config import settings

logger = logging.getLogger("trustcloud.chain")

# Deterministic Hardhat default accounts for seamless local demo signing
HARDHAT_ACCOUNTS = [
    ("0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266", "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"),
    ("0x70997970C51812dc3A010C7d01b50e0d17dc79C8", "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d"),
    ("0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC", "0x5de4111afa1a4b94908f83103eb1f1706367c2e68ca870fc3fb9a804cdab365a"),
    ("0x90F79bf6EB2c4f870365E785982E1f101E93b906", "0x7c852118294e51e653712a81e05800f419141751be58f605c371e15141b007a6"),
    ("0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65", "0x47e179ec197488593b187f80a00eb0da91f1b9d0b13f8733639f19c30a34926a"),
    ("0x9965507D1a55bcC2695C58ba16FB37d819B0A4dc", "0x8b3a350cf5c34c9194ca85829a2df0ec3153be0318b5e2d3348e872092edffba"),
]


class ChainService:
    """
    Web3.py bridge to the deployed TrustCloudRegistry smart contract on Hardhat/EVM.
    Automatically connects to the live Hardhat node when running and falls back to an
    in-memory EVM state simulator during unit tests if the RPC node is offline.
    """

    def __init__(self):
        self.rpc_url = settings.BLOCKCHAIN_RPC_URL
        self.w3 = (
            Web3(Web3.HTTPProvider(self.rpc_url, request_kwargs={"timeout": 5}))
            if self.rpc_url
            else None
        )
        self.contract = None
        self.contract_address = None
        self.chain_id = None
        self.abi = []
        self.simulated_block = 100
        self._sim_files = {}
        self._sim_grants = {}
        self._sim_scores = {}
        self._sim_threshold = 40
        self.reload_contract()

    def reload_contract(self) -> bool:
        # In production without an explicit RPC URL, stay cleanly in simulator mode
        # and never expose or attempt to connect to a local Hardhat contract address.
        if not self.rpc_url or self.w3 is None:
            self.contract = None
            self.contract_address = None
            self.chain_id = None
            return False

        try:
            abi = []
            deployed_address = settings.CONTRACT_ADDRESS
            if settings.DEPLOYMENT_JSON_PATH.exists():
                data = json.loads(settings.DEPLOYMENT_JSON_PATH.read_text(encoding="utf-8"))
                abi = data.get("abi", [])
                if not deployed_address and not settings.IS_PRODUCTION:
                    deployed_address = data.get("contractAddress", "")

            if not deployed_address or not abi:
                self.contract = None
                self.contract_address = None
                self.chain_id = None
                return False

            self.contract_address = Web3.to_checksum_address(deployed_address)
            self.abi = abi
            if self.w3.is_connected():
                code = self.w3.eth.get_code(self.contract_address)
                if code and len(code) > 2:
                    self.contract = self.w3.eth.contract(
                        address=self.contract_address, abi=self.abi
                    )
                    self.chain_id = int(self.w3.eth.chain_id)
                    return True
        except Exception as exc:
            logger.debug("Contract reload notice: %s", exc)
        self.contract = None
        self.chain_id = None
        return False

    def is_live_chain(self) -> bool:
        if not self.rpc_url or self.w3 is None:
            return False
        if self.contract is not None:
            try:
                self.w3.eth.block_number
                return True
            except Exception:
                self.contract = None
                self.chain_id = None
        return self.reload_contract()

    @staticmethod
    def to_bytes32(hex_str: str) -> bytes:
        clean = hex_str[2:] if hex_str.startswith("0x") else hex_str
        clean = clean.zfill(64)[:64]
        return bytes.fromhex(clean)

    @staticmethod
    def generate_file_id_bytes32(seed_text: str) -> str:
        return "0x" + hashlib.sha256(seed_text.encode("utf-8")).hexdigest()

    def _send_tx(self, fn_call, private_key: str = None) -> Dict[str, Any]:
        """Signs and broadcasts a transaction to the EVM node and waits for receipt."""
        pk = private_key or settings.ORACLE_PRIVATE_KEY
        acct = Account.from_key(pk)
        nonce = self.w3.eth.get_transaction_count(acct.address)
        tx = fn_call.build_transaction(
            {
                "from": acct.address,
                "nonce": nonce,
                "gas": 500000,
                "gasPrice": self.w3.eth.gas_price,
                "chainId": self.w3.eth.chain_id,
            }
        )
        signed = self.w3.eth.account.sign_transaction(tx, private_key=pk)
        tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=15)
        return {
            "tx_hash": "0x" + receipt.transactionHash.hex().lstrip("0x"),
            "block_number": receipt.blockNumber,
            "gas_used": receipt.gasUsed,
            "status": receipt.status,
            "mode": "on-chain",
        }

    def _sim_tx(self, label: str) -> Dict[str, Any]:
        self.simulated_block += 1
        digest = hashlib.sha256(f"{label}:{time.time_ns()}:{self.simulated_block}".encode()).hexdigest()
        return {
            "tx_hash": "0x" + digest,
            "block_number": self.simulated_block,
            "gas_used": 64210,
            "status": 1,
            "mode": "simulated-evm",
        }

    def register_user_onchain(self, wallet_address: str, role_code: int = 1) -> Dict[str, Any]:
        if self.is_live_chain():
            try:
                checksum = Web3.to_checksum_address(wallet_address)
                fn = self.contract.functions.registerUser(checksum, role_code)
                return self._send_tx(fn, settings.ORACLE_PRIVATE_KEY)
            except Exception as exc:
                logger.warning("On-chain registerUser fallback: %s", exc)
        return self._sim_tx(f"registerUser:{wallet_address}:{role_code}")

    def register_file_onchain(
        self,
        file_id_hex: str,
        sha256_hex: str,
        storage_ref_hex: str,
        owner_private_key: str = None,
        owner_wallet: str = None,
    ) -> Dict[str, Any]:
        if self.is_live_chain():
            try:
                pk = owner_private_key or settings.ORACLE_PRIVATE_KEY
                fn = self.contract.functions.registerFile(
                    self.to_bytes32(file_id_hex),
                    self.to_bytes32(sha256_hex),
                    self.to_bytes32(storage_ref_hex),
                )
                return self._send_tx(fn, pk)
            except Exception as exc:
                logger.warning("On-chain registerFile fallback: %s", exc)

        self._sim_files[file_id_hex.lower()] = {
            "owner": (owner_wallet or "").lower(),
            "sha256": sha256_hex.lower(),
            "storage_ref": storage_ref_hex.lower(),
            "integrity": True,
        }
        return self._sim_tx(f"registerFile:{file_id_hex}:{sha256_hex}")

    def grant_access_onchain(
        self,
        file_id_hex: str,
        grantee_wallet: str,
        expiry_ts: int,
        owner_private_key: str = None,
    ) -> Dict[str, Any]:
        if self.is_live_chain():
            try:
                pk = owner_private_key or settings.ORACLE_PRIVATE_KEY
                checksum_grantee = Web3.to_checksum_address(grantee_wallet)
                fn = self.contract.functions.grantAccess(
                    self.to_bytes32(file_id_hex),
                    checksum_grantee,
                    int(expiry_ts),
                )
                return self._send_tx(fn, pk)
            except Exception as exc:
                logger.warning("On-chain grantAccess fallback: %s", exc)

        self._sim_grants[(file_id_hex.lower(), grantee_wallet.lower())] = {
            "granted": True,
            "expiry": int(expiry_ts),
        }
        return self._sim_tx(f"grantAccess:{file_id_hex}:{grantee_wallet}:{expiry_ts}")

    def revoke_access_onchain(
        self,
        file_id_hex: str,
        grantee_wallet: str,
        owner_private_key: str = None,
    ) -> Dict[str, Any]:
        if self.is_live_chain():
            try:
                pk = owner_private_key or settings.ORACLE_PRIVATE_KEY
                checksum_grantee = Web3.to_checksum_address(grantee_wallet)
                fn = self.contract.functions.revokeAccess(
                    self.to_bytes32(file_id_hex),
                    checksum_grantee,
                )
                return self._send_tx(fn, pk)
            except Exception as exc:
                logger.warning("On-chain revokeAccess fallback: %s", exc)

        self._sim_grants[(file_id_hex.lower(), grantee_wallet.lower())] = {
            "granted": False,
            "expiry": 0,
        }
        return self._sim_tx(f"revokeAccess:{file_id_hex}:{grantee_wallet}")

    def check_can_access_onchain(self, file_id_hex: str, user_wallet: str) -> Optional[bool]:
        """Calls smart contract view function canAccess(fileId, user)."""
        if not user_wallet:
            return None
        if self.is_live_chain():
            try:
                checksum_user = Web3.to_checksum_address(user_wallet)
                return bool(
                    self.contract.functions.canAccess(
                        self.to_bytes32(file_id_hex), checksum_user
                    ).call()
                )
            except Exception as exc:
                logger.warning("On-chain canAccess fallback: %s", exc)

        f = self._sim_files.get(file_id_hex.lower())
        if not f:
            return None
        score = self._sim_scores.get(user_wallet.lower(), 50)
        if score < self._sim_threshold:
            return False
        if f["owner"] == user_wallet.lower():
            return True
        g = self._sim_grants.get((file_id_hex.lower(), user_wallet.lower()))
        if not g or not g["granted"]:
            return False
        if g["expiry"] != 0 and time.time() >= g["expiry"]:
            return False
        return True

    def log_access_onchain(
        self, file_id_hex: str, user_wallet: str, action_code: int = 1
    ) -> Dict[str, Any]:
        if self.is_live_chain() and user_wallet:
            try:
                checksum_user = Web3.to_checksum_address(user_wallet)
                fn = self.contract.functions.logAccess(
                    self.to_bytes32(file_id_hex), checksum_user, int(action_code)
                )
                return self._send_tx(fn, settings.ORACLE_PRIVATE_KEY)
            except Exception as exc:
                logger.warning("On-chain logAccess fallback: %s", exc)
        return self._sim_tx(f"logAccess:{file_id_hex}:{user_wallet}:{action_code}")

    def report_integrity_onchain(self, file_id_hex: str, passed: bool) -> Dict[str, Any]:
        if self.is_live_chain():
            try:
                fn = self.contract.functions.reportIntegrity(
                    self.to_bytes32(file_id_hex), bool(passed)
                )
                return self._send_tx(fn, settings.ORACLE_PRIVATE_KEY)
            except Exception as exc:
                logger.warning("On-chain reportIntegrity fallback: %s", exc)
        return self._sim_tx(f"reportIntegrity:{file_id_hex}:{passed}")

    def anchor_trust_score_onchain(
        self, entity_wallet: str, score_uint8: int, evidence_hash_hex: str
    ) -> Dict[str, Any]:
        clamped = max(0, min(100, int(round(score_uint8))))
        if entity_wallet:
            self._sim_scores[entity_wallet.lower()] = clamped
        if self.is_live_chain() and entity_wallet:
            try:
                checksum = Web3.to_checksum_address(entity_wallet)
                fn = self.contract.functions.updateTrustScore(
                    checksum, clamped, self.to_bytes32(evidence_hash_hex)
                )
                return self._send_tx(fn, settings.ORACLE_PRIVATE_KEY)
            except Exception as exc:
                logger.warning("On-chain updateTrustScore fallback: %s", exc)
        return self._sim_tx(f"updateTrustScore:{entity_wallet}:{clamped}:{evidence_hash_hex}")

    def set_threshold_onchain(self, threshold: int) -> Dict[str, Any]:
        self._sim_threshold = int(threshold)
        if self.is_live_chain():
            try:
                fn = self.contract.functions.setAccessTrustThreshold(int(threshold))
                return self._send_tx(fn, settings.ORACLE_PRIVATE_KEY)
            except Exception as exc:
                logger.warning("On-chain setAccessTrustThreshold fallback: %s", exc)
        return self._sim_tx(f"setAccessTrustThreshold:{threshold}")


chain_service = ChainService()
