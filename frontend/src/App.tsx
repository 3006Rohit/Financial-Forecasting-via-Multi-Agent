import { useEffect, useState } from 'react';
import StockInput from './components/StockInput.tsx';
import DebateViewer from './components/DebateViewer.tsx';
import FinalVerdict from './components/FinalVerdict.tsx';
import StatusBar from './components/StatusBar.tsx';
import { getAnalysis, startAnalysis } from './services/api.ts';
import { joinAnalysisRoom } from './services/socket.ts';
import './App.css';

interface Message {
  role: string;
  content: string;
}

function App() {
  const [analysisId, setAnalysisId] = useState<string | null>(null);
  const [status, setStatus] = useState<string>('idle');
  const [messages, setMessages] = useState<Message[]>([]);
  const [verdict, setVerdict] = useState<{ signal: string; confidence: number; reasoning: string } | null>(null);

  useEffect(() => {
    if (!analysisId || status !== 'running') {
      return;
    }

    let cancelled = false;

    const pollAnalysis = async () => {
      try {
        const analysis = await getAnalysis(analysisId);

        if (cancelled) {
          return;
        }

        if (Array.isArray(analysis.debateLog) && analysis.debateLog.length > 0) {
          setMessages(analysis.debateLog);
        }

        if (analysis.status === 'completed' && analysis.signal) {
          setVerdict({
            signal: analysis.signal,
            confidence: analysis.confidence ?? 0.5,
            reasoning: analysis.reasoning ?? 'Analysis completed.',
          });
          setStatus('completed');
          return;
        }

        if (analysis.status === 'failed') {
          setStatus('error');
        }
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to poll analysis:', error);
        }
      }
    };

    void pollAnalysis();
    const intervalId = window.setInterval(pollAnalysis, 2000);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [analysisId, status]);

  const handleSubmit = async (ticker: string) => {
    // Reset all state before each new submission
    setAnalysisId(null);
    setStatus('pending');
    setMessages([]);
    setVerdict(null);
    try {
      const { analysisId } = await startAnalysis(ticker);
      setAnalysisId(analysisId);
      setStatus('running');
      joinAnalysisRoom(analysisId);
    } catch (error) {
      console.error('Failed to start analysis:', error);
      setStatus('error');
    }
  };

  return (
    <div style={{ maxWidth: '800px', margin: '0 auto', padding: '2rem' }}>
      <h1>🧠 AI Trading Debate</h1>
      <StockInput onSubmit={handleSubmit} disabled={status === 'running' || status === 'pending'} />
      <StatusBar status={status} />
      {analysisId && (
        <DebateViewer
          analysisId={analysisId}
          messages={messages}
          setMessages={setMessages}
          onComplete={(v) => {
            setVerdict(v);
            setStatus('completed');
          }}
          onStatusChange={setStatus}
        />
      )}
      {verdict && <FinalVerdict verdict={verdict} />}
    </div>
  );
}

export default App;
