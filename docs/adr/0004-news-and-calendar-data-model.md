# 0004. News and calendar data model

## Context

`shared/schema.ts` defines the news article and economic calendar event tables. The column types do not show the units or the allowed values.

## Decision

- `newsItems.publishedAt` and `calendarEvents.scheduledAt` are unix timestamps in seconds. Calendar times are read as CT.
- News `category` is one of: general, earnings, fed, macro, geopolitical.
- News `impact` is one of: low, medium, high, critical.
- Calendar `impact` is one of: low, medium, high.

## Consequences

Producers (`server/routes.ts`) and the client (`client/src/pages/Dashboard.tsx`) must use these units and values.
