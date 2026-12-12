import type { Express, Request, Response, NextFunction } from "express";
import type { Server } from "http";
import { storage } from "./storage";
import { marketStatus } from "./market-status";
import type { InsertNewsItem, InsertCalendarEvent, AlertSettings } from "@shared/schema";
import { timingSafeEqual, createHash } from "crypto";

const HIGH_IMPACT_KEYWORDS = [
  "fomc", "federal reserve", "fed rate", "interest rate", "rate decision",
  "cpi", "inflation", "pce", "core inflation",
  "nfp", "nonfarm payroll", "jobs report", "unemployment",
  "gdp", "recession", "yield curve",
  "nvidia", "nvda", "microsoft", "msft", "apple", "aapl", "meta", "google", "alphabet",
  "tariff", "trade war", "china", "sanctions",
  "earnings miss", "earnings beat", "guidance cut", "downgrade", "upgrade",
  "sec", "doj", "antitrust", "regulation",
  "ai", "artificial intelligence", "semiconductor",
];

const MEDIUM_IMPACT_KEYWORDS = [
  "nasdaq", "tech", "big tech", "ism", "pmi", "retail sales",
  "housing", "consumer confidence", "producer price", "ppi",
  "treasury", "bond", "yield", "debt ceiling",
  "earnings", "revenue", "guidance", "forecast",
  "bank", "credit", "liquidity",
];

function classifyImpact(text: string): "low" | "medium" | "high" | "critical" {
  const lower = text.toLowerCase();
  const highHits = HIGH_IMPACT_KEYWORDS.filter(k => lower.includes(k));
  if (highHits.length >= 3) return "critical";
  if (highHits.length >= 1) return "high";
  const medHits = MEDIUM_IMPACT_KEYWORDS.filter(k => lower.includes(k));
  if (medHits.length >= 1) return "medium";
  return "low";
}

function classifyCategory(text: string): string {
  const lower = text.toLowerCase();
  if (lower.includes("fomc") || lower.includes("federal reserve") || lower.includes("fed rate") || lower.includes("powell")) return "fed";
  if (lower.includes("cpi") || lower.includes("inflation") || lower.includes("pce") || lower.includes("gdp") || lower.includes("nfp") || lower.includes("payroll") || lower.includes("unemployment") || lower.includes("pmi") || lower.includes("ism")) return "macro";
  if (lower.includes("earnings") || lower.includes("revenue") || lower.includes("eps") || lower.includes("guidance")) return "earnings";
  if (lower.includes("tariff") || lower.includes("trade war") || lower.includes("china") || lower.includes("sanction") || lower.includes("geopolit")) return "geopolitical";
  return "general";
}

const HIGH_IMPACT_EVENTS = [
  "FOMC", "Federal Reserve", "CPI", "Core CPI", "PCE", "Core PCE",
  "Nonfarm Payroll", "NFP", "Unemployment Rate", "GDP", "ISM",
  "Retail Sales", "PPI", "JOLTS", "Consumer Confidence",
];

export async function fetchEconomicCalendar(apiKey: string, fetchImpl: typeof fetch = fetch): Promise<InsertCalendarEvent[]> {
  if (!apiKey) return [];

  const today = new Date();
  const from = today.toISOString().split("T")[0];
  const endDate = new Date(today.getTime() + 7 * 24 * 3600 * 1000);
  const to = endDate.toISOString().split("T")[0];

  try {
    const url = `https://finnhub.io/api/v1/calendar/economic?from=${from}&to=${to}&token=${apiKey}`;
    const resp = await fetchImpl(url);
    if (!resp.ok) {
      console.error(`calendar: HTTP ${resp.status}`);
      return [];
    }
    const data = await resp.json() as { economicCalendar?: Array<{
      event: string; country: string; time: string; impact: string;
      estimate?: string; prev?: string; actual?: string; unit?: string;
    }> };
    
    if (!data.economicCalendar) return [];

    return data.economicCalendar
      .filter(e => e.country === "US" || e.country === "")
      .map((e, idx) => {
        const dt = new Date(e.time);
        return {
          id: `cal-${dt.toISOString()}-${idx}`,
          eventName: e.event,
          country: e.country || "US",
          scheduledAt: Math.floor(dt.getTime() / 1000),
          impact: (e.impact === "3" ? "high" : e.impact === "2" ? "medium" : "low") as "low" | "medium" | "high",
          forecast: e.estimate || null,
          previous: e.prev || null,
          actual: e.actual || null,
          unit: e.unit || null,
        };
      });
  } catch (err) {
    console.error(describeFailure("calendar", err));
    return [];
  }
}

export const NEWS_CATEGORIES = ["general", "forex"];
export const NEWS_TICKERS = ["QQQ", "NVDA", "MSFT"];

type NewsFetchResult = { items: InsertNewsItem[]; error?: string };

function describeFailure(label: string, err: unknown): string {
  return `${label}: ${err instanceof Error ? err.message : String(err)}`;
}

type FinnhubArticle = {
  id: number; headline: string; summary: string; source: string;
  url: string; datetime: number;
};

