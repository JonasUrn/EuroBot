import path from 'path';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  publicDir: false,
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
      'next/navigation': path.resolve(
        __dirname,
        'src/widget/mocks/next-navigation.ts'
      ),
    },
    dedupe: ['react', 'react-dom', 'react/jsx-runtime'],
  },
  define: {
    'process.env.NEXT_PUBLIC_API_URL': JSON.stringify(''),
    'process.env.NODE_ENV': JSON.stringify('production'),
    'process.env': '{}',
    process: '{ env: {} }',
  },
  build: {
    lib: {
      entry: path.resolve(__dirname, 'src/widget/index.tsx'),
      name: 'FlowabotWidget',
      fileName: () => 'widget.js',
      formats: ['iife'],
    },
    outDir: 'public',
    emptyOutDir: false,
    rollupOptions: {
      output: {
        inlineDynamicImports: true,
      },
    },
    cssCodeSplit: false,
  },
});
