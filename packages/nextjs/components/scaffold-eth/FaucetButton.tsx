"use client";

import { useState } from "react";
import { createWalletClient, http, parseEther } from "viem";
import { hardhat } from "viem/chains";
import { useAccount, usePublicClient } from "wagmi";
import { BanknotesIcon } from "@heroicons/react/24/outline";
import { useWatchBalance } from "~~/hooks/scaffold-eth/useWatchBalance";
import { notification } from "~~/utils/scaffold-eth";

const FAUCET_ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266";
const localWalletClient = createWalletClient({ chain: hardhat, transport: http() });

export const FaucetButton = () => {
  const { address, chainId } = useAccount();
  const client = usePublicClient({ chainId: hardhat.id });
  const { refetch } = useWatchBalance({ address });
  const [loading, setLoading] = useState(false);

  async function sendETH() {
    if (!address || !client || loading || chainId !== hardhat.id) return;
    setLoading(true);
    try {
      const hash = await localWalletClient.sendTransaction({
        account: FAUCET_ADDRESS,
        to: address,
        value: parseEther("1"),
      });
      const receipt = await client.waitForTransactionReceipt({ hash, timeout: 30_000 });
      if (receipt.status === "reverted") {
        notification.error("Сеть отклонила пополнение. Повторите попытку.");
        return;
      }
      await refetch();
      notification.success("Зачислен 1 тестовый ETH.");
    } catch {
      notification.error("Пополнение не подтверждено. Проверьте сеть Hardhat и баланс перед повторной попыткой.");
    } finally {
      setLoading(false);
    }
  }

  if (chainId !== hardhat.id || !address) return null;

  return (
    <button
      type="button"
      className="btn btn-secondary btn-sm"
      aria-label="Получить тестовые ETH"
      onClick={sendETH}
      disabled={!client || loading}
    >
      {loading ? <span className="loading loading-spinner loading-xs" /> : <BanknotesIcon className="h-4 w-4" />}
      <span className="hidden md:inline">{loading ? "Зачисляем…" : "+1 тестовый ETH"}</span>
    </button>
  );
};
