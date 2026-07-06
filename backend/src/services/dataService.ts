import { getFullBriefing } from './dataFetchers.js';

export interface BriefingData {
    ticker: string;
    fundamentals: {
        pe_ratio: number;
        revenue_growth_yoy: string;
        debt_to_equity: number;
        free_cash_flow: string;
        summary: string;
    };
    technicals: {
        price: number;
        sma_50: number;
        rsi_14: number;
        macd: string;
        support_resistance: string;
    };
    sentiment: {
        news_score: number;
        social_volume: string;
        recent_headlines: string[];
        aggregate_sentiment: string;
    };
}

export async function fetchBriefing(ticker: string): Promise<BriefingData> {
    // Call the real data pipeline
    return getFullBriefing(ticker);
}

export function briefingToText(briefing: BriefingData): string {
    return `
TICKER: ${briefing.ticker}
FUNDAMENTALS:
- P/E Ratio: ${briefing.fundamentals.pe_ratio}
- Revenue Growth YoY: ${briefing.fundamentals.revenue_growth_yoy}
- Debt to Equity: ${briefing.fundamentals.debt_to_equity}
- Free Cash Flow: ${briefing.fundamentals.free_cash_flow}
- Summary: ${briefing.fundamentals.summary}

TECHNICALS:
- Price: $${briefing.technicals.price}
- 50-day SMA: $${briefing.technicals.sma_50}
- RSI (14): ${briefing.technicals.rsi_14}
- MACD: ${briefing.technicals.macd}
- Support/Resistance: ${briefing.technicals.support_resistance}

SENTIMENT:
- News Sentiment Score (0-1): ${briefing.sentiment.news_score}
- Social Media Volume: ${briefing.sentiment.social_volume}
- Recent Headlines: ${briefing.sentiment.recent_headlines.join('; ')}
- Aggregate Sentiment: ${briefing.sentiment.aggregate_sentiment}
`.trim();
}