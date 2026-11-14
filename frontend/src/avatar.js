// Layer 8 §5.5 house avatar (CA4-189): the backend selects {state, season}; the panel only maps it.
const base = '/heima_static/avatar/';

export function avatarImages(avatar) {
  return {still: `${base}${avatar.season}_${avatar.state}.webp`, animated: `${base}${avatar.state}.gif`};
}

export function avatarAlt(avatar, t) {
  return t('avatar_alt', {state: t(`avatar_state.${avatar.state}`), season: t(`avatar_season.${avatar.season}`)});
}
