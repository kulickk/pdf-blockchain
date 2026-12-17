"use client";

import { ChangeEvent, useId, useRef, useState } from "react";
import type { Hex } from "viem";
import { digestPdf } from "~~/utils/pdf-registry/digest";

export function PdfFileField({ onDigest, disabled }: { onDigest: (digest?: Hex) => void; disabled?: boolean }) {
  const inputId = useId();
  const selection = useRef(0);
  const [status, setStatus] = useState<{ kind: "idle" | "loading" } | { kind: "error"; message: string }>({
    kind: "idle",
  });

  async function onChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    const request = ++selection.current;
    onDigest();
    if (!file) {
      setStatus({ kind: "idle" });
      return;
    }

    setStatus({ kind: "loading" });
    try {
      const digest = await digestPdf(file);
      if (request === selection.current) {
        setStatus({ kind: "idle" });
        onDigest(digest);
      }
    } catch (error) {
      if (request === selection.current) {
        setStatus({
          kind: "error",
          message: error instanceof Error ? error.message : "Не удалось прочитать файл. Выберите его ещё раз.",
        });
      }
    }
  }

  return (
    <fieldset className="fieldset">
      <label htmlFor={inputId} className="fieldset-legend">
        PDF-файл
      </label>
      <input
        id={inputId}
        type="file"
        accept=".pdf,application/pdf"
        className="file-input w-full"
        aria-describedby={inputId + "-hint"}
        aria-invalid={status.kind === "error"}
        disabled={disabled}
        onChange={onChange}
      />
      <div id={inputId + "-hint"} className="label">
        До 20 МБ. Файл остаётся на устройстве.
      </div>
      {status.kind === "loading" && <span role="status">Вычисляем SHA-256…</span>}
      {status.kind === "error" && (
        <span className="text-error-content bg-error rounded-field px-3 py-2" role="alert">
          {status.message}
        </span>
      )}
    </fieldset>
  );
}
