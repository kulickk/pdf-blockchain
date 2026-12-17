"use client";

import { FormEvent, useRef, useState } from "react";
import { BaseError, ContractFunctionRevertedError, type Hex, UserRejectedRequestError, parseEventLogs } from "viem";
import { hardhat } from "viem/chains";
import { useAccount, usePublicClient, useWriteContract } from "wagmi";
import { PdfFileField } from "~~/components/pdf-registry/PdfFileField";
import { DigestValue } from "~~/components/pdf-registry/RegistryPanel";
import { useDeployedContractInfo } from "~~/hooks/scaffold-eth";

type TxState =
  | { kind: "idle" | "signing" }
  | { kind: "confirming"; hash: Hex }
  | { kind: "success"; hash: Hex; block: bigint }
  | { kind: "error"; message: string; hash?: Hex };

function registrationError(error: unknown) {
  if (!(error instanceof BaseError)) return "Не удалось зарегистрировать PDF. Попробуйте ещё раз.";
  if (error.walk(cause => cause instanceof UserRejectedRequestError) instanceof UserRejectedRequestError) {
    return "Подтверждение в кошельке отменено. Можно повторить регистрацию.";
  }
  const revert = error.walk(cause => cause instanceof ContractFunctionRevertedError);
  if (revert instanceof ContractFunctionRevertedError && revert.reason === "Already registered") {
    return "Этот PDF уже зарегистрирован с вашего адреса.";
  }
  return "Не удалось зарегистрировать PDF. Проверьте сеть и баланс кошелька, затем повторите.";
}

export function RegisterPdfForm() {
  const [digest, setDigest] = useState<Hex>();
  const [tx, setTx] = useState<TxState>({ kind: "idle" });
  const pending = useRef(false);
  const { address, chainId } = useAccount();
  const client = usePublicClient({ chainId: hardhat.id });
  const { data: contract, isLoading: loadingContract } = useDeployedContractInfo({
    contractName: "PdfRegistry",
    chainId: hardhat.id,
  });
  const { writeContractAsync } = useWriteContract();
  const busy = tx.kind === "signing" || tx.kind === "confirming";

  async function register(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending.current || !digest || !contract || !address || !client || chainId !== hardhat.id) return;
    pending.current = true;
    setTx({ kind: "signing" });
    let hash: Hex | undefined;
    try {
      const { request } = await client.simulateContract({
        address: contract.address,
        abi: contract.abi,
        functionName: "registerPdf",
        args: [digest],
        account: address,
      });
      hash = await writeContractAsync({ ...request, chainId: hardhat.id });
      setTx({ kind: "confirming", hash });
      const receipt = await client.waitForTransactionReceipt({ hash, timeout: 60_000 });
      hash = receipt.transactionHash;
      const registrations = parseEventLogs({ abi: contract.abi, logs: receipt.logs, eventName: "PdfRegistered" });
      const recorded = registrations.some(
        log =>
          log.address.toLowerCase() === contract.address.toLowerCase() &&
          log.args.sender.toLowerCase() === address.toLowerCase() &&
          log.args.digest === digest,
      );
      if (receipt.status === "success" && recorded) {
        setTx({ kind: "success", hash, block: receipt.blockNumber });
      } else {
        setTx({ kind: "error", message: "Транзакция не подтвердила регистрацию этого PDF.", hash });
      }
    } catch (error) {
      setTx({
        kind: "error",
        message: hash
          ? "Транзакция отправлена, но подтверждение не получено. Проверьте запись на странице сверки."
          : registrationError(error),
        hash,
      });
    } finally {
      pending.current = false;
    }
  }

  return (
    <form className="grid gap-4" onSubmit={register}>
      <PdfFileField
        disabled={busy}
        onDigest={value => {
          setDigest(value);
          setTx({ kind: "idle" });
        }}
      />
      {digest && <DigestValue digest={digest} />}
      {!address && <div className="alert alert-info">Подключите кошелёк для регистрации.</div>}
      {address && chainId !== hardhat.id && <div className="alert alert-warning">Переключите кошелёк на Hardhat.</div>}
      {loadingContract && <div role="status">Проверяем доступность реестра…</div>}
      {!loadingContract && !contract && (
        <div className="alert alert-error" role="alert">
          Реестр недоступен. Проверьте подключение к локальной сети и обновите страницу.
        </div>
      )}
      <button
        type="submit"
        className="btn btn-primary justify-self-start"
        disabled={!digest || !contract || !address || chainId !== hardhat.id || busy || tx.kind === "success"}
      >
        Зарегистрировать PDF
      </button>
      {tx.kind === "signing" && <div role="status">Подтвердите транзакцию в кошельке.</div>}
      {tx.kind === "confirming" && <div role="status">Ожидаем подтверждения в сети…</div>}
      {tx.kind === "success" && (
        <div className="alert alert-success" role="status">
          PDF зарегистрирован. Блок {tx.block.toString()}.
        </div>
      )}
      {tx.kind === "error" && (
        <div className="alert alert-error" role="alert">
          {tx.message}
        </div>
      )}
      {"hash" in tx && tx.hash && (
        <p className="my-0 break-all text-sm">
          Транзакция <code>{tx.hash}</code>
        </p>
      )}
    </form>
  );
}
