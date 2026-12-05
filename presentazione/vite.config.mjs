import { viteSingleFile } from 'vite-plugin-singlefile'

export default {
  plugins:
    process.env.SINGLE_FILE === '1'
      ? [
          viteSingleFile(),
          {
            name: 'clear-manual-chunks',
            configResolved(config) {
              const out = config.build?.rolldownOptions?.output || config.build?.rollupOptions?.output
              if (out && !Array.isArray(out)) {
                delete out.manualChunks
              }
            },
          },
        ]
      : [],
}
