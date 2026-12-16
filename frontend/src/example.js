const bull = { score: 78, confidence: 74, reasoning: 'Recurring services revenue and a large installed base could support steady cash flow.' }
const bear = { score: 34, confidence: 65, reasoning: 'A premium valuation leaves the stock sensitive to weaker hardware demand or margin compression.' }
const neutral = { score: 58, confidence: 70, reasoning: 'The business has durable strengths, but the entry price matters. Watch the next earnings report for confirmation.' }

export const example = {
  ticker: 'AAPL',
  market_data: { company_name: 'Apple Inc.', current_price: 213.42, currency: 'USD', price_change_pct: 1.26, exchange: 'NASDAQ' },
  technical_score: 64,
  technical_overall: 'BULLISH',
  final_decision: {
    investment_signal: 'BUY', overall_score: 69.2, overall_confidence: 69.6,
    risk_label: 'MODERATE', bull_score: bull.score, bear_score: bear.score,
    neutral_score: neutral.score, debate_rounds_completed: 1,
    short_explanation: 'The bullish case rests on services growth and durable cash flow. A premium valuation and exposure to hardware demand temper the outlook.',
    key_catalysts: ['Growing services revenue', 'Strong operating cash flow'],
    key_risks: ['Premium valuation', 'Exposure to hardware demand'],
  },
  full_transcript: [{ round: 1, bull, bear, neutral }],
}
