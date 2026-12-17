#!/bin/sh
set -eu

npm install --prefix /tmp/pdf-registry-check --no-save playwright@1.56.1
NODE_PATH=/tmp/pdf-registry-check/node_modules node /checks/registry.cjs
