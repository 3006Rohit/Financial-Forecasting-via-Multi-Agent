import mongoose, { Schema, Document } from 'mongoose';

export interface IMessage {
  role: string;        // 'bullish' | 'bearish' | 'neutral' | 'moderator'
  content: string;
}

export interface IAnalysis extends Document {
  ticker: string;
  signal: 'BUY' | 'SELL' | 'HOLD';
  confidence: number;
  reasoning: string;
  debateLog: IMessage[];
  briefing: string;    // JSON string of the data used
  status: 'pending' | 'running' | 'completed' | 'failed';
  jobId?: string;
  createdAt: Date;
  updatedAt: Date;
}

const messageSchema = new Schema<IMessage>({
  role: { type: String, required: true },
  content: { type: String, required: true },
}, { _id: false });

const analysisSchema = new Schema<IAnalysis>({
  ticker: { type: String, required: true, index: true },
  signal: { type: String, enum: ['BUY', 'SELL', 'HOLD'] },
  confidence: { type: Number, min: 0, max: 1 },
  reasoning: { type: String },
  debateLog: [messageSchema],
  briefing: { type: String },
  status: { type: String, enum: ['pending', 'running', 'completed', 'failed'], default: 'pending' },
  jobId: { type: String },
}, { timestamps: true });

export default mongoose.model<IAnalysis>('Analysis', analysisSchema);