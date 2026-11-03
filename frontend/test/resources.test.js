import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};

const source = readFileSync(new URL('../src/panel.js', import.meta.url), 'utf8');
test('every visible literal in templates is a resource lookup', () => {
  const visibleText = [...source.matchAll(/<[a-z][^>\n]*>[ \t]*([^<$\s][^<$\n]*)</g)].map(match => match[1].trim());
  assert.deepEqual(visibleText, [], `literal user-facing text: ${visibleText.join(', ')}`);
  const attributes = [...source.matchAll(/\b(?:aria-label|title|placeholder)="([^"]+)"/g)];
  assert.deepEqual(attributes, [], 'literal user-facing attribute');
  assert.deepEqual(Object.keys(en).sort(), Object.keys(it).sort());
  for (const key of Object.keys(en)) assert.ok(en[key] && it[key], key);
});
