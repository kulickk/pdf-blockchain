#!/usr/bin/env bash
set -euo pipefail

yarn workspace @se-2/hardhat hardhat node --network hardhat --no-deploy --hostname 0.0.0.0 >/dev/null 2>&1 &
chain_pid=$!
frontend_pid=

cleanup() {
  kill "$chain_pid" ${frontend_pid:+"$frontend_pid"} 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

node <<'EOF'
const { setTimeout: delay } = require('node:timers/promises');
(async () => {
  for (let attempt = 0; attempt < 60; attempt++) {
    const response = await fetch('http://127.0.0.1:8545', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ jsonrpc: '2.0', method: 'eth_chainId', id: 1 }),
      signal: AbortSignal.timeout(1000),
    }).catch(() => undefined);
    if (response?.ok && (await response.json()).result === '0x7a69') return;
    await delay(1000);
  }
  throw new Error('Локальная сеть Hardhat не ответила за отведённое время.');
})().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
EOF

yarn workspace @se-2/hardhat hardhat deploy --network localhost --reset
yarn workspace @se-2/nextjs dev --hostname 0.0.0.0 &
frontend_pid=$!
wait -n "$chain_pid" "$frontend_pid"
