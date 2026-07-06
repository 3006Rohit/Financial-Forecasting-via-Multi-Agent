import { Router, Request, Response } from 'express';
import Analysis from '../models/Analysis.js';
import { debateGraph } from '../langgraph/graph.js';
import { DebateStateAnnotation } from '../langgraph/debateState.js';

const router = Router();

async function runRealAnalysis(analysisId: string, ticker: string) {
  try {
    await Analysis.findByIdAndUpdate(analysisId, { status: 'running' });

    const result = await debateGraph.invoke({
      ticker,
      briefing: '',
      messages: [],
      round: 0,
      maxRounds: 1,
      signal: null,
      confidence: 0,
      reasoning: '',
    } satisfies typeof DebateStateAnnotation.State);

    await Analysis.findByIdAndUpdate(analysisId, {
      status: 'completed',
      signal: result.signal,
      confidence: result.confidence,
      reasoning: result.reasoning,
      debateLog: result.messages ?? [],
      briefing: result.briefing ?? '',
    });
  } catch (error) {
    console.error('Real analysis failed:', error);
    await Analysis.findByIdAndUpdate(analysisId, { status: 'failed' });
  }
}

// POST /api/analyze
router.post('/analyze', async (req: Request, res: Response) => {
  try {
    const { ticker } = req.body;
    if (!ticker || typeof ticker !== 'string') {
      res.status(400).json({ error: 'Ticker symbol is required' });
      return;
    }

    const tickerUpper = ticker.toUpperCase();

    // Create a pending analysis record
    const analysis = new Analysis({
      ticker: tickerUpper,
      status: 'pending',
    });
    await analysis.save();

    // Process the analysis with the real graph in the background.
    analysis.jobId = analysis._id.toString();
    await analysis.save();

    void runRealAnalysis(analysis._id.toString(), tickerUpper);

    res.json({
      jobId: analysis.jobId,
      analysisId: analysis._id,
      status: 'pending',
    });
  } catch (error) {
    console.error('Error creating analysis job:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// GET /api/analysis/:id – to fetch status and result
router.get('/analysis/:id', async (req: Request, res: Response) => {
  try {
    const analysis = await Analysis.findById(req.params.id);
    if (!analysis) {
      res.status(404).json({ error: 'Analysis not found' });
      return;
    }
    res.json(analysis);
  } catch (error) {
    console.error('Error fetching analysis:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

export default router;