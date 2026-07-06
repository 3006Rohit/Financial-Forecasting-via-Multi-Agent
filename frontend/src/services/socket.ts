import { io, Socket } from 'socket.io-client';

let socket: Socket;

export function connectSocket(): Socket {
  if (!socket) {
    // Connect directly to the backend — do NOT use Vite's ws proxy for Socket.IO.
    // The proxy causes ECONNRESET/ECONNREFUSED noise every time nodemon restarts.
    socket = io('http://localhost:4000', {
      transports: ['websocket', 'polling'],
      autoConnect: true,
    });

    socket.on('connect', () => {
      console.log('🔌 Socket connected:', socket.id);
    });

    socket.on('disconnect', () => {
      console.log('Socket disconnected');
    });

    socket.on('connect_error', (err) => {
      console.error('Socket connection error:', err.message);
    });
  }
  return socket;
}

export function joinAnalysisRoom(analysisId: string) {
  const s = connectSocket();
  s.emit('join_analysis', analysisId);
}

export function onAgentMessage(callback: (data: { role: string; content: string }) => void) {
  const s = connectSocket();
  s.on('agent_message', callback);
  return () => { s.off('agent_message', callback); };
}

export function onDebateComplete(callback: (data: { signal: string; confidence: number; reasoning: string }) => void) {
  const s = connectSocket();
  s.on('debate_complete', callback);
  return () => { s.off('debate_complete', callback); };
}

export function onStatusUpdate(callback: (data: { status: string }) => void) {
  const s = connectSocket();
  s.on('status', callback);
  return () => { s.off('status', callback); };
}
