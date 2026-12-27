// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

/**
 * @title TrustCloudRegistry
 * @notice Unified smart contract implementing UserRegistry, FileRegistry,
 *         AccessControlManager, and TrustRegistry for Trust Management in Cloud Using Blockchain.
 * @dev Enforces role-based access via OpenZeppelin AccessControl, stores SHA-256 file hashes,
 *      evaluates dynamic trust thresholds on access checks, and anchors Beta reputation scores.
 */
contract TrustCloudRegistry is AccessControl, ReentrancyGuard {
    bytes32 public constant ADMIN_ROLE = keccak256("ADMIN_ROLE");
    bytes32 public constant ORACLE_ROLE = keccak256("ORACLE_ROLE");

    uint8 public constant DEFAULT_INITIAL_TRUST_SCORE = 50;
    uint8 public accessTrustThreshold = 40;

    // Custom errors (gas-efficient & descriptive)
    error InvalidAddress();
    error InvalidRole(uint8 role);
    error UserAlreadyRegistered(address user);
    error UserNotRegistered(address user);
    error FileAlreadyRegistered(bytes32 fileId);
    error FileNotFound(bytes32 fileId);
    error NotFileOwner(bytes32 fileId, address caller);
    error InvalidGrantee(address grantee);
    error EmptyHash();
    error ScoreOutOfRange(uint8 score);
    error ThresholdOutOfRange(uint8 threshold);
    error AccessDenied(bytes32 fileId, address user);

    // Role enum: 1 = DataOwner, 2 = DataConsumer, 3 = Admin, 4 = SystemOracle
    struct UserRecord {
        uint8 role;
        uint64 registeredAt;
        bool exists;
    }

    struct FileRecord {
        bytes32 fileId;
        bytes32 sha256Hash;
        bytes32 storageRefHash;
        address owner;
        uint64 timestamp;
        bool exists;
        bool lastIntegrityPassed;
    }

    struct AccessGrant {
        bool granted;
        uint64 expiry; // 0 means no expiration
        uint64 updatedAt;
    }

    struct TrustRecord {
        uint8 score;
        bytes32 evidenceHash;
        uint64 updatedAt;
        bool initialized;
    }

    mapping(address => UserRecord) private _users;
    mapping(bytes32 => FileRecord) private _files;
    mapping(bytes32 => mapping(address => AccessGrant)) private _accessGrants;
    mapping(address => TrustRecord) private _trustScores;

    // Events required by PRD Section 9
    event UserRegistered(address indexed user, uint8 role, uint64 timestamp);
    event FileRegistered(
        bytes32 indexed fileId,
        address indexed owner,
        bytes32 sha256Hash,
        bytes32 storageRefHash,
        uint64 timestamp
    );
    event AccessGranted(
        bytes32 indexed fileId,
        address indexed owner,
        address indexed grantee,
        uint64 expiry
    );
    event AccessRevoked(
        bytes32 indexed fileId,
        address indexed owner,
        address indexed grantee,
        uint64 timestamp
    );
    event AccessLogged(
        bytes32 indexed fileId,
        address indexed user,
        uint8 action,
        bool allowed,
        uint64 timestamp
    );
    event IntegrityChecked(
        bytes32 indexed fileId,
        bool passed,
        uint64 timestamp
    );
    event HashMismatch(
        bytes32 indexed fileId,
        bytes32 expectedHash,
        uint64 timestamp
    );
    event TrustScoreUpdated(
        address indexed entity,
        uint8 score,
        bytes32 evidenceHash,
        uint64 timestamp
    );
    event AccessThresholdUpdated(uint8 oldThreshold, uint8 newThreshold);

    constructor(address initialAdmin, address initialOracle) {
        if (initialAdmin == address(0) || initialOracle == address(0)) {
            revert InvalidAddress();
        }
        _grantRole(DEFAULT_ADMIN_ROLE, initialAdmin);
        _grantRole(ADMIN_ROLE, initialAdmin);
        _grantRole(ORACLE_ROLE, initialOracle);

        // Register initial admin on-chain
        _users[initialAdmin] = UserRecord({
            role: 3,
            registeredAt: uint64(block.timestamp),
            exists: true
        });
        _trustScores[initialAdmin] = TrustRecord({
            score: DEFAULT_INITIAL_TRUST_SCORE,
            evidenceHash: bytes32(0),
            updatedAt: uint64(block.timestamp),
            initialized: true
        });
    }

    // =========================================================================
    // 1. UserRegistry Functions
    // =========================================================================

    /**
     * @notice Registers a user address with a specified role (Admin only).
     * @param user Wallet address of the user
     * @param role Numeric role (1=DataOwner, 2=DataConsumer, 3=Admin, 4=Oracle)
     */
    function registerUser(address user, uint8 role) external onlyRole(ADMIN_ROLE) {
        if (user == address(0)) revert InvalidAddress();
        if (role == 0 || role > 4) revert InvalidRole(role);

        uint64 nowTs = uint64(block.timestamp);
        _users[user] = UserRecord({
            role: role,
            registeredAt: nowTs,
            exists: true
        });

        if (!_trustScores[user].initialized) {
            _trustScores[user] = TrustRecord({
                score: DEFAULT_INITIAL_TRUST_SCORE,
                evidenceHash: bytes32(0),
                updatedAt: nowTs,
                initialized: true
            });
        }

        emit UserRegistered(user, role, nowTs);
    }

    function getUser(address user) external view returns (UserRecord memory) {
        return _users[user];
    }

    // =========================================================================
    // 2. FileRegistry Functions
    // =========================================================================

    /**
     * @notice Registers an encrypted file and its SHA-256 hash on-chain.
     * @param fileId Unique 32-byte identifier for the file
     * @param sha256Hash SHA-256 digest of the encrypted file
     * @param storageRefHash Hash of the storage bucket/object key reference
     */
    function registerFile(
        bytes32 fileId,
        bytes32 sha256Hash,
        bytes32 storageRefHash
    ) external nonReentrant {
        if (fileId == bytes32(0) || sha256Hash == bytes32(0) || storageRefHash == bytes32(0)) {
            revert EmptyHash();
        }
        if (_files[fileId].exists) {
            revert FileAlreadyRegistered(fileId);
        }

        uint8 callerScore = getEffectiveTrustScore(msg.sender);
        if (callerScore < accessTrustThreshold) {
            revert AccessDenied(fileId, msg.sender);
        }

        uint64 nowTs = uint64(block.timestamp);
        _files[fileId] = FileRecord({
            fileId: fileId,
            sha256Hash: sha256Hash,
            storageRefHash: storageRefHash,
            owner: msg.sender,
            timestamp: nowTs,
            exists: true,
            lastIntegrityPassed: true
        });

        emit FileRegistered(fileId, msg.sender, sha256Hash, storageRefHash, nowTs);
    }

    function getFile(bytes32 fileId) external view returns (FileRecord memory) {
        if (!_files[fileId].exists) revert FileNotFound(fileId);
        return _files[fileId];
    }

    // =========================================================================
    // 3. AccessControlManager Functions
    // =========================================================================

    /**
     * @notice Grants access to a file for a grantee address with an optional expiry.
     * @param fileId File identifier
     * @param grantee Address receiving read/download permission
     * @param expiry Unix timestamp when access expires (0 = no expiration)
     */
    function grantAccess(
        bytes32 fileId,
        address grantee,
        uint64 expiry
    ) external nonReentrant {
        FileRecord storage file = _files[fileId];
        if (!file.exists) revert FileNotFound(fileId);
        if (file.owner != msg.sender) revert NotFileOwner(fileId, msg.sender);
        if (grantee == address(0) || grantee == msg.sender) revert InvalidGrantee(grantee);

        uint8 ownerScore = getEffectiveTrustScore(msg.sender);
        if (ownerScore < accessTrustThreshold) {
            revert AccessDenied(fileId, msg.sender);
        }

        _accessGrants[fileId][grantee] = AccessGrant({
            granted: true,
            expiry: expiry,
            updatedAt: uint64(block.timestamp)
        });

        emit AccessGranted(fileId, msg.sender, grantee, expiry);
    }

    /**
     * @notice Revokes previously granted access to a file.
     * @param fileId File identifier
     * @param grantee Address whose access is revoked
     */
    function revokeAccess(bytes32 fileId, address grantee) external nonReentrant {
        FileRecord storage file = _files[fileId];
        if (!file.exists) revert FileNotFound(fileId);
        if (file.owner != msg.sender) revert NotFileOwner(fileId, msg.sender);
        if (grantee == address(0)) revert InvalidGrantee(grantee);

        uint64 nowTs = uint64(block.timestamp);
        _accessGrants[fileId][grantee] = AccessGrant({
            granted: false,
            expiry: 0,
            updatedAt: nowTs
        });

        emit AccessRevoked(fileId, msg.sender, grantee, nowTs);
    }

    /**
     * @notice Evaluates if a user is currently permitted to access a file.
     *         Returns false if the file doesn't exist, access is not granted/revoked,
     *         the grant has expired, or the user's trust score is below accessTrustThreshold.
     */
    function canAccess(bytes32 fileId, address user) public view returns (bool) {
        FileRecord storage file = _files[fileId];
        if (!file.exists || user == address(0)) {
            return false;
        }

        uint8 userScore = getEffectiveTrustScore(user);
        if (userScore < accessTrustThreshold) {
            return false;
        }

        if (file.owner == user) {
            return true;
        }

        AccessGrant storage grant = _accessGrants[fileId][user];
        if (!grant.granted) {
            return false;
        }

        if (grant.expiry != 0 && block.timestamp >= grant.expiry) {
            return false;
        }

        return true;
    }

    function getAccessGrant(
        bytes32 fileId,
        address grantee
    ) external view returns (AccessGrant memory) {
        return _accessGrants[fileId][grantee];
    }

    /**
     * @notice Records an access attempt on-chain and emits AccessLogged.
     * @param fileId File identifier
     * @param user User attempting the action
     * @param action Action code (1=Download, 2=ViewMetadata, 3=UnauthorizedAttempt)
     */
    function logAccess(
        bytes32 fileId,
        address user,
        uint8 action
    ) external nonReentrant returns (bool allowed) {
        if (!_files[fileId].exists) revert FileNotFound(fileId);
        if (user == address(0)) revert InvalidAddress();

        allowed = canAccess(fileId, user);
        emit AccessLogged(fileId, user, action, allowed, uint64(block.timestamp));
        return allowed;
    }

    // =========================================================================
    // 4. Integrity & TrustRegistry Functions (Oracle / Admin)
    // =========================================================================

    /**
     * @notice Oracle reports the result of a SHA-256 file integrity verification.
     * @param fileId File identifier
     * @param passed True if stored ciphertext hash matches on-chain sha256Hash
     */
    function reportIntegrity(
        bytes32 fileId,
        bool passed
    ) external onlyRole(ORACLE_ROLE) nonReentrant {
        FileRecord storage file = _files[fileId];
        if (!file.exists) revert FileNotFound(fileId);

        file.lastIntegrityPassed = passed;
        uint64 nowTs = uint64(block.timestamp);

        emit IntegrityChecked(fileId, passed, nowTs);
        if (!passed) {
            emit HashMismatch(fileId, file.sha256Hash, nowTs);
        }
    }

    /**
     * @notice Anchors an entity's computed Beta reputation trust score on-chain.
     * @param entity Wallet address of the user or storage provider
     * @param score Trust score between 0 and 100
     * @param evidenceHash SHA-256 hash of the canonical list of evidence event IDs
     */
    function updateTrustScore(
        address entity,
        uint8 score,
        bytes32 evidenceHash
    ) external onlyRole(ORACLE_ROLE) nonReentrant {
        if (entity == address(0)) revert InvalidAddress();
        if (score > 100) revert ScoreOutOfRange(score);

        uint64 nowTs = uint64(block.timestamp);
        _trustScores[entity] = TrustRecord({
            score: score,
            evidenceHash: evidenceHash,
            updatedAt: nowTs,
            initialized: true
        });

        emit TrustScoreUpdated(entity, score, evidenceHash, nowTs);
    }

    /**
     * @notice Returns the effective trust score of an entity (defaults to 50 if uninitialized).
     */
    function getEffectiveTrustScore(address entity) public view returns (uint8) {
        TrustRecord storage record = _trustScores[entity];
        if (!record.initialized) {
            return DEFAULT_INITIAL_TRUST_SCORE;
        }
        return record.score;
    }

    function getTrustRecord(address entity) external view returns (TrustRecord memory) {
        TrustRecord memory record = _trustScores[entity];
        if (!record.initialized) {
            record.score = DEFAULT_INITIAL_TRUST_SCORE;
        }
        return record;
    }

    /**
     * @notice Updates the minimum trust score required to access/share files (Admin only).
     */
    function setAccessTrustThreshold(uint8 newThreshold) external onlyRole(ADMIN_ROLE) {
        if (newThreshold > 100) revert ThresholdOutOfRange(newThreshold);
        uint8 old = accessTrustThreshold;
        accessTrustThreshold = newThreshold;
        emit AccessThresholdUpdated(old, newThreshold);
    }
}
