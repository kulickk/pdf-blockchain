"use client";

import { FormEvent, useState } from "react";
import { type Address, type Hex, getAddress, isAddress, zeroAddress } from "viem";
import { hardhat } from "viem/chains";
import { PdfFileField } from "~~/components/pdf-registry/PdfFileField";
import { DigestValue } from "~~/components/pdf-registry/RegistryPanel";
import { useDeployedContractInfo, useScaffoldReadContract } from "~~/hooks/scaffold-eth";

type Lookup = { sender: Address; digest: Hex; request: number };

function LookupResult({ sender, digest }: Omit<Lookup, "request">) {
  const { data: contract, isLoading: loadingContract } = useDeployedContractInfo({
    contractName: "PdfRegistry",
    chainId: hardhat.id,
  });
  const result = useScaffoldReadContract({
    contractName: "PdfRegistry",
    functionName: "getRegistration",
    args: [sender, digest],
    chainId: hardhat.id,
    watch: false,
    query: { enabled: !!contract, refetchOnMount: "always", retry: false },
  });
  if (loadingContract || result.isFetching) return <div role="status">Проверяем запись в блокчейне…</div>;
  if (!contract || result.isError) {
    return (
      <div className="alert alert-error" role="alert">
        Не удалось прочитать реестр. Проверьте сеть и повторите проверку.
      </div>
    );
  }
  if (!result.data) return <div role="status">Проверяем запись в блокчейне…</div>;
  const [found, block] = result.data;
  if (!found) {
    return (
      <div className="alert alert-warning" role="status">
        Запись для этого файла и отправителя не найдена.
      </div>
    );
  }
  return (
    <div className="alert alert-success" role="status">
      PDF совпадает с зарегистрированной версией. Блок {block.toString()}.
    </div>
  );
}

export function VerifyPdfForm() {
  const [digest, setDigest] = useState<Hex>();
  const [sender, setSender] = useState("");
  const [senderError, setSenderError] = useState(false);
  const [lookup, setLookup] = useState<Lookup>();

  function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const candidate = sender.trim();
    if (!digest) return;
    if (!isAddress(candidate) || getAddress(candidate) === zeroAddress) {
      setSenderError(true);
      setLookup(undefined);
      return;
    }
    const normalized = getAddress(candidate);
    setLookup(previous => ({ sender: normalized, digest, request: (previous?.request ?? 0) + 1 }));
  }

  return (
    <form className="grid gap-4" onSubmit={verify}>
      <PdfFileField
        onDigest={value => {
          setDigest(value);
          setLookup(undefined);
        }}
      />
      {digest && <DigestValue digest={digest} />}
      <fieldset className="fieldset">
        <label className="fieldset-legend" htmlFor="sender-address">
          Адрес кошелька отправителя
        </label>
        <input
          id="sender-address"
          className="input w-full font-mono"
          autoComplete="off"
          spellCheck={false}
          required
          value={sender}
          aria-invalid={senderError}
          aria-describedby="sender-hint"
          onChange={event => {
            setSender(event.target.value);
            setSenderError(false);
            setLookup(undefined);
          }}
        />
        <span id="sender-hint" className="label">
          Уточните адрес у отправителя.
        </span>
        {senderError && <span role="alert">Укажите корректный адрес Ethereum.</span>}
      </fieldset>
      <button type="submit" className="btn btn-primary justify-self-start" disabled={!digest}>
        Проверить PDF
      </button>
      {lookup && <LookupResult key={lookup.request} sender={lookup.sender} digest={lookup.digest} />}
    </form>
  );
}
