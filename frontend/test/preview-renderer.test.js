import test from 'node:test';
import assert from 'node:assert/strict';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function textOf(value) {
  if (Array.isArray(value)) return value.map(textOf).join(' ');
  if (value?.strings && value?.values) return value.values.map(textOf).join(' ');
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

test('empty replace review row does not repeat the preview changes block', () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}};
  panel._edits = [{operation: 'replace', object_kind: 'sensor', object_id: 'presenza_cucina'}];
  panel._conflicts = [];
  panel._preview = {changes: [{operation: 'replace', object_kind: 'sensor',
    object_id: 'presenza_cucina', fields: []}], impact: {entries: []}, errors: []};
  panel._showChanges = true;
  panel._changeGroups = [{id: 'object', type: 'object', editKeys: ['undefined\0sensor\0presenza_cucina']}];
  const rendered = textOf(panel._renderChangeSetPage());
  assert.match(rendered, /Change Sensor/);
  assert.doesNotMatch(rendered, /What changes/);
  assert.match(rendered, /No field changes\./);
  panel.hass.locale.language = 'it';
  const renderedIt = textOf(panel._renderChangeSetPage());
  assert.doesNotMatch(renderedIt, /Cosa cambia/);
  assert.match(renderedIt, /Nessun campo cambia\./);
});
