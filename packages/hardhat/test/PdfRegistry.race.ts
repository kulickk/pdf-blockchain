import { expect } from "chai";
import { ethers, network } from "hardhat";

describe("PdfRegistry simultaneous writes", () => {
  it("includes only one registration when two writes for the same pair reach one block", async () => {
    const [, sender] = await ethers.getSigners();
    const registry = await ethers.deployContract("PdfRegistry");
    await registry.waitForDeployment();
    const digest = ethers.sha256(ethers.toUtf8Bytes("same PDF"));
    const nonce = await sender.getNonce();

    await network.provider.send("evm_setAutomine", [false]);
    try {
      const first = await registry.connect(sender).registerPdf(digest, { gasLimit: 100_000, nonce });
      const second = await registry.connect(sender).registerPdf(digest, { gasLimit: 100_000, nonce: nonce + 1 });
      await network.provider.send("evm_mine");

      const firstReceipt = await ethers.provider.getTransactionReceipt(first.hash);
      const secondReceipt = await ethers.provider.getTransactionReceipt(second.hash);
      if (!firstReceipt || !secondReceipt) throw Error("Both transactions must be included in the block");
      expect(secondReceipt.blockNumber).to.equal(firstReceipt.blockNumber);
      expect(firstReceipt.status).to.equal(1);
      expect(secondReceipt.status).to.equal(0);
      expect(await registry.getRegistration(sender.address, digest)).to.deep.equal([
        true,
        BigInt(firstReceipt.blockNumber),
      ]);
    } finally {
      await network.provider.send("evm_setAutomine", [true]);
    }
  });
});
