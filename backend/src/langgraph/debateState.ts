import { Annotation } from '@langchain/langgraph';

export const DebateStateAnnotation = Annotation.Root({
    ticker: Annotation<string>(),
    briefing: Annotation<string>(),
    messages: Annotation<Array<{ role: string; content: string }>>({
        reducer: (current, update) => current.concat(update),
        default: () => [],
    }),
    round: Annotation<number>(),
    maxRounds: Annotation<number>(),
    // These are set by the synthesis judge
    signal: Annotation<'BUY' | 'SELL' | 'HOLD' | null>(),
    confidence: Annotation<number>(),
    reasoning: Annotation<string>(),
});

export type DebateState = typeof DebateStateAnnotation.State;