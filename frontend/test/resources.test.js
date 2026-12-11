import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import {formKinds} from '../src/forms.js';
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};

const source = readFileSync(new URL('../src/panel.js', import.meta.url), 'utf8');
test('every visible literal in templates is a resource lookup', () => {
  const visibleText = [...source.matchAll(/<[a-z][^>\n]*(?<![=])>[ \t]*([^<$\s][^<$\n]*)</g)].map(match => match[1].trim());
  assert.deepEqual(visibleText, [], `literal user-facing text: ${visibleText.join(', ')}`);
  const attributes = [...source.matchAll(/\b(?:aria-label|title|placeholder)="([^"]+)"/g)];
  assert.deepEqual(attributes, [], 'literal user-facing attribute');
  assert.deepEqual(Object.keys(en).sort(), Object.keys(it).sort());
  for (const key of Object.keys(en)) assert.ok(en[key] && it[key], key);
});

test('every backend reference kind and edit object kind has a glossary label', () => {
  const root = new URL('../../custom_components/heima/v3/', import.meta.url);
  const kinds = new Set();
  for (const file of readdirSync(root, {recursive: true}).filter(name => name.endsWith('.py'))) {
    const text = readFileSync(new URL(file, root), 'utf8');
    for (const match of text.matchAll(/"reference_kind": "([a-z_]+)"/g)) kinds.add(match[1]);
  }
  assert.ok(kinds.has('state_producer'));
  for (const kind of kinds) assert.ok(en[`reference_kind.${kind}`], kind);
  for (const kind of Object.values(formKinds).flat()) assert.ok(en[`kind.${kind}`], kind);
});
