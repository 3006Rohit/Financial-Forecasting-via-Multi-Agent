import { StateGraph, END, START } from '@langchain/langgraph';
import { DebateStateAnnotation } from './debateState.js';
import {
    fetchBriefingNode,
    bullishAgentNode,
    bearishAgentNode,
    neutralAgentNode,
    moderatorNode,
    synthesisJudgeNode,
} from './nodes.js';

/**
 * After the moderator speaks and increments the round counter:
 * - If more rounds remain → loop back to bullish (agents respond sequentially again)
 * - If we've hit maxRounds → proceed to final synthesis judge
 */
function shouldContinue(state: typeof DebateStateAnnotation.State): 'bullish' | 'synthesis' {
    if (state.round >= state.maxRounds) {
        return 'synthesis';
    }
    return 'bullish';
}

// ── Graph ──────────────────────────────────────────────────────────────────

const builder = new StateGraph(DebateStateAnnotation)
    .addNode('fetchBriefing', fetchBriefingNode)
    .addNode('bullish', bullishAgentNode)
    .addNode('bearish', bearishAgentNode)
    .addNode('neutral', neutralAgentNode)
    .addNode('moderator', moderatorNode)
    .addNode('synthesis', synthesisJudgeNode);

// Entry point
builder.addEdge(START, 'fetchBriefing');

// Sequential debate round: fetch → bullish → bearish → neutral → moderator
// (Sequential avoids the parallel fan-in bug where only bullish gets re-triggered in loops)
builder.addEdge('fetchBriefing', 'bullish');
builder.addEdge('bullish', 'bearish');
builder.addEdge('bearish', 'neutral');
builder.addEdge('neutral', 'moderator');

// After moderator: loop back to bullish for another round, or end with synthesis
// No mapping needed — shouldContinue returns the node name directly
builder.addConditionalEdges('moderator', shouldContinue);

builder.addEdge('synthesis', END);

export const debateGraph = builder.compile();