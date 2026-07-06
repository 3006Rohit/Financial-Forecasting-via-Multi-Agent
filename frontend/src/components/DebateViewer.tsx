import { useEffect } from 'react';
import { onAgentMessage, onDebateComplete, onStatusUpdate } from '../services/socket.ts';

interface Message {
  role: string;
  content: string;
}

interface Props {
  analysisId: string;
  messages: Message[];
  setMessages: React.Dispatch<React.SetStateAction<Message[]>>;
  onComplete: (verdict: { signal: string; confidence: number; reasoning: string }) => void;
  onStatusChange: (status: string) => void;
}

export default function DebateViewer({ analysisId, messages, setMessages, onComplete, onStatusChange }: Props) {
  useEffect(() => {
    const cleanupFns: (() => void)[] = [];

    cleanupFns.push(
      onAgentMessage((data) => {
        setMessages((prev) => [...prev, { role: data.role, content: data.content }]);
      })
    );

    cleanupFns.push(
      onDebateComplete((data) => {
        onComplete(data);
      })
    );

    cleanupFns.push(
      onStatusUpdate((data) => {
        if (data.status === 'failed') {
          onStatusChange('error');
        }
      })
    );

    return () => {
      cleanupFns.forEach((fn) => fn());
    };
  }, [analysisId, setMessages, onComplete, onStatusChange]);

  const roleColors: Record<string, string> = {
    bullish: '#e6ffe6',
    bearish: '#ffe6e6',
    neutral: '#f0f0f0',
    moderator: '#fff9e6',
  };

  const roleBorderColors: Record<string, string> = {
    bullish: 'green',
    bearish: 'red',
    neutral: 'gray',
    moderator: 'orange',
  };

  return (
    <div style={{ margin: '1rem 0' }}>
      <h2>Live Debate</h2>
      {messages.length === 0 && <p style={{ color: '#888' }}>Waiting for agents to speak...</p>}
      {messages.map((msg, idx) => (
        <div
          key={idx}
          style={{
            backgroundColor: roleColors[msg.role] || '#f9f9f9',
            borderLeft: `4px solid ${roleBorderColors[msg.role] || 'gray'}`,
            padding: '0.75rem',
            margin: '0.5rem 0',
            borderRadius: '4px',
          }}
        >
          <strong style={{ textTransform: 'capitalize' }}>{msg.role}</strong>
          <p style={{ whiteSpace: 'pre-wrap', margin: '0.25rem 0 0', lineHeight: '1.5' }}>{msg.content}</p>
        </div>
      ))}
    </div>
  );
}
