import {build} from 'esbuild';
import {readFileSync, writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';

const output = 'custom_components/heima/frontend/heima-panel-v3.js';
const options = {
  entryPoints: ['frontend/src/panel.js'],
  bundle: true,
  format: 'esm',
  minifySyntax: true,
  minifyIdentifiers: true,
  outfile: output,
};
const preliminary = await build({...options, write: false,
  define: {__HEIMA_PANEL_BUNDLE_ID__: JSON.stringify('HEIMA_BUNDLE_ID:0000000000000000')}});
const bundleId = createHash('sha256').update(preliminary.outputFiles[0].contents).digest('hex').slice(0, 16);
await build({...options,
  define: {__HEIMA_PANEL_BUNDLE_ID__: JSON.stringify(`HEIMA_BUNDLE_ID:${bundleId}`)}});
writeFileSync('custom_components/heima/frontend/build-record.json',
  `${JSON.stringify({panel_bundle_id: bundleId})}\n`);
// Lit ships two template literals with a raw tab and newline in a character class.
// Escape those source characters so the committed bundle passes git diff --check.
const source = readFileSync(output, 'utf8');
const raw = '\t\n\\f\\r';
if (source.split(raw).length !== 3) throw new Error('Unexpected Lit bundle whitespace');
writeFileSync(output, source.replaceAll(raw, '\\t\\n\\f\\r'));
