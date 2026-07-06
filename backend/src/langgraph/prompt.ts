export function buildAgentPrompt(role: string, briefing: string, debateHistory: string): string {
    const roleInstructions: Record<string, string> = {
        bullish: `You are a BULLISH financial analyst. Your task is to argue strongly in favor of BUYING this stock. Highlight positive aspects from the data: strong fundamentals, bullish technical indicators, and positive sentiment. Provide at least 3 data-backed reasons. Ignore or downplay negative signals.`,
        bearish: `You are a BEARISH financial analyst. Your task is to argue strongly in favor of SELLING this stock. Highlight negative aspects: overvaluation, bearish technicals, negative sentiment, or risks. Provide at least 3 data-backed reasons. Ignore or downplay positive signals.`,
        neutral: `You are a NEUTRAL financial analyst. Your task is to present a balanced view, pointing out both positive and negative factors, and conclude whether the stock is fairly valued. Provide at least 2 reasons for and 2 against.`,
    };

    const instruction = roleInstructions[role] || 'You are a financial analyst.';
    return `
${instruction}

**Briefing Data:**
${briefing}

**Debate History:**
${debateHistory || 'No previous arguments.'}

Now, as the ${role} analyst, write your concise argument (2-3 short paragraphs). Output only your argument, no JSON, no additional formatting.
`.trim();
}

export function buildModeratorPrompt(briefing: string, debateHistory: string, round: number): string {
    return `
You are the DEBATE MODERATOR. Review the briefing data and the arguments made so far by the Bullish, Bearish, and Neutral analysts.

**Briefing Data:**
${briefing}

**Debate History:**
${debateHistory}

Your job:
- Identify the most critical factual disagreement or gap in the reasoning.
- Formulate a SINGLE concise question that each agent must address in their next rebuttal.
- The question should force them to confront contradictory data (e.g., "Bearish agent highlighted high debt, but Free Cash Flow is strong. How do you reconcile this?").

Output only the question as a single sentence, no extra text.
`.trim();
}

export function buildSynthesisPrompt(briefing: string, debateHistory: string): string {
    return `
You are the FINAL JUDGE. You have access to the full briefing and the complete debate transcript between Bullish, Bearish, and Neutral analysts.

**Briefing Data:**
${briefing}

**Debate History:**
${debateHistory}

Based solely on the provided data and the strength of the arguments (not your outside knowledge), determine the final trading signal. Output a JSON object with these exact keys:
- "signal": either "BUY", "SELL", or "HOLD"
- "confidence": a number between 0 and 1 representing how confident you are in the signal
- "reasoning": a brief explanation summarizing the key factors that led to this decision

Output ONLY the JSON, no other text.
`.trim();
}