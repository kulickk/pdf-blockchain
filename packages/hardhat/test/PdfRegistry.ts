import { expect } from "chai";
import { ethers } from "hardhat";
import { loadFixture } from "@nomicfoundation/hardhat-network-helpers";

const digest = ethers.sha256(ethers.toUtf8Bytes("first PDF"));
const otherDigest = ethers.sha256(ethers.toUtf8Bytes("changed PDF"));

async function deployRegistry() {
  const [, sender, recipient] = await ethers.getSigners();
  const registry = await ethers.deployContract("PdfRegistry");
  await registry.waitForDeployment();
  return { registry, sender, recipient };
}

describe("PdfRegistry", () => {
  it("records the registration block for the sender and digest", async () => {
    const { registry, sender } = await loadFixture(deployRegistry);
    const transaction = await registry.connect(sender).registerPdf(digest);
    const receipt = await mined(transaction);
    expect(await registry.getRegistration(sender.address, digest)).to.deep.equal([true, BigInt(receipt.blockNumber)]);
  });

  it("emits the sender, digest and registration block", async () => {
    const { registry, sender } = await loadFixture(deployRegistry);
    const transaction = await registry.connect(sender).registerPdf(digest);
    const receipt = await mined(transaction);
    await expect(transaction).to.emit(registry, "PdfRegistered").withArgs(sender.address, digest, receipt.blockNumber);
  });

  it("rejects a zero digest and keeps the original registration on duplicate", async () => {
    const { registry, sender } = await loadFixture(deployRegistry);
    await expect(registry.connect(sender).registerPdf(ethers.ZeroHash)).to.be.revertedWith("Empty digest");

    const transaction = await registry.connect(sender).registerPdf(digest);
    const receipt = await mined(transaction);
    await expect(registry.connect(sender).registerPdf(digest)).to.be.revertedWith("Already registered");
    expect(await registry.getRegistration(sender.address, digest)).to.deep.equal([true, BigInt(receipt.blockNumber)]);
  });

  it("returns an explicit missing result for a different file or sender", async () => {
    const { registry, sender, recipient } = await loadFixture(deployRegistry);
    await registry.connect(sender).registerPdf(digest);
    expect(await registry.getRegistration(sender.address, otherDigest)).to.deep.equal([false, 0n]);
    expect(await registry.getRegistration(recipient.address, digest)).to.deep.equal([false, 0n]);
  });

  it("allows different wallets to register the same digest independently", async () => {
    const { registry, sender, recipient } = await loadFixture(deployRegistry);
    await registry.connect(sender).registerPdf(digest);
    await registry.connect(recipient).registerPdf(digest);
    expect((await registry.getRegistration(sender.address, digest)).found).to.equal(true);
    expect((await registry.getRegistration(recipient.address, digest)).found).to.equal(true);
  });
});

async function mined(transaction: { wait: () => Promise<{ blockNumber: number } | null> }) {
  const receipt = await transaction.wait();
  if (!receipt) throw Error("Transaction was not mined");
  return receipt;
}
