import Groq from 'groq-sdk';

type ChatResponse = {
  content: string;
};

class GroqLLM {
  private readonly client: Groq;
  private readonly model: string;
  private readonly temperature: number;

  constructor() {
    this.client = new Groq({ apiKey: process.env.GROQ_API_KEY });
    this.model = process.env.GROQ_MODEL || 'llama-3.1-8b-instant';
    this.temperature = 0.3;
  }

  async invoke(prompt: string): Promise<ChatResponse> {
    if (!process.env.GROQ_API_KEY) {
      throw new Error('GROQ_API_KEY is not set');
    }

    const completion = await this.client.chat.completions.create({
      model: this.model,
      temperature: this.temperature,
      messages: [{ role: 'user', content: prompt }],
    });

    const content = completion.choices[0]?.message?.content;
    return { content: typeof content === 'string' ? content : '' };
  }
}

// Groq offers a free developer API key and fast hosted open models.
// The debate workflow only needs a simple invoke(prompt) interface.
export const llm = new GroqLLM();
