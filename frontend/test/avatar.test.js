import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {avatarImages, avatarAlt} from '../src/avatar.js';
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};

const states = ['vacation', 'away', 'guest', 'sleeping', 'working', 'relax', 'home'];
const seasons = ['spring', 'summer', 'autumn', 'winter'];
const panel = readFileSync(new URL('../src/panel.js', import.meta.url), 'utf8');
const translate = table => (key, params = {}) =>
  table[key].replace(/\{([a-z_]+)\}/g, (_, name) => String(params[name]));

// CA4-189/S7
test('the animation is offered only without prefers-reduced-motion', () => {
  assert.deepEqual(avatarImages({state: 'away', season: 'winter'}), {
    still: '/heima_static/avatar/winter_away.webp', animated: '/heima_static/avatar/away.gif',
  });
  const picture = panel.slice(panel.indexOf('<picture'), panel.indexOf('</picture>'));
  assert.match(picture, /<source srcset=\$\{images\.animated\} media="\(prefers-reduced-motion: no-preference\)">/);
  assert.match(picture, /<img src=\$\{images\.still\}/);
});

test('alt text names the translated state and season in en and it', () => {
  assert.equal(avatarAlt({state: 'away', season: 'winter'}, translate(en)), 'Heima: away (winter)');
  assert.equal(avatarAlt({state: 'away', season: 'winter'}, translate(it)), 'Heima: fuori casa (inverno)');
  for (const state of states) assert.ok(en[`avatar_state.${state}`] && it[`avatar_state.${state}`]);
  for (const season of seasons) assert.ok(en[`avatar_season.${season}`] && it[`avatar_season.${season}`]);
});
