import { type AlertSettings, type InsertAlertSettings } from "@shared/schema";

export interface IStorage {
  getSettings(): Promise<AlertSettings>;
  updateSettings(settings: Partial<InsertAlertSettings>): Promise<AlertSettings>;
}

export class MemStorage implements IStorage {
  private settings: AlertSettings = {
    id: "default",
    finnhubApiKey: "",
    alertSound: true,
    alertHighOnly: false,
    keywords: ["fed", "fomc", "cpi", "inflation", "jobs", "gdp", "tariff", "nvidia", "microsoft", "apple", "nasdaq", "tech", "rate hike", "interest rate"],
    pollingIntervalSeconds: 15,
  };

  async getSettings(): Promise<AlertSettings> {
    const envKey = process.env.FINNHUB_API_KEY;
    const effectiveKey =
      this.settings.finnhubApiKey || (envKey ? envKey.trim() : "") || "";
    return { ...this.settings, finnhubApiKey: effectiveKey };
  }

  async updateSettings(partial: Partial<InsertAlertSettings>): Promise<AlertSettings> {
    this.settings = { ...this.settings, ...partial, id: "default" };
    return this.settings;
  }
}

export const storage = new MemStorage();
