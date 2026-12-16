set -eu
cd "$(dirname "$0")"
node_modules/.bin/esbuild ds.mjs --tsconfig=deepseek/tsconfig.base.json --bundle --format=esm --target=node22 --platform=node --outfile=dist/deepseek-loop.mjs --banner:js="import { createRequire as makeReq } from 'node:module';const require=makeReq(import.meta.url);"
