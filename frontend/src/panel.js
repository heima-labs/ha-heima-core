import {LitElement, html, css} from 'lit';
import en from '../locales/en.json';
import it from '../locales/it.json';
import {parseAddress, addressFor, sections} from './addresses.js';
import {panelState, healthBanner, healthEntityState} from './state.js';
import {formKinds, newPayload, makeEdit, objectIdFor, putEdit, changeSet,
  fieldErrors, topErrors, setPayloadField, numericNullableFields, commonGeneration} from './forms.js';

const translations = {en, it};

class HeimaV3Panel extends LitElement {
  static properties = {
    hass: {attribute: false},
    _session: {state: true},
    _reachable: {state: true},
    _address: {state: true},
    _items: {state: true},
    _selected: {state: true},
    _draft: {state: true},
    _errors: {state: true},
    _dataError: {state: true},
    _descriptors: {state: true},
    _validationUnavailable: {state: true},
    _loadingData: {state: true},
  };

  constructor() {
    super();
    this._session = null;
    this._reachable = false;
    this._address = parseAddress(window.location.href);
    this._loading = false;
    this._items = {};
    this._selected = null;
    this._draft = null;
    this._errors = [];
    this._dataError = false;
    this._descriptors = [];
    this._validationUnavailable = false;
    this._loadingData = false;
    this._edits = [];
    this._baseGeneration = undefined;
    this._loadSerial = 0;
    this._validateSerial = 0;
    this._onPopState = () => {
      this._selected = null;
      this._address = parseAddress(window.location.href);
    };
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
    if (changed.has('_address') || changed.has('_session')) this._loadObjects();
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

  _t(key, params = {}) {
    const language = this.hass?.locale?.language?.split('-')[0] || 'en';
    const source = (translations[language] || en)[key] || en[key] || '';
    return source.replace(/\{([a-z_]+)\}/g, (_, name) => String(params[name] ?? ''));
  }

  _navigate(section, type, id) {
    const path = addressFor(section, type, id);
    window.history.pushState({}, '', path);
    this._address = parseAddress(path);
    this._selected = null;
    this._draft = null;
    this._errors = [];
  }

  async _loadObjects() {
    const roles = this._session?.roles || [];
    const kinds = formKinds[this._address.section];
    if (!this.hass || !roles.includes('administrator') || !kinds) {
      ++this._loadSerial;
      this._selected = null;
      return;
    }
    const serial = ++this._loadSerial;
    this._dataError = false;
    this._loadingData = true;
    try {
      const responses = await Promise.all(kinds.map(object_kind =>
        this.hass.callWS({type: 'heima/v3/objects/list', object_kind})));
      const descriptors = this._address.section === 'automations'
        ? (await this.hass.callWS({type: 'heima/v3/reactions/descriptors'})).descriptors : [];
      if (serial !== this._loadSerial) return;
      const generation = commonGeneration(responses);
      if (!this._edits.length) this._baseGeneration = generation;
      this._items = Object.fromEntries(kinds.map((kind, index) => [kind, responses[index].objects]));
      this._descriptors = descriptors;
      this._selected = null;
      if (this._address.id) {
        const result = await this.hass.callWS({type: 'heima/v3/objects/get',
          object_kind: this._address.type, object_id: this._address.id});
        if (result.composed_generation_id !== generation) throw new Error('Stale object query');
        if (serial === this._loadSerial) this._selected = result.object;
      }
    } catch {
      if (serial === this._loadSerial) this._dataError = true;
    } finally {
      if (serial === this._loadSerial) this._loadingData = false;
    }
  }

  _startDraft(kind, descriptor = null) {
    const payload = newPayload(kind, descriptor);
    if (!payload) return;
    this._draft = {kind, id: '', payload, descriptor};
    this._errors = [];
    this._validationUnavailable = false;
  }

  _setId(event) {
    this._draft = {...this._draft, id: event.target.value};
    this._validateDraft();
  }

  _setField(path, raw) {
    this._draft = {...this._draft, payload: setPayloadField(this._draft.payload, path, raw)};
    this._validateDraft();
  }

  _changeArray(path, index) {
    const draft = structuredClone(this._draft);
    const parts = path.slice(1).split('/');
    let items = draft.payload;
    for (const part of parts) items = items[part];
    if (index === null) items.push(structuredClone(items[0]));
    else items.splice(index, 1);
    this._draft = draft;
    this._validateDraft();
  }

  async _validateDraft() {
    const draft = this._draft;
    const objectId = draft && objectIdFor(draft.kind, draft.payload, draft.id);
    if (!objectId) { this._errors = []; return; }
    const edit = makeEdit(draft.kind, objectId, draft.payload);
    const edits = putEdit(this._edits, edit);
    const serial = ++this._validateSerial;
    this._validationUnavailable = false;
    try {
      const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
        edit, change_set: changeSet(this._baseGeneration, edits)});
      if (serial === this._validateSerial) this._errors = response.errors;
    } catch {
      if (serial === this._validateSerial) this._validationUnavailable = true;
    }
  }

  async _stageDraft() {
    ++this._validateSerial;
    const {kind, id, payload} = this._draft;
    const objectId = objectIdFor(kind, payload, id);
    if (!objectId) { this._errors = [{field_path: null, code: 'required', params: {}}]; return; }
    const edit = makeEdit(kind, objectId, payload);
    const edits = putEdit(this._edits, edit);
    try {
      const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
        edit, change_set: changeSet(this._baseGeneration, edits)});
      this._errors = response.errors;
      if (response.errors.length) return;
      this._edits = edits;
      this._draft = null;
      this._validationUnavailable = false;
      this.requestUpdate();
    } catch { this._validationUnavailable = true; }
  }

  _renderErrors(path) {
    return fieldErrors(this._errors, path).map(error => this._renderError(error));
  }

  _renderError(error) {
    return html`<span class="field-error" role="alert">${this._t(`staging_error.${error.code}`, error.params)}
      ${error.code === 'out_of_range' && error.params?.min !== undefined && error.params?.max !== undefined
        ? this._t('staging_error.range_bounds', error.params) : ''}</span>`;
  }

  _renderField(key, value, path) {
    if (Array.isArray(value)) return html`<fieldset><legend>${this._t(`field.${key}`)}</legend>
      ${this._renderErrors(path)}
      ${value.map((item, index) => html`<div class="array-item">
        ${this._renderErrors(`${path}/${index}`)}
        ${this._renderFields(item, `${path}/${index}`)}
        ${value.length > 1 ? html`<button @click=${() => this._changeArray(path, index)}>${this._t('remove_item')}</button>` : ''}</div>`)}
      ${value.length && (path !== '/bundle' || value.length < this._draft?.descriptor?.max_actuation_members)
        ? html`<button @click=${() => this._changeArray(path, null)}>${this._t('add_item')}</button>` : ''}
    </fieldset>`;
    if (key === 'canonical_envelope') return html`<fieldset><legend>${this._t(`field.${key}`)}</legend>
      <p>${this._t('descriptor_provided')}</p>${this._renderErrors(path)}</fieldset>`;
    if (value !== null && typeof value === 'object') return html`<fieldset>
      <legend>${this._t(`field.${key}`)}</legend>${this._renderErrors(path)}
      ${this._renderFields(value, path)}</fieldset>`;
    return html`<label>${this._t(`field.${key}`)}
      ${key === 'reaction_descriptor_id' || key === 'reaction_descriptor_version'
        ? html`<input .value=${String(value)} readonly>`
        : key === 'action_intent' ? html`<select .value=${value}
          @change=${event => this._setField(path, event.target.value)}>
          ${(this._draft?.descriptor?.legal_action_intents || []).map(intent => html`
            <option value=${intent}>${this._t(`action_intent.${intent}`)}</option>`)}</select>`
        : key === 'timing_path_id' ? html`<select .value=${value || ''}
        @change=${event => this._setField(path, event.target.value)}>
        <option value="">${this._t('timing_path.none')}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || {}).map(id => html`
          <option value=${id}>${this._t(`timing_path.${id}`)}</option>`)}</select>`
        : key === 'scope' ? html`<select .value=${value}
          @change=${event => this._setField(path, event.target.value)}>
          <option value="room">${this._t('scope.room')}</option>
          <option value="casa">${this._t('scope.casa')}</option></select>`
        : typeof value === 'boolean' ? html`<select .value=${String(value)}
        @change=${event => this._setField(path, event.target.value)}>
        <option value="true">${this._t('yes')}</option><option value="false">${this._t('no')}</option></select>`
        : html`<input .value=${value === null ? '' : String(value)}
          type=${typeof value === 'number' || numericNullableFields.includes(key) ? 'number' : 'text'}
          @input=${event => this._setField(path, event.target.value)}>`}
      ${this._renderErrors(path)}</label>`;
  }

  _renderFields(value, prefix = '') {
    return Object.entries(value).map(([key, item]) => this._renderField(key, item, `${prefix}/${key}`));
  }

  _renderAdmin(section) {
    const kinds = formKinds[section];
    if (!kinds) return html`<div class="empty">${this._t('section_later')}</div>`;
    if (this._dataError) return html`<div role="alert">${this._t('load_error')}
      <button @click=${() => this._loadObjects()}>${this._t('retry')}</button></div>`;
    return html`${kinds.map(kind => html`<section class="object-list">
      <h3>${this._t(`kind.${kind}`)}</h3>
      ${(this._items[kind] || []).map(item => html`<button
        @click=${() => this._navigate(section, kind, item.object_id)}>${item.object_id}</button>`)}
      ${kind === 'reaction' ? this._descriptors.map(descriptor => html`<button
        ?disabled=${this._loadingData || this._baseGeneration === undefined}
        @click=${() => this._startDraft(kind, descriptor)}>${this._t('add_object',
          {kind: this._t(descriptor.label_key)})}</button>`)
        : html`<button ?disabled=${this._loadingData || this._baseGeneration === undefined}
        @click=${() => this._startDraft(kind)}>${this._t('add_object', {kind: this._t(`kind.${kind}`)})}</button>`}
    </section>`)}`;
  }

  _renderInspector() {
    if (this._draft) return html`<h2>${this._t('new_object', {kind: this._t(`kind.${this._draft.kind}`)})}</h2>
      ${this._draft.kind === 'reaction' ? html`<p>${this._t(this._draft.descriptor.label_key)}</p>` : ''}
      ${this._draft.kind === 'reaction' || this._draft.kind === 'guard_profile' ? html`
        <label>${this._t('object_id')}<input .value=${this._draft.id} @input=${this._setId}></label>` : ''}
      ${this._validationUnavailable ? html`<p role="alert">${this._t('validation_unavailable')}</p>` : ''}
      ${topErrors(this._errors, this._draft.payload).map(error => this._renderError(error))}
      ${this._renderFields(this._draft.payload)}
      <button @click=${() => this._stageDraft()}>${this._t('stage_edit')}</button>`;
    if (this._address.id && !this._selected) return html`<h2>${this._t('inspector')}</h2>
      <p>${this._t(this._loadingData ? 'loading' : 'unavailable_item')}</p>`;
    if (this._selected) return html`<h2>${this._t('inspector')}</h2>
      <p>${this._selected.object_id}</p>`;
    return html`<h2>${this._t('inspector')}</h2><p>${this._t('select_item')}</p>
      ${this._edits.length ? html`<p>${this._t('staged_count', {count: this._edits.length})}</p>` : ''}`;
  }

  render() {
    const state = panelState(this._session, this._reachable);
    const roles = this._session?.roles || [];
    const isAdmin = roles.includes('administrator');
    const section = !isAdmin ? 'overview' : this._address.section;
    const health = healthEntityState(this.hass);
    const banner = state === 'ready' ? healthBanner(health, roles) : null;
    if (state === 'unreachable') return html`
      <main class="center" role="alert"><h1>${this._t('unreachable')}</h1>
        <button @click=${() => this._loadSession()}>${this._t('retry')}</button></main>`;
    return html`
      <header><h1>${this._t('panel_title')}</h1>
        ${['ok', 'degraded', 'error'].includes(health) ? html`<span class="chip">${this._t('status')}: ${this._t(`health_chip_${health}`)}</span>` : ''}</header>
      ${isAdmin ? html`<nav aria-label=${this._t('panel_title')}>
        ${sections.map(item => html`<button class=${section === item ? 'selected' : ''}
          @click=${() => this._navigate(item)}>${this._t(item)}</button>`)}</nav>` : ''}
      ${banner ? html`<div class="banner" role="status">${this._t(banner)}</div>` : ''}
      <div class="layout"><main>
        <h2>${this._t(section)}</h2>
        ${!isAdmin && state === 'unconfigured' ? html`<div class="empty"><p>${this._t('unconfigured_public')}</p></div>`
          : section === 'overview' ? html`<div class="empty">${this._t(state === 'unconfigured' ? 'unconfigured_admin' : 'section_later')}
              ${state === 'unconfigured' ? html`<p><button disabled>${this._t('start_setup')}</button></p>
                <p>${this._t('setup_later')}</p>` : ''}</div>`
            : this._renderAdmin(section)}
      </main><aside>${this._renderInspector()}</aside></div>`;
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
    .center { display:grid; place-content:center; text-align:center; min-height:60vh; gap:14px; }
    .object-list { margin-bottom:18px; padding:16px; background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; }
    .object-list h3 { margin:0 0 12px; } .object-list button { margin:0 6px 6px 0; }
    aside { max-height:calc(100vh - 180px); overflow:auto; }
    label { display:block; margin:10px 0; font-size:.9rem; }
    input, select { box-sizing:border-box; width:100%; padding:7px; margin-top:4px; color:var(--primary-text-color); background:var(--primary-background-color); border:1px solid var(--divider-color); border-radius:6px; }
    fieldset { border:1px solid var(--divider-color); border-radius:8px; margin:12px 0; min-width:0; }
    legend { font-size:.9rem; } .array-item { border-bottom:1px solid var(--divider-color); padding-bottom:8px; }
    .field-error { display:block; color:var(--error-color, #b00020); font-size:.8rem; margin-top:3px; }
    @media(max-width:899px) { .layout { grid-template-columns:1fr; } }
  `;
}
customElements.define('heima-v3-panel', HeimaV3Panel);
