import { DebateStateAnnotation } from './debateState.js';
import { fetchBriefing, briefingToText } from '../services/dataService.js';
import { llm } from './llm.js';
import { buildAgentPrompt, buildModeratorPrompt, buildSynthesisPrompt } from './prompt.js';
function extractTextContent(value: unknown): string {
    if (typeof value === 'object' && value !== null && 'content' in value) {
        const content = (value as { content?: unknown }).content;

        if (typeof content === 'string') {
            return content;
        }

        if (Array.isArray(content)) {
            return content
                .map((part) => (typeof part === 'string' ? part : JSON.stringify(part)))
                .join('');
        }

        if (content !== undefined && content !== null) {
            return String(content);
        }
    }

    throw new Error('LLM returned an empty response');
}

// Node 1: Fetch data and store text briefing
export async function fetchBriefingNode(state: typeof DebateStateAnnotation.State): Promise<Partial<typeof DebateStateAnnotation.State>> {
    const briefingData = await fetchBriefing(state.ticker);
    const briefingText = briefingToText(briefingData);
    return { briefing: briefingText };
}

// Helper to create a generic agent node
function createAgentNode(role: 'bullish' | 'bearish' | 'neutral') {
    return async (state: typeof DebateStateAnnotation.State): Promise<Partial<typeof DebateStateAnnotation.State>> => {
        // Build history string from previous messages
        const history = state.messages
            .map((m) => `[${m.role.toUpperCase()}]: ${m.content}`)
            .join('\n\n');

        const prompt = buildAgentPrompt(role, state.briefing, history);
        const response = await llm.invoke(prompt);
        const content = extractTextContent(response).trim();

        if (!content) {
            throw new Error(`Empty ${role} agent response`);
        }

        const newMessage = { role, content };
        return {
            messages: [newMessage], // will be concatenated by reducer
        };
    };
}

export const bullishAgentNode = createAgentNode('bullish');
export const bearishAgentNode = createAgentNode('bearish');
export const neutralAgentNode = createAgentNode('neutral');

// Moderator node: runs after all three agents have spoken in a round
export async function moderatorNode(state: typeof DebateStateAnnotation.State): Promise<Partial<typeof DebateStateAnnotation.State>> {
    const history = state.messages
        .map((m) => `[${m.role.toUpperCase()}]: ${m.content}`)
        .join('\n\n');

    const prompt = buildModeratorPrompt(state.briefing, history, state.round);
    const response = await llm.invoke(prompt);
    const question = extractTextContent(response).trim();

    if (!question) {
        throw new Error('Empty moderator response');
    }

    const newMessage = { role: 'moderator', content: question };
    return {
        messages: [newMessage],
        round: state.round + 1, // increment round after moderator speaks
    };
}

// Synthesis judge node: final decision
export async function synthesisJudgeNode(state: typeof DebateStateAnnotation.State): Promise<Partial<typeof DebateStateAnnotation.State>> {
    const history = state.messages
        .map((m) => `[${m.role.toUpperCase()}]: ${m.content}`)
        .join('\n\n');

    const prompt = buildSynthesisPrompt(state.briefing, history);
    const response = await llm.invoke(prompt);
    const text = extractTextContent(response).trim();

    if (!text) {
        throw new Error('Empty synthesis response');
    }

    // Parse the expected JSON
    let result: { signal: 'BUY' | 'SELL' | 'HOLD'; confidence: number; reasoning: string };
    try {
        // Remove potential markdown code fences
        const cleanText = text.replace(/```json|```/g, '').trim();
        result = JSON.parse(cleanText);
    } catch (err) {
        console.error('Failed to parse synthesis JSON:', text);
        throw new Error('Failed to parse synthesis JSON');
    }

    return {
        signal: result.signal,
        confidence: result.confidence,
        reasoning: result.reasoning,
    };
}