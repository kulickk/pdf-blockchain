FROM node:22-slim AS dependencies
WORKDIR /app
ENV HUSKY=0 NEXT_TELEMETRY_DISABLED=1
COPY package.json yarn.lock .yarnrc.yml ./
COPY .yarn ./.yarn
COPY packages/hardhat/package.json ./packages/hardhat/package.json
COPY packages/nextjs/package.json ./packages/nextjs/package.json
RUN --mount=type=cache,target=/var/cache/yarn ln -sf /app/.yarn/releases/yarn-3.2.3.cjs /usr/local/bin/yarn \
    && YARN_ENABLE_GLOBAL_CACHE=true YARN_GLOBAL_FOLDER=/var/cache/yarn yarn install --immutable --mode=skip-build

FROM dependencies AS source
COPY . .

FROM source AS verify
RUN node --check checks/e2e/registry.cjs && node --check checks/static/registry.test.mjs \
    && bash -n scripts/start-local.sh \
    && yarn workspace @se-2/hardhat hardhat deploy --network hardhat --write true \
    && yarn hardhat:check-types \
    && yarn next:build

FROM source AS app
CMD ["bash", "scripts/start-local.sh"]
