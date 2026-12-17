import { connectorsForWallets } from "@rainbow-me/rainbowkit";
import { metaMaskWallet } from "@rainbow-me/rainbowkit/wallets";
import { rainbowkitBurnerWallet } from "burner-connector";
import scaffoldConfig from "~~/scaffold.config";

export function wagmiConnectors() {
  if (typeof window === "undefined") return [];

  return connectorsForWallets(
    [{ groupName: "Кошельки для локальной сети", wallets: [metaMaskWallet, rainbowkitBurnerWallet] }],
    {
      appName: "Реестр PDF",
      projectId: scaffoldConfig.walletConnectProjectId,
    },
  );
}
