# Multi-Agent Debate System

A real-time, AI-driven multi-agent debate platform for analyzing cryptocurrency trading strategies. It leverages LangChain and LangGraph to coordinate different AI personas (e.g., Bullish, Bearish, Technical Analyst) to debate the future price action of crypto assets.

## Features

- **Multi-Agent Architecture**: Multiple LLM personas debate trading perspectives using LangChain and LangGraph.
- **Real-Time Crypto Data Pipelines**: 
  - Retrieves live crypto market data (klines, 24h stats) directly from the public **Binance API**.
  - Analyzes overall market sentiment using the **Alternative.me Crypto Fear & Greed Index**.
- **Live Communication**: WebSocket-driven real-time debate streams using Socket.io.
- **Modern UI**: React and TailwindCSS powered frontend.
- **Database**: MongoDB integration for caching and storing historical debate analyses.

## Tech Stack

### Backend
- **Node.js** with Express
- **TypeScript**
- **LangChain & LangGraph** for orchestrating the LLMs
- **Groq API (LLaMA 3.1)** for high-speed, cost-effective LLM inference
- **Socket.io** for real-time WebSocket communication
- **MongoDB & Mongoose** for data persistence

### Frontend
- **React** (Vite)
- **TypeScript**
- **TailwindCSS** for styling

## Getting Started

### Prerequisites
- Node.js (v20+)
- MongoDB connection string
- Groq API Key

### Installation

1. Install dependencies for the backend:
   ```bash
   cd backend
   npm install
   ```
2. Install dependencies for the frontend:
   ```bash
   cd frontend
   npm install
   ```

### Configuration

Create a `.env` file in the `backend/` directory:

```env
PORT=4000
MONGODB_URI=your_mongodb_connection_string
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.1-8b-instant
```

*(Note: API keys for Binance and Alternative.me are not required as public endpoints are used!)*

### Running the Application

1. **Start the backend server:**
   ```bash
   cd backend
   npm run dev
   ```
2. **Start the frontend development server:**
   ```bash
   cd frontend
   npm run dev
   ```

The application will be accessible via `http://localhost:5173` (or the port Vite provides), and the backend server runs on `http://localhost:4000`.

## Usage

1. Open the frontend in your browser.
2. Enter a cryptocurrency ticker pair (e.g., `BTCUSDT`, `ETHUSDT`).
3. The backend fetches live data from Binance and sentiment scores from the Fear & Greed index.
4. The LangGraph orchestration triggers the multi-agent debate.
5. Watch the real-time websocket stream as the AI agents debate their bull/bear thesis.
