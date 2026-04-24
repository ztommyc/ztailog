import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'
const CONTEXT_PATH = '/ztailog'
import { viteSingleFile } from 'vite-plugin-singlefile'

export default defineConfig({
  plugins: [
    vue(),
    viteSingleFile()
  ],
  server: {
    port: 60500,
    proxy: {
      '/ztailog/api': {
        target: 'http://localhost:60501',
        changeOrigin: true
      },
      '/ztailog/ws': {
        target: 'ws://localhost:60501',
        ws: true,
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true
  }
})