import 'dotenv/config'; // ← MUST be first: env vars loaded before any module reads process.env
import express from 'express';
import cors from 'cors';
import mongoose from 'mongoose';
import { createServer } from 'http';
import { initializeSocket } from './config/socket.js';
import analysisRoutes from './routes/analysis.js';


const app = express();
const PORT = process.env.PORT || 4000;

// Middleware
app.use(cors());
app.use(express.json());

app.get('/api/health', (req, res) => {
    res.json({ status: 'ok', timestamp: new Date().toISOString() });
});

// Routes
app.use('/api', analysisRoutes);

// MongoDB
const MONGO_URI = process.env.MONGODB_URI || 'mongodb://localhost:27017/trading_debate';
mongoose
    .connect(MONGO_URI)
    .then(() => console.log('✅ MongoDB connected'))
    .catch((err) => {
        console.error('❌ MongoDB connection error:', err);
        process.exit(1);
    });

// Create HTTP server
const httpServer = createServer(app);
initializeSocket(httpServer);

httpServer.listen(PORT, () => {
    console.log(`🚀 Server running on http://localhost:${PORT}`);
});