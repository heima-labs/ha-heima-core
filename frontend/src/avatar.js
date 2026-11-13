/**
 * House avatar selection and rendering (CA4-189).
 * Avatar images are WebP static or GIF animated based on prefers-reduced-motion.
 */

/**
 * Select avatar image URL from state and season.
 * @param {string} state - avatar state (vacation, away, guest, sleeping, working, relax, home)
 * @param {string} season - avatar season (spring, summer, autumn, winter)
 * @param {boolean} prefersReducedMotion - whether prefers-reduced-motion is set
 * @returns {string} path to the avatar image file (relative to /static/heima)
 */
export function selectAvatarImageUrl(state, season, prefersReducedMotion) {
  if (prefersReducedMotion || state === 'away' || state === 'vacation' || state === 'home') {
    // Use WebP for static image
    return `/static/heima/${season}_${state}.webp`;
  }
  // Use GIF for animated variant
  return `/static/heima/${state}.gif`;
}

/**
 * Generate alt text for the avatar image.
 * @param {string} state - avatar state
 * @param {string} season - avatar season
 * @param {Function} translate - translation function (key) => localized string
 * @returns {string} alt text
 */
export function selectAvatarAltText(state, season, translate) {
  const stateName = translate(`avatar.state.${state}`);
  const seasonName = translate(`avatar.season.${season}`);
  return `Heima: ${stateName} (${seasonName})`;
}

/**
 * Detect whether the user prefers reduced motion.
 * @returns {boolean} true if prefers-reduced-motion media query matches
 */
export function prefersReducedMotion() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}
