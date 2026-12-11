# 0001. Run the Express app as a Vercel serverless function

## Context

mnq-pulse deploys to Vercel. Vercel looks for `server.{ts,js}` at the repo root and uses its default export. Local dev still runs through `server/index.ts` (`npm run dev`).

On Vercel, rewrites send `/api/*` to `/index`, so `req.url` is `/index`. And `public/` is not available in Vercel's function bundle, so the function cannot read the SPA HTML from disk.

## Decision

- `server.ts` is the Vercel entry. It awaits the promise exported from `server/index.ts` (`getApp`), which resolves to the Express app once routes are registered.
- The real path is passed in the `__path` query param (set by the rewrites `script/build.ts` writes into the Vercel output config), and `server/index.ts` restores `req.url` from it so Express route matching works (for example `POST /api/settings`).
- `script/embed-html.ts` embeds `dist/public/index.html` into `server/embedded-index.ts`, and `server/index.ts` serves that embedded HTML on Vercel instead of reading `public/`.
- `drizzle.config.ts` only requires `DATABASE_URL` when Drizzle Kit itself runs (for example `db:push`), not during app build or run.

## Consequences

Routes must not depend on the raw `req.url` before the `__path` rewrite. Any change to the client HTML needs `embed-html` to run in the build. The app builds and runs without a database.
