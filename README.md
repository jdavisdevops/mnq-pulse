# MNQ Pulse

A dashboard for people who trade Nasdaq futures (MNQ). It puts market news in one place and marks what's likely to move the price.

Live: https://mnq-pulse.vercel.app

## What it does

- Pulls general, forex, QQQ, NVDA and MSFT news from Finnhub.
- Tags each story low, medium, high or critical. This is keyword matching, not a model.
- Shows whether the market is in regular, pre-market or overnight hours.
- Serves the same feed as JSON at `/api/feed`.

The code also reads Finnhub's economic calendar. It returns no events on the live site right now.

## How it's built

React and TypeScript in front, Express behind, hosted on Vercel. No database. The API key stays on the server and is never returned. Built with AI coding tools.

## Run it

    npm ci
    FINNHUB_API_KEY=your_key npm run dev

`npm test` runs the server tests and a full build. This is a news reader, not trading advice.
