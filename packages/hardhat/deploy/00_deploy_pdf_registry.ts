import { DeployFunction } from "hardhat-deploy/types";

const deployPdfRegistry: DeployFunction = async ({ deployments, getNamedAccounts }) => {
  const { deployer } = await getNamedAccounts();
  await deployments.deploy("PdfRegistry", { from: deployer, args: [], log: true });
};

deployPdfRegistry.tags = ["PdfRegistry"];
export default deployPdfRegistry;
