const { expect } = require("chai");
const { ethers } = require("hardhat");
const { time } = require("@nomicfoundation/hardhat-network-helpers");

describe("TrustCloudRegistry", function () {
  let registry;
  let admin, oracle, owner, consumer, attacker, provider;

  const sampleFileId = ethers.keccak256(ethers.toUtf8Bytes("file-uuid-001"));
  const sampleSha256 = ethers.keccak256(ethers.toUtf8Bytes("encrypted-payload-sha256"));
  const sampleStorageRef = ethers.keccak256(ethers.toUtf8Bytes("s3://trustcloud/file-001.enc"));
  const sampleEvidenceHash = ethers.keccak256(ethers.toUtf8Bytes("[evt1,evt2,evt3]"));

  beforeEach(async function () {
    [admin, oracle, owner, consumer, attacker, provider] = await ethers.getSigners();
    const TrustCloudRegistry = await ethers.getContractFactory("TrustCloudRegistry");
    registry = await TrustCloudRegistry.deploy(admin.address, oracle.address);
    await registry.waitForDeployment();
  });

  describe("1. UserRegistry & Roles", function () {
    it("should initialize admin with ADMIN_ROLE and default trust score 50", async function () {
      const adminRole = await registry.ADMIN_ROLE();
      expect(await registry.hasRole(adminRole, admin.address)).to.equal(true);
      expect(await registry.getEffectiveTrustScore(admin.address)).to.equal(50);
    });

    it("should allow admin to register users and emit UserRegistered", async function () {
      await expect(registry.connect(admin).registerUser(owner.address, 1))
        .to.emit(registry, "UserRegistered");

      const userRec = await registry.getUser(owner.address);
      expect(userRec.exists).to.equal(true);
      expect(userRec.role).to.equal(1);
      expect(await registry.getEffectiveTrustScore(owner.address)).to.equal(50);
    });

    it("should reject user registration from non-admin or with invalid role", async function () {
      await expect(
        registry.connect(owner).registerUser(consumer.address, 2)
      ).to.be.reverted;

      await expect(
        registry.connect(admin).registerUser(consumer.address, 0)
      ).to.be.revertedWithCustomError(registry, "InvalidRole");

      await expect(
        registry.connect(admin).registerUser(ethers.ZeroAddress, 1)
      ).to.be.revertedWithCustomError(registry, "InvalidAddress");
    });
  });

  describe("2. FileRegistry", function () {
    it("should register a file on-chain and emit FileRegistered", async function () {
      await expect(
        registry.connect(owner).registerFile(sampleFileId, sampleSha256, sampleStorageRef)
      ).to.emit(registry, "FileRegistered");

      const file = await registry.getFile(sampleFileId);
      expect(file.owner).to.equal(owner.address);
      expect(file.sha256Hash).to.equal(sampleSha256);
      expect(file.storageRefHash).to.equal(sampleStorageRef);
      expect(file.exists).to.equal(true);
      expect(file.lastIntegrityPassed).to.equal(true);
    });

    it("should prevent duplicate fileId registration or empty hashes", async function () {
      await registry.connect(owner).registerFile(sampleFileId, sampleSha256, sampleStorageRef);

      await expect(
        registry.connect(owner).registerFile(sampleFileId, sampleSha256, sampleStorageRef)
      ).to.be.revertedWithCustomError(registry, "FileAlreadyRegistered");

      await expect(
        registry.connect(owner).registerFile(ethers.ZeroHash, sampleSha256, sampleStorageRef)
      ).to.be.revertedWithCustomError(registry, "EmptyHash");
    });

    it("should deny file registration if owner trust score is below threshold (<40)", async function () {
      await registry.connect(oracle).updateTrustScore(owner.address, 30, sampleEvidenceHash);

      await expect(
        registry.connect(owner).registerFile(sampleFileId, sampleSha256, sampleStorageRef)
      ).to.be.revertedWithCustomError(registry, "AccessDenied");
    });
  });

  describe("3. AccessControlManager (Grant, Revoke, Expiry, Low-Trust Denial)", function () {
    beforeEach(async function () {
      await registry.connect(owner).registerFile(sampleFileId, sampleSha256, sampleStorageRef);
    });

    it("should allow owner access by default and deny ungranted users", async function () {
      expect(await registry.canAccess(sampleFileId, owner.address)).to.equal(true);
      expect(await registry.canAccess(sampleFileId, consumer.address)).to.equal(false);
    });

    it("should grant access and immediately revoke access on the next request", async function () {
      // Grant access without expiry (expiry = 0)
      await expect(registry.connect(owner).grantAccess(sampleFileId, consumer.address, 0))
        .to.emit(registry, "AccessGranted")
        .withArgs(sampleFileId, owner.address, consumer.address, 0);

      expect(await registry.canAccess(sampleFileId, consumer.address)).to.equal(true);

      // Revoke access
      await expect(registry.connect(owner).revokeAccess(sampleFileId, consumer.address))
        .to.emit(registry, "AccessRevoked");

      // Immediately denied on the very next request (F4 acceptance criteria)
      expect(await registry.canAccess(sampleFileId, consumer.address)).to.equal(false);
    });

    it("should enforce grant expiration timestamps accurately", async function () {
      const now = await time.latest();
      const expiry = now + 3600; // 1 hour from now

      await registry.connect(owner).grantAccess(sampleFileId, consumer.address, expiry);
      expect(await registry.canAccess(sampleFileId, consumer.address)).to.equal(true);

      // Advance time past expiry
      await time.increaseTo(expiry + 1);
      expect(await registry.canAccess(sampleFileId, consumer.address)).to.equal(false);
    });

    it("should deny access when user trust score drops below threshold (<40)", async function () {
      await registry.connect(owner).grantAccess(sampleFileId, consumer.address, 0);
      expect(await registry.canAccess(sampleFileId, consumer.address)).to.equal(true);

      // Oracle lowers consumer trust score to 35 (Restricted)
      await registry.connect(oracle).updateTrustScore(consumer.address, 35, sampleEvidenceHash);
      expect(await registry.canAccess(sampleFileId, consumer.address)).to.equal(false);

      // Oracle restores consumer trust score to 65 (Neutral/Trusted)
      await registry.connect(oracle).updateTrustScore(consumer.address, 65, sampleEvidenceHash);
      expect(await registry.canAccess(sampleFileId, consumer.address)).to.equal(true);
    });

    it("should prevent non-owners from granting or revoking access", async function () {
      await expect(
        registry.connect(attacker).grantAccess(sampleFileId, consumer.address, 0)
      ).to.be.revertedWithCustomError(registry, "NotFileOwner");

      await expect(
        registry.connect(attacker).revokeAccess(sampleFileId, consumer.address)
      ).to.be.revertedWithCustomError(registry, "NotFileOwner");
    });

    it("should log access attempts on-chain via logAccess", async function () {
      await expect(registry.connect(consumer).logAccess(sampleFileId, consumer.address, 1))
        .to.emit(registry, "AccessLogged");
    });
  });

  describe("4. Integrity Verification & Trust Anchoring", function () {
    beforeEach(async function () {
      await registry.connect(owner).registerFile(sampleFileId, sampleSha256, sampleStorageRef);
    });

    it("should record passed and failed integrity checks and emit HashMismatch on failure", async function () {
      await expect(registry.connect(oracle).reportIntegrity(sampleFileId, true))
        .to.emit(registry, "IntegrityChecked");

      await expect(registry.connect(oracle).reportIntegrity(sampleFileId, false))
        .to.emit(registry, "IntegrityChecked")
        .and.to.emit(registry, "HashMismatch");

      const file = await registry.getFile(sampleFileId);
      expect(file.lastIntegrityPassed).to.equal(false);
    });

    it("should reject reportIntegrity and updateTrustScore from non-oracle accounts", async function () {
      await expect(
        registry.connect(attacker).reportIntegrity(sampleFileId, false)
      ).to.be.reverted;

      await expect(
        registry.connect(attacker).updateTrustScore(consumer.address, 90, sampleEvidenceHash)
      ).to.be.reverted;
    });

    it("should anchor trust scores with evidence hashes and validate score range (0..100)", async function () {
      await expect(
        registry.connect(oracle).updateTrustScore(provider.address, 88, sampleEvidenceHash)
      ).to.emit(registry, "TrustScoreUpdated");

      const rec = await registry.getTrustRecord(provider.address);
      expect(rec.score).to.equal(88);
      expect(rec.evidenceHash).to.equal(sampleEvidenceHash);
      expect(rec.initialized).to.equal(true);

      await expect(
        registry.connect(oracle).updateTrustScore(provider.address, 105, sampleEvidenceHash)
      ).to.be.revertedWithCustomError(registry, "ScoreOutOfRange");
    });

    it("should allow admin to update accessTrustThreshold", async function () {
      await expect(registry.connect(admin).setAccessTrustThreshold(55))
        .to.emit(registry, "AccessThresholdUpdated")
        .withArgs(40, 55);

      expect(await registry.accessTrustThreshold()).to.equal(55);
    });
  });
});
