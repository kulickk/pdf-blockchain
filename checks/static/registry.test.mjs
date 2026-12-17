import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const source = path => readFile(new URL("../../" + path, import.meta.url), "utf8");
const register = "packages/nextjs/components/pdf-registry/RegisterPdfForm.tsx";
const verify = "packages/nextjs/components/pdf-registry/VerifyPdfForm.tsx";

test("architecture: PDF bytes stay in the browser hashing module", async () => {
  const files = await Promise.all([
    source("packages/nextjs/utils/pdf-registry/digest.ts"),
    source("packages/nextjs/components/pdf-registry/PdfFileField.tsx"),
    source(register),
    source(verify),
  ]);
  assert.match(files[0], /subtle\.digest\("SHA-256", bytes\)/);
  files.forEach(code => assert.doesNotMatch(code, /\b(fetch|XMLHttpRequest|FormData|sendBeacon)\b/));
  assert.doesNotMatch(files[2] + files[3], /\b(FileReader|arrayBuffer|Buffer)\b/);
});

test("architecture: verification has no transaction or wallet dependency", async () => {
  const code = await source(verify);
  assert.match(code, /functionName:\s*"getRegistration"/);
  assert.doesNotMatch(code, /useAccount|useWalletClient|useWriteContract|writeContractAsync|registerPdf/);
});

test("frontend guard: PDF input is labelled and read and write outcomes are announced", async () => {
  const input = await source("packages/nextjs/components/pdf-registry/PdfFileField.tsx");
  assert.match(input, /<label htmlFor=\{inputId\}/);
  assert.match(input, /id=\{inputId\}/);
  assert.match(input, /aria-invalid=/);
  for (const path of [register, verify]) {
    const form = await source(path);
    assert.match(form, /role="status"/);
    assert.match(form, /role="alert"/);
    assert.match(form, /type="submit"/);
  }
});

test("frontend guard: ETH balance does not wait for a fiat price or invent a missing balance", async () => {
  const balance = await source("packages/nextjs/components/scaffold-eth/Balance.tsx");
  assert.doesNotMatch(balance, /isFetching|isNativeCurrencyPriceFetching/);
  assert.match(balance, /isError \|\| !balance/);
  assert.match(balance, /formatEther\(balance.value\)/);
  assert.match(balance, /aria-live="polite"/);
});
