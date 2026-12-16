import { defineConfig } from 'vite'

const target = process.env.FORECAST_API_URL || 'http://127.0.0.1:8000'

export default defineConfig({
  base: '/dashboard/',
  server: { proxy: Object.fromEntries(['/forecast', '/health', '/history', '/docs', '/openapi.json'].map(path => [path, { target }])) },
})
