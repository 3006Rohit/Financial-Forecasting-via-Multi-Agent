interface Props {
  status: string;
}

export default function StatusBar({ status }: Props) {
  const statusText: Record<string, string> = {
    idle: 'Enter a ticker to start.',
    pending: '⏳ Creating analysis job...',
    running: '🧠 Debate in progress...',
    completed: '✅ Debate complete.',
    error: '❌ An error occurred.',
  };

  return (
    <div style={{ margin: '0.5rem 0', fontWeight: 'bold' }}>
      {statusText[status] || status}
    </div>
  );
}
