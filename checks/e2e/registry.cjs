const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const origin = process.env.REGISTRY_URL ?? "http://localhost:3000";
const evidence = process.env.EVIDENCE_DIR;

function pdf(text) {
  const stream = `BT /F1 14 Tf 50 750 Td (${text}) Tj ET\n`;
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    `<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}endstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  let output = "%PDF-1.4\n";
  const offsets = [0];
  objects.forEach((value, index) => {
    offsets.push(Buffer.byteLength(output));
    output += `${index + 1} 0 obj\n${value}\nendobj\n`;
  });
  const xref = Buffer.byteLength(output);
  output += `xref\n0 ${offsets.length}\n0000000000 65535 f \n`;
  output += offsets.slice(1).map(offset => `${String(offset).padStart(10, "0")} 00000 n \n`).join("");
  output += `trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return { name: "coursework.pdf", mimeType: "application/pdf", buffer: Buffer.from(output) };
}

async function capture(page, name) {
  if (!evidence) return;
  await fs.mkdir(evidence, { recursive: true });
  await page.screenshot({ path: path.join(evidence, `${name}.png`), fullPage: true });
}

async function visitScreens(page) {
  await page.goto(origin);
  const screens = [
    ["Регистрация", "Регистрация PDF", "/"],
    ["Проверка", "Проверка PDF", "/verify"],
  ];
  for (const [link, heading, route] of screens) {
    await page.getByRole("navigation", { name: "Разделы реестра" }).getByRole("link", { name: link }).click();
    await page.getByRole("heading", { name: heading, exact: true }).waitFor();
    assert.equal(new URL(page.url()).pathname, route);
    await page.getByLabel("PDF-файл").waitFor();
  }
}

async function connectedAddress(page) {
  const menu = page.getByLabel("Меню кошелька");
  await menu.click();
  await page.getByRole("button", { name: "Скопировать адрес" }).click();
  await page.getByText("Адрес скопирован", { exact: true }).waitFor();
  const address = await page.evaluate(() => navigator.clipboard.readText());
  assert.match(address, /^0x[0-9a-f]{40}$/i, "Local wallet address is available after connection");
  await menu.click();
  return address;
}

async function main() {
  const browser = await chromium.launch({ args: ["--no-sandbox"] });
  try {
    const page = await browser.newPage({
      viewport: { width: 960, height: 680 },
      deviceScaleFactor: 2,
      locale: "ru-RU",
      permissions: ["clipboard-read", "clipboard-write"],
    });
    page.setDefaultTimeout(30_000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await visitScreens(page);
    await page.getByRole("link", { name: "Регистрация", exact: true }).click();
    await page.getByLabel("Меню кошелька").click();
    await page.getByRole("button", { name: "Отключить кошелёк" }).click();
    await page.getByRole("button", { name: "Подключить кошелёк" }).click();
    const modal = page.getByRole("dialog");
    await modal.getByText("MetaMask", { exact: true }).first().waitFor();
    await modal.getByText(/burner wallet/i).first().click();
    const faucet = page.getByRole("button", { name: "Получить тестовые ETH" });
    await page.getByText("0.0000 ETH", { exact: true }).waitFor();
    await faucet.click();
    const notice = page.getByText("Зачислен 1 тестовый ETH.", { exact: true });
    await notice.waitFor();
    await page.getByText("1.0000 ETH", { exact: true }).waitFor();
    await notice.waitFor({ state: "detached" });
    const sender = await connectedAddress(page);

    const original = pdf("Submitted version");
    const changed = pdf("Changed version");
    await page.getByLabel("PDF-файл").setInputFiles(original);
    await page.getByRole("button", { name: "Зарегистрировать PDF" }).click();
    await page.getByText(/PDF зарегистрирован\. Блок/).waitFor();
    assert.equal(await page.getByRole("button", { name: "Зарегистрировать PDF" }).isDisabled(), true);
    await capture(page, "01-registered");
    await page.getByLabel("Меню кошелька").click();
    await page.getByRole("button", { name: "Отключить кошелёк" }).click();
    await page.getByRole("button", { name: "Подключить кошелёк" }).waitFor();

    await page.getByRole("link", { name: "Проверка", exact: true }).click();
    await page.getByLabel("Адрес кошелька отправителя").fill(sender);
    await page.getByLabel("PDF-файл").setInputFiles(original);
    await page.getByRole("button", { name: "Проверить PDF" }).click();
    await page.getByText(/PDF совпадает с зарегистрированной версией/).waitFor();
    await capture(page, "02-matches");

    await page.getByLabel("PDF-файл").setInputFiles(changed);
    await page.getByRole("button", { name: "Проверить PDF" }).click();
    await page.getByText("Запись для этого файла и отправителя не найдена.").waitFor();
    assert.equal(await page.getByText(/PDF совпадает с зарегистрированной версией/).count(), 0);
    await capture(page, "03-not-found");

    await page.getByLabel("PDF-файл").setInputFiles({
      name: "broken.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("Not a PDF"),
    });
    await page.getByRole("alert").getByText("Файл не распознан как PDF.").waitFor();
    assert.equal(await page.getByRole("button", { name: "Проверить PDF" }).isDisabled(), true);
    assert.deepEqual(errors, []);
    console.log("Пройдены обход двух страниц, пополнение с 0 до 1 ETH, регистрация, обе сверки без кошелька и отказ для файла без сигнатуры PDF.");
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
