// Build an offline file:// entry point for the same React component as Remis.
import { build } from 'esbuild';
import { mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';

const here = fileURLToPath(new URL('../', import.meta.url));
const output = fileURLToPath(new URL('../../../build/vic3-preview/', import.meta.url));
const { outputFiles } = await build({
  stdin: {
    contents: [
      "import React from 'react';",
      "import { createRoot } from 'react-dom/client';",
      "import Studio from './src/vic3/Studio.jsx';",
      "const language = navigator.language.startsWith('zh') ? 'zh' : 'en';",
      "document.documentElement.lang = language;",
      "createRoot(document.getElementById('root')).render(<Studio language={language} />);",
    ].join('\n'),
    resolveDir: here,
    loader: 'jsx',
  },
  bundle: true, minify: true, write: false, outfile: join(output, 'preview.js'),
  define: { 'process.env.NODE_ENV': '"production"' },
  legalComments: 'inline',
});
const code = outputFiles.find(f => f.path.endsWith('.js')).text.replace(/<\/script/gi, '<\\/script');
const css = outputFiles.find(f => f.path.endsWith('.css')).text;
const html = [
  '<!doctype html><html><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width,initial-scale=1">',
  "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src blob: data:; font-src blob: data:; base-uri 'none'; form-action 'none'\">",
  '<title>Remis · Victoria 3</title>',
  '<style>html,body,#root{margin:0;height:100%;background:#111921}*{box-sizing:border-box}' + css + '</style>',
  '</head><body><div id="root"></div><script>' + code + '</script></body></html>',
].join('\n');
await mkdir(output, { recursive: true });
const path = join(output, 'Remis-Vic3.html');
await writeFile(path, html, 'utf8');
console.log(path);
