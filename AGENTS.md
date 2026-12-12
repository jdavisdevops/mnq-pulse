# Agent memory (continual learning)

## Learned User Preferences

## Learned Workspace Facts

- The server is stateless apart from in-memory settings; DATABASE_URL is not required at runtime. News and calendar are fetched live by `GET /api/feed`; read and alert state live in the browser (localStorage).
- `POST /api/settings` requires header `x-settings-token` equal to the `SETTINGS_WRITE_TOKEN` env var; if the var is unset every write is refused (401).

## For other agents: pulling the feed

Stateless, no auth. One GET returns live news + calendar + market context:

```
curl -s https://mnq-pulse.vercel.app/api/feed | jq '.news[] | {headline, impact, source, url}'
```

- Shape: `{ generatedAt, count, hasApiKey, news[], calendar[] }`. Returns up to 100 news items; slice client-side (`jq '.news[:20]'`). Query params are NOT honored on Vercel (the `/api/*` → `/index?__path=` rewrite drops the query string).
- Edge-cached at Vercel CDN (`s-maxage=60`) — hits Finnhub ~once/min total, so safe to poll from many agents.
- `FINNHUB_API_KEY` lives only as a Vercel env var; never returned in any response.
