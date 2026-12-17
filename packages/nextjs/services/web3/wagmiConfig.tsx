import { wagmiConnectors } from "./wagmiConnectors";
import { http } from "viem";
import { hardhat } from "viem/chains";
import { createConfig } from "wagmi";

export const enabledChains = [hardhat] as const;

export const wagmiConfig = createConfig({
  chains: enabledChains,
  connectors: wagmiConnectors(),
  ssr: true,
  transports: { [hardhat.id]: http() },
});
