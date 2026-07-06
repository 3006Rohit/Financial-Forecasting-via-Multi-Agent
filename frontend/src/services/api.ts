import axios from 'axios';

export interface AnalysisResponse {
  jobId: string;
  analysisId: string;
  status: string;
}

export async function startAnalysis(ticker: string): Promise<AnalysisResponse> {
  const response = await axios.post('/api/analyze', { ticker });
  return response.data;
}

export async function getAnalysis(analysisId: string) {
  const response = await axios.get(`/api/analysis/${analysisId}`);
  return response.data;
}
