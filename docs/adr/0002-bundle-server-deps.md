# 0002. Bundle allowlisted server dependencies

## Context

The server is bundled with esbuild in `script/build.ts`.

## Decision

Server dependencies in the `allowlist` in `script/build.ts` are bundled into `dist/server.cjs` instead of left external, to reduce openat(2) syscalls, which helps cold start times.

## Consequences

A new server dependency stays external unless it is added to the allowlist.
