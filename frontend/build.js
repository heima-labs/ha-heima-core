import {build} from 'esbuild';
import {readFileSync, writeFileSync} from 'node:fs';

const output = 'custom_components/heima/frontend/heima-panel-v3.js';
await build({
  entryPoints: ['frontend/src/panel.js'],
  bundle: true,
  format: 'esm',
  minifySyntax: true,
  minifyIdentifiers: true,
  outfile: output,
});
// Lit ships two template literals with a raw tab and newline in a character class.
// Escape those source characters so the committed bundle passes git diff --check.
const source = readFileSync(output, 'utf8');
const raw = '\t\n\\f\\r';
if (source.split(raw).length !== 3) throw new Error('Unexpected Lit bundle whitespace');
writeFileSync(output, source.replaceAll(raw, '\\t\\n\\f\\r'));
