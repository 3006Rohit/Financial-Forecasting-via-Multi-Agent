interface Verdict {
  signal: string;
  confidence: number;
  reasoning: string;
}

export default function FinalVerdict({ verdict }: { verdict: Verdict }) {
  const signalColor = verdict.signal === 'BUY' ? 'green' : verdict.signal === 'SELL' ? 'red' : 'gray';

  return (
    <div style={{ border: '2px solid #ccc', padding: '1rem', marginTop: '1rem', borderRadius: '6px' }}>
      <h2>Final Verdict</h2>
      <p>
        Signal:{' '}
        <span style={{ color: signalColor, fontWeight: 'bold', fontSize: '1.5rem' }}>
          {verdict.signal}
        </span>
      </p>
      <p>Confidence: {(verdict.confidence * 100).toFixed(0)}%</p>
      <p><strong>Reasoning:</strong> {verdict.reasoning}</p>
    </div>
  );
}
