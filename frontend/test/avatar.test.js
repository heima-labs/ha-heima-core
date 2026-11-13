/**
 * @fileoverview Tests for house avatar selection and rendering (CA4-189).
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import {
  selectAvatarImageUrl,
  selectAvatarAltText,
} from '../src/avatar.js';

test('selectAvatarImageUrl S7: selects WebP static image when prefers-reduced-motion is set', () => {
  // CA4-189/S7: prefers-reduced-motion forces static WebP
  const url = selectAvatarImageUrl('working', 'summer', true);
  assert.equal(url, '/static/heima/summer_working.webp');
});

test('selectAvatarImageUrl: selects WebP static image for away state (no animation)', () => {
  const url = selectAvatarImageUrl('away', 'winter', false);
  assert.equal(url, '/static/heima/winter_away.webp');
});

test('selectAvatarImageUrl: selects WebP static image for vacation state (no animation)', () => {
  const url = selectAvatarImageUrl('vacation', 'spring', false);
  assert.equal(url, '/static/heima/spring_vacation.webp');
});

test('selectAvatarImageUrl: selects WebP static image for home state (no animation)', () => {
  const url = selectAvatarImageUrl('home', 'autumn', false);
  assert.equal(url, '/static/heima/autumn_home.webp');
});

test('selectAvatarImageUrl: selects GIF animated image for sleeping state without prefers-reduced-motion', () => {
  const url = selectAvatarImageUrl('sleeping', 'summer', false);
  assert.equal(url, '/static/heima/sleeping.gif');
});

test('selectAvatarImageUrl: selects GIF animated image for working state without prefers-reduced-motion', () => {
  const url = selectAvatarImageUrl('working', 'winter', false);
  assert.equal(url, '/static/heima/working.gif');
});

test('selectAvatarImageUrl: selects GIF animated image for relax state without prefers-reduced-motion', () => {
  const url = selectAvatarImageUrl('relax', 'autumn', false);
  assert.equal(url, '/static/heima/relax.gif');
});

test('selectAvatarImageUrl: selects GIF animated image for guest state without prefers-reduced-motion', () => {
  const url = selectAvatarImageUrl('guest', 'spring', false);
  assert.equal(url, '/static/heima/guest.gif');
});

test('selectAvatarAltText: generates alt text with translated state and season', () => {
  const translate = (key) => {
    const translations = {
      'avatar.state.working': 'al lavoro',
      'avatar.season.summer': 'estate',
    };
    return translations[key] || key;
  };
  const text = selectAvatarAltText('working', 'summer', translate);
  assert.equal(text, 'Heima: al lavoro (estate)');
});

test('selectAvatarAltText: includes home state in alt text', () => {
  const translate = (key) => {
    const translations = {
      'avatar.state.home': 'a casa',
      'avatar.season.winter': 'inverno',
    };
    return translations[key] || key;
  };
  const text = selectAvatarAltText('home', 'winter', translate);
  assert.equal(text, 'Heima: a casa (inverno)');
});
