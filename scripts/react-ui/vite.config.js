import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'
import { configDefaults } from 'vitest/config'

// https://vite.dev/config/
const __dirname = dirname(fileURLToPath(import.meta.url));
const packageJson = JSON.parse(readFileSync(join(__dirname, 'package.json'), 'utf-8'));
const backendPort = process.env.VITE_BACKEND_PORT || process.env.REMIS_BACKEND_PORT || process.env.BACKEND_PORT || 1453;
const buildChannel = process.env.VITE_REMIS_BUILD_CHANNEL || 'stable';
const appVersion = process.env.VITE_REMIS_APP_VERSION || packageJson.version;
const contextResearchPreviewPath = process.env.VITE_CONTEXT_RESEARCH_PREVIEW_PATH;

const contextResearchPreviewPlugin = {
  name: 'remis-context-research-preview',
  configureServer(server) {
    server.middlewares.use('/__remis/context-research-preview.json', (_request, response, next) => {
      if (!contextResearchPreviewPath) {
        next();
        return;
      }
      try {
        response.statusCode = 200;
        response.setHeader('Content-Type', 'application/json; charset=utf-8');
        response.end(readFileSync(contextResearchPreviewPath));
      } catch {
        response.statusCode = 404;
        response.end('Context research preview artifact is unavailable.');
      }
    });
  },
};
console.log(`[Vite Config] Proxying /api to http://127.0.0.1:${backendPort}`);
console.log(`[Vite Config] Build channel: ${buildChannel}`);

export default defineConfig({
  plugins: [
    react(),
    ...(contextResearchPreviewPath ? [contextResearchPreviewPlugin] : []),
  ],
  base: './',
  define: {
    __APP_VERSION__: JSON.stringify(appVersion),
    __APP_RELEASE_DATE__: JSON.stringify(buildChannel === 'agent-preview' ? packageJson.previewReleaseDate : packageJson.releaseDate),
  },
  server: {
    port: 5174,
    strictPort: true,
    host: '127.0.0.1',
    proxy: {
      '/api': {
        target: `http://127.0.0.1:${backendPort}`,
        changeOrigin: true,
        ws: true,
      },
    },
  },
  build: {
    chunkSizeWarningLimit: 2800,
    rolldownOptions: {
      onLog(level, log, handler) {
        if (log.code === 'CIRCULAR_CHUNK') {
          throw new Error(`Production bundle contains a circular chunk: ${log.message}`);
        }
        handler(level, log);
      },
      output: {
        codeSplitting: {
          groups: [{
            name(id) {
              const normalized = id.replace(/\\/g, '/');
              if (!normalized.includes('/node_modules/')) return null;
              if (
                normalized.includes('/@mantine/') ||
                normalized.includes('/react/') ||
                normalized.includes('/react-dom/') ||
                normalized.includes('/react-router') ||
                normalized.includes('/scheduler/')
              ) {
                return 'vendor-react-ui';
              }
              if (normalized.includes('/@tabler/icons-react/')) {
                return 'vendor-icons';
              }
              if (normalized.includes('/recharts/') || normalized.includes('/d3-')) {
                return 'vendor-charts';
              }
              if (
                normalized.includes('/konva/') ||
                normalized.includes('/react-konva/')
              ) {
                return 'vendor-konva';
              }
              if (normalized.includes('/html2canvas/')) {
                return 'vendor-html2canvas';
              }
              if (
                normalized.includes('/react-markdown/') ||
                normalized.includes('/remark-') ||
                normalized.includes('/rehype-') ||
                normalized.includes('/micromark') ||
                normalized.includes('/mdast-') ||
                normalized.includes('/hast-') ||
                normalized.includes('/unist-')
              ) {
                return 'vendor-markdown';
              }
              if (normalized.includes('/@tauri-apps/')) {
                return 'vendor-tauri';
              }
              if (normalized.includes('/@dnd-kit/')) {
                return 'vendor-dnd';
              }
              if (normalized.includes('/i18next') || normalized.includes('/react-i18next/')) {
                return 'vendor-i18n';
              }
              return null;
            },
          }],
        },
      },
    },
  },
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: './src/setupTests.js',
    exclude: [...configDefaults.exclude, 'tests/visual/**'],
  },
})
