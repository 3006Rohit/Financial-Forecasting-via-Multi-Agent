import { useState, type FormEvent } from 'react';

interface Props {
  onSubmit: (ticker: string) => void;
  disabled: boolean;
}

export default function StockInput({ onSubmit, disabled }: Props) {
  const [ticker, setTicker] = useState('');

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (ticker.trim()) {
      onSubmit(ticker.trim().toUpperCase());
      setTicker('');
    }
  };

  return (
    <form onSubmit={handleSubmit} style={{ margin: '1rem 0' }}>
      <input
        type="text"
        value={ticker}
        onChange={(e) => setTicker(e.target.value)}
        placeholder="Enter stock ticker (e.g., AAPL)"
        disabled={disabled}
        style={{ padding: '0.5rem', fontSize: '1rem', marginRight: '0.5rem' }}
      />
      <button type="submit" disabled={disabled || !ticker.trim()}>
        Analyze
      </button>
    </form>
  );
}
