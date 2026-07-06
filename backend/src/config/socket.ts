import { Server as HttpServer } from 'http';
import { Server as SocketIOServer } from 'socket.io';

let io: SocketIOServer;

export function initializeSocket(httpServer: HttpServer) {
    io = new SocketIOServer(httpServer, {
        cors: {
            origin: '*', // In production, restrict to your frontend URL
        },
    });

    io.on('connection', (socket) => {
        console.log('🔌 Client connected:', socket.id);

        // Client joins a room for a specific analysis
        socket.on('join_analysis', (analysisId: string) => {
            socket.join(analysisId);
            console.log(`Client ${socket.id} joined room ${analysisId}`);
        });

        socket.on('disconnect', () => {
            console.log('Client disconnected:', socket.id);
        });
    });

    return io;
}

export function getIO(): SocketIOServer {
    if (!io) throw new Error('Socket.io not initialized');
    return io;
}