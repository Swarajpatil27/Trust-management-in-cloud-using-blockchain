const hre = require("hardhat");
const fs = require("fs");
const path = require("path");

async function main() {
  const [deployer, ownerUser, consumerUser, providerEntity] = await hre.ethers.getSigners();

  console.log("Deploying TrustCloudRegistry with account:", deployer.address);

  const TrustCloudRegistry = await hre.ethers.getContractFactory("TrustCloudRegistry");
  const registry = await TrustCloudRegistry.deploy(deployer.address, deployer.address);
  await registry.waitForDeployment();

  const contractAddress = await registry.getAddress();
  console.log("TrustCloudRegistry deployed to:", contractAddress);

  // Register default demo accounts on-chain
  // Role 1 = DataOwner, Role 2 = DataConsumer, Role 3 = Admin
  const tx1 = await registry.registerUser(ownerUser.address, 1);
  await tx1.wait();
  const tx2 = await registry.registerUser(consumerUser.address, 2);
  await tx2.wait();

  // Anchor initial provider trust score (85 = Trusted)
  const initialEvidence = hre.ethers.keccak256(hre.ethers.toUtf8Bytes("GENESIS_PROVIDER_AUDIT"));
  const tx3 = await registry.updateTrustScore(providerEntity.address, 85, initialEvidence);
  await tx3.wait();

  // Save deployment info + ABI for backend and frontend
  const artifact = await hre.artifacts.readArtifact("TrustCloudRegistry");
  const deploymentData = {
    contractAddress,
    chainId: Number((await hre.ethers.provider.getNetwork()).chainId),
    adminAddress: deployer.address,
    oracleAddress: deployer.address,
    ownerAddress: ownerUser.address,
    consumerAddress: consumerUser.address,
    providerAddress: providerEntity.address,
    abi: artifact.abi,
    deployedAt: new Date().toISOString(),
  };

  const outPath = path.join(__dirname, "..", "deployment.json");
  fs.writeFileSync(outPath, JSON.stringify(deploymentData, null, 2));
  console.log("Saved deployment info to", outPath);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
