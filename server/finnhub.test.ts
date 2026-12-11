import { test } from "node:test";
import assert from "node:assert/strict";
import { fetchEconomicCalendar, fetchFinnhubNews, NEWS_CATEGORIES, NEWS_TICKERS } from "./routes";

const unexpectedFetch: typeof fetch = async () => {
  throw new Error("fetch must not be called");
};

test("no API key means an empty calendar and no Finnhub call", async () => {
  assert.deepEqual(await fetchEconomicCalendar("", unexpectedFetch), []);
});

test("news fetch requests every configured category and ticker, once each", async () => {
  const requested: string[] = [];
  const recordingFetch: typeof fetch = async (input) => {
    const url = new URL(String(input));
    requested.push(url.searchParams.get("category") ?? url.searchParams.get("symbol") ?? "");
    return new Response("[]", { status: 200 });
  };
  const { errors } = await fetchFinnhubNews("test-key", recordingFetch);
  assert.deepEqual(errors, []);
  assert.deepEqual(requested.sort(), [...NEWS_CATEGORIES, ...NEWS_TICKERS].sort());
});

test("news fetch failures are returned, not swallowed, and never include the key", async () => {
  const article = { id: 1, headline: "h", summary: "s", source: "src", url: "u", datetime: 1 };
  const flakyFetch: typeof fetch = async (input) => {
    const url = new URL(String(input));
    if (url.searchParams.get("category") === "forex") return new Response("limit", { status: 429 });
    if (url.searchParams.get("symbol") === "NVDA") throw new Error("fetch failed");
    return new Response(JSON.stringify([article]), { status: 200 });
  };
  const { items, errors } = await fetchFinnhubNews("secret-key", flakyFetch);
  assert.deepEqual(errors.sort(), ["news NVDA: fetch failed", "news forex: HTTP 429"]);
  assert.equal(items.length, NEWS_CATEGORIES.length + NEWS_TICKERS.length - 2);
  assert.ok(errors.every(e => !e.includes("secret-key")));
});
