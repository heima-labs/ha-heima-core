import {LitElement, html, css} from 'lit';
import en from '../locales/en.json';
import it from '../locales/it.json';
import {parseAddress, addressFor, sections} from './addresses.js';
import {panelState, healthBanner} from './state.js';

const translations = {en, it};

class HeimaV3Panel extends LitElement {
  static properties = {
    hass: {attribute: false},
    _session: {state: true},
    _reachable: {state: true},
    _address: {state: true},
    _toast: {state: true},
    _dialog: {state: true},
  };

  constructor() {
    super();
    this._session = null;
    this._reachable = false;
    this._address = parseAddress(window.location.href);
    this._toast = null;
    this._dialog = null;
    this._loading = false;
    this._onPopState = () => { this._address = parseAddress(window.location.href); };
    this._onOnline = () => this._loadSession();
  }

  connectedCallback() {
    super.connectedCallback();
    window.addEventListener('popstate', this._onPopState);
    window.addEventListener('online', this._onOnline);
    this._loadSession();
  }

  disconnectedCallback() {
    window.removeEventListener('popstate', this._onPopState);
    window.removeEventListener('online', this._onOnline);
    super.disconnectedCallback();
  }

  updated(changed) {
    if (changed.has('hass')) {
      if (this.hass?.connection?.connected === false) this._reachable = false;
      else if (!this._session || !this._reachable) this._loadSession();
    }
  }

  async _loadSession() {
    if (!this.hass || this._loading) return;
    this._loading = true;
    try {
      this._session = await this.hass.callWS({type: 'heima/v3/session'});
      this._reachable = true;
    } catch {
      this._reachable = false;
    } finally {
      this._loading = false;
    }
  }

  _t(key) {
    const language = this.hass?.locale?.language?.split('-')[0] || 'en';
    return (translations[language] || en)[key] || en[key];
  }

  _navigate(section) {
    const path = addressFor(section);
    window.history.pushState({}, '', path);
    this._address = parseAddress(path);
  }

  _health() {
    const entities = this.hass?.entities || {};
    const entry = Object.values(entities).find(item => item.unique_id === 'heima_v3_health');
    const state = this.hass?.states?.[entry?.entity_id || 'sensor.heima_health'];
    return state?.state;
  }

  render() {
    const state = panelState(this._session, this._reachable);
    const roles = this._session?.roles || [];
    const isAdmin = roles.includes('administrator');
    const section = state === 'unconfigured' || !isAdmin ? 'overview' : this._address.section;
    const banner = state === 'ready' ? healthBanner(this._health(), roles) : null;
    if (state === 'unreachable') return html`
      <main class="center" role="alert"><h1>${this._t('unreachable')}</h1>
        <button @click=${() => this._loadSession()}>${this._t('retry')}</button></main>`;
    return html`
      <header><h1>${this._t('panel_title')}</h1><span class="chip">${this._t('live')}</span>
        ${['ok', 'degraded', 'error'].includes(this._health()) ? html`<span class="chip">${this._t('status')}: ${this._t(`health_chip_${this._health()}`)}</span>` : ''}</header>
      ${state === 'ready' && isAdmin ? html`<nav aria-label=${this._t('panel_title')}>
        ${sections.map(item => html`<button class=${section === item ? 'selected' : ''}
          @click=${() => this._navigate(item)}>${this._t(item)}</button>`)}</nav>` : ''}
      ${banner ? html`<div class="banner" role="status">${this._t(banner)}</div>` : ''}
      <div class="layout"><main>
        <h2>${this._t(section)}</h2>
        ${state === 'unconfigured' ? html`<div class="empty"><p>${this._t(isAdmin ? 'unconfigured_admin' : 'unconfigured_public')}</p>
          ${isAdmin ? html`<button disabled>${this._t('start_setup')}</button><p>${this._t('setup_later')}</p>` : ''}</div>`
          : html`<div class="empty">${this._t('section_later')}</div>`}
        ${state === 'ready' && section === 'automations' ? html`<article class="automation-card">
          <span class="chip">${this._t('automation_preview')}</span>
          <p>${this._t('status')}: ${this._t('status_pending')}</p>
          <p>${this._t('why')}: ${this._t('why_placeholder')}</p>
          ${isAdmin ? html`<small>${this._t('technical_detail')}: ${this._t('technical_placeholder')}</small>` : ''}
        </article>` : ''}
      </main><aside><h2>${this._t('inspector')}</h2><p>${this._t('select_item')}</p>
        <ul class="warnings"><li>${this._t('warning_placeholder')}</li></ul></aside></div>
      ${this._dialog ? html`<div class="scrim"><div role="dialog" aria-modal="true"><p>${this._t(this._dialog)}</p>
        <button @click=${() => { this._dialog = null; }}>${this._t('cancel')}</button>
        <button @click=${() => { this._dialog = null; }}>${this._t('confirm')}</button></div></div>` : ''}
      ${this._toast ? html`<div class="toast" role="status">${this._t(this._toast)}</div>` : ''}`;
  }

  static styles = css`
    :host { display:block; min-height:100%; color:var(--primary-text-color); background:var(--primary-background-color); font-family:var(--paper-font-body1_-_font-family, inherit); }
    header { display:flex; align-items:center; gap:12px; padding:18px 24px; border-bottom:1px solid var(--divider-color); }
    h1 { font-size:1.35rem; margin:0 auto 0 0; } h2 { font-size:1.2rem; margin:0 0 18px; }
    .chip { background:var(--secondary-background-color); border:1px solid var(--divider-color); border-radius:16px; padding:5px 10px; font-size:.8rem; }
    nav { display:flex; flex-wrap:wrap; gap:4px; padding:8px 20px; border-bottom:1px solid var(--divider-color); }
    button { color:var(--primary-text-color); background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:8px; padding:9px 12px; cursor:pointer; font:inherit; }
    button.selected { color:var(--primary-color); border-color:var(--primary-color); } button:disabled { opacity:.6; cursor:default; }
    .layout { display:grid; grid-template-columns:minmax(0,1fr) 320px; gap:20px; padding:20px; }
    main, aside { min-width:0; } aside, .empty { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; padding:20px; }
    aside p, .empty p { color:var(--secondary-text-color); } .banner { margin:16px 20px 0; padding:12px; border-radius:8px; background:var(--warning-color, var(--secondary-background-color)); color:var(--primary-text-color); }
    .automation-card { margin-top:16px; padding:20px; border:1px solid var(--divider-color); border-radius:12px; background:var(--card-background-color); }
    .automation-card small, .warnings { color:var(--secondary-text-color); } .warnings { padding-left:18px; }
    .center { display:grid; place-content:center; text-align:center; min-height:60vh; gap:14px; }
    .scrim { position:fixed; inset:0; display:grid; place-items:center; background:rgba(0,0,0,.45); } .scrim>div, .toast { background:var(--card-background-color); padding:20px; border-radius:12px; }
    .toast { position:fixed; bottom:20px; right:20px; }
    @media(max-width:899px) { .layout { grid-template-columns:1fr; } }
  `;
}
customElements.define('heima-v3-panel', HeimaV3Panel);
