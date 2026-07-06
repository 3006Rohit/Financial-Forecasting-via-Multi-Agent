import { cachedFetch } from './apiClient.js';
import type { BriefingData } from './dataService.js';

const FINNHUB_KEY = process.env.FINNHUB_API_KEY || '';

function assertApiKey(name: string, value: string) {
    if (!value) {
        throw new Error(`${name} is not configured`);
    }
}

// ----- Fundamentals via Binance -----
async function fetchFundamentals(ticker: string) {
    const url = `https://api.binance.com/api/v3/ticker/24hr?symbol=${ticker}`;
    const data = await cachedFetch(url, `fundamentals:${ticker}`, 600); // cache 10 min

    if (!data || data.code) {
        throw new Error(`No fundamental data for ${ticker} from Binance`);
    }

    return {
        pe_ratio: 0,
        revenue_growth_yoy: `${data.priceChangePercent}% (24h)`,
        debt_to_equity: 0,
        free_cash_flow: `Vol: ${data.volume}`,
        summary: `Last Price: ${data.lastPrice}, High: ${data.highPrice}, Low: ${data.lowPrice}, 24h Vol: ${data.quoteVolume}`,
    };
}

// ----- Technicals via Binance (compute SMA/RSI/MACD) -----
async function fetchTechnicals(ticker: string) {
    // Get daily klines
    const url = `https://api.binance.com/api/v3/klines?symbol=${ticker}&interval=1d&limit=64`;
    const klines = await cachedFetch(url, `price:${ticker}`, 300); // 5 min cache

    if (!Array.isArray(klines) || klines.length === 0) {
        throw new Error(`No price data for ${ticker} from Binance`);
    }

    const closes = klines.map((k: any) => parseFloat(k[4]));
    const highs = klines.map((k: any) => parseFloat(k[2]));
    const lows = klines.map((k: any) => parseFloat(k[3]));
    const currentPrice = closes[closes.length - 1];

    // Compute 50-day SMA
    const recent50 = closes.slice(-50);
    const sma50 = recent50.length > 0 ? recent50.reduce((a: number, b: number) => a + b, 0) / recent50.length : currentPrice;

    // Compute RSI 14
    let rsi = 50;
    if (closes.length >= 15) {
        let gains = 0;
        let losses = 0;
        for (let i = closes.length - 14; i < closes.length; i++) {
            const diff = closes[i] - closes[i - 1];
            if (diff > 0) gains += diff;
            else losses -= diff;
        }
        const avgGain = gains / 14;
        const avgLoss = losses / 14;
        if (avgLoss === 0) {
            rsi = 100;
        } else {
            const rs = avgGain / avgLoss;
            rsi = 100 - (100 / (1 + rs));
        }
    }

    // MACD (12, 26, 9)
    let macdResult = 'neutral';
    if (closes.length >= 35) {
        const ema12 = calculateEMA(closes, 12);
        const ema26 = calculateEMA(closes, 26);
        const macdLine = ema12.map((v, i) => v - ema26[i + (ema26.length - ema12.length)]);
        const signalLine = calculateEMA(macdLine, 9);
        const currentMacd = macdLine[macdLine.length - 1];
        const currentSignal = signalLine[signalLine.length - 1];
        if (currentMacd > currentSignal) macdResult = 'bullish crossover';
        else if (currentMacd < currentSignal) macdResult = 'bearish crossover';
    }

    const recentHighs50 = highs.slice(-50);
    const recentLows50 = lows.slice(-50);
    const resistance = recentHighs50.length > 0 ? Math.max(...recentHighs50) : currentPrice;
    const support = recentLows50.length > 0 ? Math.min(...recentLows50) : currentPrice;

    return {
        price: currentPrice,
        sma_50: sma50,
        rsi_14: rsi,
        macd: macdResult,
        support_resistance: `Support $${support.toFixed(2)}, Resistance $${resistance.toFixed(2)}`,
    };
}

function calculateEMA(data: number[], period: number): number[] {
    const k = 2 / (period + 1);
    let emaArray = [data[0]];
    for (let i = 1; i < data.length; i++) {
        emaArray.push(data[i] * k + emaArray[i - 1] * (1 - k));
    }
    return emaArray;
}

// ----- Sentiment via Alternative.me -----
async function fetchSentiment(ticker: string) {
    let headlines: string[] = [];
    let socialVolume = 'high'; // Crypto is generally high volume
    let aggregateSentiment = 'neutral';
    let newsSentimentScore = 0.5;

    try {
        // Alternative.me Crypto Fear & Greed Index
        const fngUrl = `https://api.alternative.me/fng/?limit=1`;
        const fngData = await cachedFetch(fngUrl, `fng:global`, 3600); // 1 hour cache
        
        if (fngData && fngData.data && fngData.data.length > 0) {
            const fngValue = parseInt(fngData.data[0].value, 10);
            newsSentimentScore = fngValue / 100; // Normalize 0-100 to 0-1
            
            if (fngValue > 55) {
                aggregateSentiment = 'positive';
            } else if (fngValue < 45) {
                aggregateSentiment = 'negative';
            } else {
                aggregateSentiment = 'neutral';
            }
            
            headlines.push(`Global Crypto Sentiment is currently ${fngData.data[0].value_classification} (Score: ${fngValue}/100)`);
        }
    } catch (e) {
        console.warn(`Fear & Greed Index fetch failed, continuing with default score.`);
    }
    
    headlines.push(`${ticker} continues to see active trading volume on Binance.`);

    return {
        news_score: newsSentimentScore,
        social_volume: socialVolume,
        recent_headlines: headlines,
        aggregate_sentiment: aggregateSentiment,
    };
}

// Public function to get all data
export async function getFullBriefing(ticker: string): Promise<BriefingData> {
    const [fundamentals, technicals, sentiment] = await Promise.all([
        fetchFundamentals(ticker),
        fetchTechnicals(ticker),
        fetchSentiment(ticker),
    ]);

    return {
        ticker: ticker.toUpperCase(),
        fundamentals,
        technicals,
        sentiment,
    };
}