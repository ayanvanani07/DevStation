import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const ROOT_DIR = path.dirname(fileURLToPath(import.meta.url));
let appManifest = {
  version: '1.0.0-rc.2',
  apiVersion: '1.0.0',
  schemaVersion: '0016',
};

try {
  const raw = fs.readFileSync(path.resolve(ROOT_DIR, '..', 'version.json'), 'utf8');
  const parsed = JSON.parse(raw);
  if (parsed && typeof parsed === 'object') {
    appManifest = { ...appManifest, ...parsed };
  }
} catch {
  // Use defaults if built outside monorepo root
}

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const isWebBuild = mode === 'web' || process.env.VITE_BASE_PATH === '/';
  return {
    base: isWebBuild ? '/' : process.env.VITE_BASE_PATH || './',
    define: {
      __DEVSTATION_VERSION__: JSON.stringify(appManifest.version),
      __DEVSTATION_API_VERSION__: JSON.stringify(appManifest.apiVersion),
      __DEVSTATION_SCHEMA_VERSION__: JSON.stringify(appManifest.schemaVersion),
    },
    plugins: [react()],
    server: {
      host: '127.0.0.1',
      port: 5173,
      strictPort: true,
    },
    build: {
      rollupOptions: {
        output: {
          manualChunks(id) {
            if (!id.includes('node_modules')) return undefined;
            if (id.includes('@xterm/')) return 'vendor-xterm';
            if (id.includes('motion')) return 'vendor-motion';
            if (id.includes('gsap')) return 'vendor-gsap';
            if (id.includes('@lottiefiles')) return 'vendor-lottie';
            if (id.includes('lucide-react')) return 'vendor-icons';
            if (id.includes('react-router') || id.includes('react-dom') || id.includes('react')) {
              return 'vendor-react';
            }
            return 'vendor-misc';
          },
        },
      },
    },
    test: {
      environment: 'jsdom',
      setupFiles: './src/test/setup.js',
    },
  };
});
