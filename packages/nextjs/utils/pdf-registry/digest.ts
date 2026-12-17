import { bytesToHex } from "viem";

const MAX_PDF_BYTES = 20 * 1024 * 1024;

export async function digestPdf(file: File) {
  if (file.size === 0 || file.size > MAX_PDF_BYTES) {
    throw new Error("Выберите непустой PDF размером до 20 МБ.");
  }
  if ((await file.slice(0, 5).text()) !== "%PDF-") {
    throw new Error("Файл не распознан как PDF.");
  }
  if (!globalThis.crypto?.subtle) {
    throw new Error("Для вычисления хеша откройте приложение через localhost или HTTPS.");
  }

  const bytes = await file.arrayBuffer();
  const hash = await globalThis.crypto.subtle.digest("SHA-256", bytes);
  return bytesToHex(new Uint8Array(hash));
}