async function fetchCategoryNews(category: string, apiKey: string, fetchImpl: typeof fetch): Promise<NewsFetchResult> {
  try {
    const url = `https://finnhub.io/api/v1/news?category=${category}&token=${apiKey}`;
    const resp = await fetchImpl(url);
    if (!resp.ok) return { items: [], error: `news ${category}: HTTP ${resp.status}` };
    const articles = await resp.json() as FinnhubArticle[];
    const items = articles.map(a => {
      const text = `${a.headline} ${a.summary || ""}`;
      return {
        id: `fn-${a.id}`,
        headline: a.headline,
        summary: a.summary || null,
        source: a.source,
        url: a.url,
        publishedAt: a.datetime,
        category: classifyCategory(text),
        impact: classifyImpact(text),
      };
    });
    return { items };
  } catch (err) {
    return { items: [], error: describeFailure(`news ${category}`, err) };
  }
}

async function fetchTickerNews(ticker: string, apiKey: string, fetchImpl: typeof fetch): Promise<NewsFetchResult> {
  const today = new Date().toISOString().split("T")[0];
  try {
    const url = `https://finnhub.io/api/v1/company-news?symbol=${ticker}&from=${today}&to=${today}&token=${apiKey}`;
    const resp = await fetchImpl(url);
    if (!resp.ok) return { items: [], error: `news ${ticker}: HTTP ${resp.status}` };
    const articles = await resp.json() as FinnhubArticle[];
    const items = articles.slice(0, 5).map(a => ({
      id: `fn-${ticker}-${a.id}`,
      headline: a.headline,
      summary: a.summary || null,
      source: a.source,
      url: a.url,
      publishedAt: a.datetime,
      category: "earnings",
      impact: classifyImpact(`${a.headline} ${a.summary || ""}`),
    }));
    return { items };
  } catch (err) {
    return { items: [], error: describeFailure(`news ${ticker}`, err) };
  }
}

export async function fetchFinnhubNews(apiKey: string, fetchImpl: typeof fetch = fetch): Promise<{ items: InsertNewsItem[]; errors: string[] }> {
  const results = await Promise.all([
    ...NEWS_CATEGORIES.map(c => fetchCategoryNews(c, apiKey, fetchImpl)),
    ...NEWS_TICKERS.map(t => fetchTickerNews(t, apiKey, fetchImpl)),
  ]);
  return {
    items: results.flatMap(r => r.items),
    errors: results.flatMap(r => (r.error ? [r.error] : [])),
  };
}

export function publicSettings(settings: AlertSettings) {
  const { finnhubApiKey, ...rest } = settings;
  return { ...rest, hasApiKey: !!finnhubApiKey };
}

export const SETTINGS_TOKEN_HEADER = "x-settings-token";

function digest(value: string): Buffer {
  return createHash("sha256").update(value).digest();
}

export function requireSettingsToken(req: Request, res: Response, next: NextFunction) {
  const expected = process.env.SETTINGS_WRITE_TOKEN;
  const supplied = req.get(SETTINGS_TOKEN_HEADER);
  if (!expected || !supplied || !timingSafeEqual(digest(expected), digest(supplied))) {
    return res.status(401).json({ ok: false, error: "Settings writes require a valid token." });
  }
  next();
}

export async function registerRoutes(httpServer: Server, app: Express) {
  app.get("/api/feed", async (req, res) => {
    const settings = await storage.getSettings();
    const limit = parseInt(req.query.limit as string) || 100;

    let news: InsertNewsItem[] = [];
    let errors: string[] = [];
    let calendar: InsertCalendarEvent[] = [];
    if (settings.finnhubApiKey) {
      const [newsResult, events] = await Promise.all([
        fetchFinnhubNews(settings.finnhubApiKey),
        fetchEconomicCalendar(settings.finnhubApiKey),
      ]);
      news = newsResult.items.sort((a, b) => b.publishedAt - a.publishedAt).slice(0, limit);
      errors = newsResult.errors;
      calendar = events.sort((a, b) => a.scheduledAt - b.scheduledAt);
    }

    res.set("Cache-Control", "public, s-maxage=60, stale-while-revalidate=300");
    res.json({
      generatedAt: new Date().toISOString(),
      count: news.length,
      hasApiKey: !!settings.finnhubApiKey,
      errors,
      news,
      calendar,
    });
  });

  app.get("/api/settings", async (req, res) => {
    res.json(publicSettings(await storage.getSettings()));
  });

  app.post("/api/settings", requireSettingsToken, async (req, res) => {
    const { finnhubApiKey, alertSound, alertHighOnly, keywords, pollingIntervalSeconds } = req.body;
    const updated = await storage.updateSettings({
      ...(finnhubApiKey !== undefined && { finnhubApiKey }),
      ...(alertSound !== undefined && { alertSound }),
      ...(alertHighOnly !== undefined && { alertHighOnly }),
      ...(keywords !== undefined && { keywords }),
      ...(pollingIntervalSeconds !== undefined && { pollingIntervalSeconds }),
    });
    res.json({ ok: true, settings: publicSettings(updated) });
  });

  app.get("/api/market-status", async (req, res) => {
    res.json(marketStatus(new Date()));
  });
}
