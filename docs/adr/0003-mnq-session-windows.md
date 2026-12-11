# 0003. MNQ session windows and the alert zone

## Context

`GET /api/market-status` in `server/routes.ts` tells the client which session MNQ is in, and alerts only fire in the alert zone.

## Decision

All times are Central Time (CT).

- Regular Trading Hours (RTH): 8:30 CT to 15:00 CT (`rthOpen`, `rthClose`).
- Pre-market: 8:00 CT, 30 minutes before RTH (`preMarketStart`).
- CME MNQ trades 5:00 PM CT Sunday to 4:00 PM CT Friday. Globex break: 3:15 PM to 3:30 PM CT (`isGlobexBreak`).
- The alert zone (`alertZone`) is pre-market plus RTH.

## Consequences

Outside the alert zone the status reads as extended hours, weekend, or the Globex break. How CT is computed from UTC is tracked on its own fix card.
