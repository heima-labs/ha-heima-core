import {LitElement, html, css} from 'lit';
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};
import {parseAddress, addressFor, sections} from './addresses.js';
import {panelState, healthBanner, healthEntityState} from './state.js';
import {formKinds, reactionPresentationFields, addAmbientDark, addOccupancy, newPayload, payloadFromSchema, defaultListItem,
  schemaVariantFor, referenceChoices, referenceLabel, locationLabel, candidateObjects, pendingProducerMatches, openingSecurityBinding, makeEdit, objectIdFor, putEdit, changeSet,
  fieldErrors, topErrors, foreignError, setPayloadField, numericNullableFields, commonGeneration,
  isReadonlyField,
  reactionRenameEdit, savedPayload, savedEdit, unwrap} from './forms.js';
import {memberChannelChoices, memberChannelOffers, memberPickerTemplateFor, firstMemberChannel,
  bindGoalNeedChannel,
  generatedProducerOffers} from './forms.js';
import {hasUnappliedChanges, previewReady, reviewedFingerprint, rebaseEdits,
  discardEdit, retryOperationId, adoptableReactionIds, changeEditKey,
  editsForGroup} from './change-set.js';
import {requiredDispositions, immediateCommand, canPromote, canDisable, canRevoke, modeTone} from './governance.js';
import {setupStep, setupSection, setupSections} from './setup.js';
import {suggestionGroups, suggestionPayload, suggestionStaged, requiredDecision, actuatorBatchEdits,
  sensorBatchEdits,
  rederiveSuggestionId, nextId} from './suggestions.js';
import {avatarImages, avatarAlt} from './avatar.js';
import {reactionGroupEntries, groupRenameEdits, groupCreateEdits, addMemberDraft,
  scenarioEnvelope, scenarioName, variantDraft,
  groupCommonFields, groupFieldEdits} from './groups.js';

const translations = {en, it};
const panelBundleId = (typeof __HEIMA_PANEL_BUNDLE_ID__ === 'undefined'
  ? 'test' : __HEIMA_PANEL_BUNDLE_ID__.slice('HEIMA_BUNDLE_ID:'.length));
const sessionRecordKey = 'heima:v3:panel:session';
const panelLabels = {
  en: {'yes_no_default': 'Boolean', 'text_default': 'Text', 'kind.no_default': 'No default',
    'kind.formula_strategy': 'Formula strategy', 'kind.mapping_interpretation': 'Mapping interpretation',
    'kind.numeric_interpretation': 'Numeric interpretation', 'kind.bucket_interpretation': 'Bucket interpretation',
    'kind.state_read_binding': 'State read', 'kind.attribute_read_binding': 'Attribute read',
    'kind.window': 'Window', 'kind.stability': 'Stability'},
  it: {'yes_no_default': 'Booleano', 'text_default': 'Testo', 'kind.no_default': 'Nessun valore predefinito',
    'kind.formula_strategy': 'Strategia formula', 'kind.mapping_interpretation': 'Interpretazione mappa',
    'kind.numeric_interpretation': 'Interpretazione numerica', 'kind.bucket_interpretation': 'Interpretazione fasce',
    'kind.state_read_binding': 'Lettura stato', 'kind.attribute_read_binding': 'Lettura attributo',
    'kind.window': 'Finestra', 'kind.stability': 'Stabilità'},
};

class HeimaV3Panel extends LitElement {
  static properties = {
    hass: {attribute: false},
    _session: {state: true},
    _reachable: {state: true},
    _address: {state: true},
    _items: {state: true},
    _suggestions: {state: true},
    _showDismissed: {state: true},
    _suggestionSelection: {state: true},
    _edits: {state: true},
    _goalsByRoom: {state: true},
    _goalsError: {state: true},
    _draftNeeds: {state: true},
    _selected: {state: true},
    _renameName: {state: true},
    _renameGroup: {state: true},
    _groupLabels: {state: true},
    _openGroupKey: {state: true},
    _groupPageKey: {state: true},
    _draft: {state: true},
    _producerFlow: {state: true},
    _deviceFlow: {state: true},
    _draftNeed: {state: true},
    _producerEntities: {state: true},
    _errors: {state: true},
    _dataError: {state: true},
    _descriptors: {state: true},
    _formSchemas: {state: true},
    _haPersons: {state: true},
    _haUsers: {state: true},
    _validationUnavailable: {state: true},
    _loadingData: {state: true},
    _preview: {state: true},
    _changeError: {state: true},
    _conflicts: {state: true},
    _busyChange: {state: true},
    _changeGroups: {state: true},
    _goalPrompt: {state: true},
    _goalPlace: {state: true},
    _goalStep: {state: true},
    _goalChangeStep: {state: true},
    _goalCheckedPairs: {state: true},
    _goalCheckedSensors: {state: true},
    _goalAddSensorStep: {state: true},
    _draftNeedsLoading: {state: true},
    _overview: {state: true},
    _todo: {state: true},
    _readError: {state: true},
    _setupStep: {state: true},
    _setupActive: {state: true},
    _authoritySelection: {state: true},
    _dispositionChoices: {state: true},
    _pendingAction: {state: true},
    _actionError: {state: true},
    _busyAction: {state: true},
    _toast: {state: true},
    _info: {state: true},
    _infoError: {state: true},
    _health: {state: true},
    _healthError: {state: true},
    _diagnosticsWindow: {state: true},
    _diagnosticsBusy: {state: true},
    _diagnosticsError: {state: true},
  };

  constructor() {
    super();
    this._session = null;
    this._info = null;
    this._infoError = false;
    this._health = null;
    this._healthError = false;
    this._healthLoading = false;
    this._diagnosticsWindow = '24h';
    this._diagnosticsBusy = false;
    this._diagnosticsError = false;
    this._reachable = false;
    this._address = parseAddress(window.location.href);
    this._loading = false;
    this._items = {};
    this._suggestions = [];
    this._showDismissed = false;
    this._suggestionSelection = [];
    this._goalsByRoom = {};
    this._goalsError = false;
    this._goalsSerial = 0;
    this._draftNeeds = [];
    this._reactionItems = [];
    this._selected = null;
    this._renameName = '';
    this._renameGroup = '';
    this._groupLabels = {};
    this._openGroupKey = null;
    this._groupPageKey = null;
    this._draft = null;
    this._openGoalDraft = null;
    this._goalPlace = null;
    this._goalPrompt = null;
    this._goalKeptEdits = [];
    this._producerFlow = null;
    this._deviceFlow = null;
    this._nestedStack = [];
    this._draftNeed = null;
    this._needSerial = 0;
    this._deviceEntities = [];
    this._producerEntities = [];
    this._errors = [];
    this._addedToConsumer = null;
    this._dataError = false;
    this._descriptors = [];
    this._formSchemas = {};
    this._haPersons = [];
    this._haUsers = [];
    this._personPickerItems = () => this._haPersons.map(person =>
      ({id: person.id, primary: person.name}));
    this._validationUnavailable = false;
    this._loadingData = false;
    this._edits = [];
    this._baseGeneration = undefined;
    this._loadSerial = 0;
    this._validateSerial = 0;
    this._preview = null;
    this._changeError = null;
    this._conflicts = [];
    this._busyChange = false;
    this._changeGroups = [];
    this._sessionRecordRestored = false;
    this._lastSessionRecord = undefined;
    this._changeGroupSerial = 0;
    this._changeKeptEdits = [];
    this._changesReturnAddress = null;
    this._goalStep = 0;
    this._goalCheckedPairs = {};
    this._goalCheckedSensors = {};
    this._goalAddSensorStep = null;
    this._operationId = null;
    this._overview = null;
    this._todo = null;
    this._readError = false;
    this._setupStep = undefined;
    this._setupActive = false;
    this._goalsSkipped = false;
    this._devicesContinued = false;
    this._authoritySelection = null;
    this._dispositionChoices = {};
    this._pendingAction = null;
    this._actionError = null;
    this._busyAction = false;
    this._toast = null;
    this._onBeforeUnload = event => {
      if (!hasUnappliedChanges(this._edits)) return;
      event.preventDefault();
      event.returnValue = '';
    };
    this._onPopState = () => this._handlePopState();
    this._onOnline = () => this._loadSession();
  }

  connectedCallback() {
    super.connectedCallback();
    window.addEventListener('popstate', this._onPopState);
    window.addEventListener('online', this._onOnline);
    window.addEventListener('beforeunload', this._onBeforeUnload);
    this._loadSession();
  }

  disconnectedCallback() {
    window.removeEventListener('popstate', this._onPopState);
    window.removeEventListener('online', this._onOnline);
    window.removeEventListener('beforeunload', this._onBeforeUnload);
    super.disconnectedCallback();
  }

  updated(changed) {
    this._syncHaControls();
    this._writeSessionRecord();
    if (changed.has('_goalStep') || changed.has('_draftNeeds')) this._setGoalAddress();
    if (changed.has('hass')) {
      if (this.hass?.connection?.connected === false) this._reachable = false;
      else if (!this._session || !this._reachable) this._loadSession();
    }
    if (changed.has('_address') || changed.has('_session')) this._loadObjects();
    if (changed.has('_address') || changed.has('_session')) this._loadInfo();
    if (changed.has('_session') || changed.has('hass')) this._loadHealth();
    if (changed.has('_address') && this._address.type === 'health') this._loadHealth(true);
    if (changed.has('_session')) {
      this._loadPanelReads();
      this._loadSetupProgress();
    }
    if (changed.has('_items') || changed.has('_edits')) this._loadGoals();
  }

  _syncHaControls() {
    const fieldLabel = element => {
      const wrapper = element.closest('label');
      const label = element.getAttribute('aria-label') ||
        [...(wrapper?.childNodes || [])].filter(node => node.nodeType === 3)
          .map(node => node.textContent.trim()).filter(Boolean).join(' ');
      return label.replace(` · ${this._t('required_field')}`, '');
    };
    for (const select of this.shadowRoot.querySelectorAll('ha-select')) {
      if (!select.label) select.label = fieldLabel(select);
      select.options = [...select.querySelectorAll('option')].map(option =>
        ({value: option.value, label: option.textContent.trim()}));
      if (!select.hasAttribute('data-selected-listener')) {
        select.addEventListener('selected', event => {
          select.value = event.detail.value;
          select.dispatchEvent(new Event('change', {bubbles: true}));
        });
        select.setAttribute('data-selected-listener', '');
      }
    }
    for (const input of this.shadowRoot.querySelectorAll('ha-input')) {
      if (!input.label) input.label = fieldLabel(input);
      Promise.resolve(input.updateComplete).then(async () => {
        const inner = input.shadowRoot?.querySelector('wa-input');
        await inner?.updateComplete;
        inner?.shadowRoot?.querySelector('input')?.setAttribute('aria-label', input.label);
      });
    }
    for (const toggle of this.shadowRoot.querySelectorAll('ha-checkbox, ha-switch')) {
      if (!toggle.hasAttribute('aria-label')) toggle.setAttribute('aria-label', fieldLabel(toggle));
      Promise.resolve(toggle.updateComplete).then(() => {
        toggle.shadowRoot?.querySelector('input')?.setAttribute('aria-label',
          toggle.getAttribute('aria-label'));
      });
    }
    for (const button of this.shadowRoot.querySelectorAll('ha-button')) {
      button.appearance = button.classList.contains('primary') ? 'filled' : 'outlined';
    }
    for (const panel of this.shadowRoot.querySelectorAll('ha-expansion-panel')) {
      panel.header = panel.querySelector('summary')?.textContent.trim() || '';
      if (panel.hasAttribute('open')) panel.expanded = true;
    }
  }

  async _loadSession() {
    if (!this.hass || this._loading) return;
    this._loading = true;
    try {
      const session = await this.hass.callWS({type: 'heima/v3/session'});
      const firstSession = !this._sessionRecordRestored;
      if (firstSession) this._restoreSessionRecord();
      this._session = session;
      if (firstSession && this._draft?.goalLabel && !this._draft.otherAutomation) {
        void this._loadDraftNeed(true);
      }
      this._reachable = true;
    } catch {
      this._reachable = false;
    } finally {
      this._loading = false;
    }
  }

  _restoreSessionRecord() {
    this._sessionRecordRestored = true;
    try {
      const raw = window.sessionStorage?.getItem(sessionRecordKey);
      if (!raw) return;
      let record;
      try { record = JSON.parse(raw); }
      catch { window.sessionStorage.removeItem(sessionRecordKey); return; }
      if (!record || typeof record !== 'object' || !Array.isArray(record.edits) ||
          !Array.isArray(record.changeGroups)) {
        window.sessionStorage.removeItem(sessionRecordKey);
        return;
      }
      if (record.userId !== this.hass?.user?.id || record.panelBundleId !== panelBundleId) {
        window.sessionStorage.removeItem(sessionRecordKey);
        if (record.edits?.length || record.openGoalDraft) {
          this._toast = this._t('session_reload_discarded');
        }
        return;
      }
      this._baseGeneration = record.baseGeneration;
      this._edits = record.edits || [];
      this._changeGroups = record.changeGroups || [];
      this._openGoalDraft = record.openGoalDraft || null;
      this._changeGroupSerial = Math.max(0, ...this._changeGroups.map(group =>
        Number(group.id?.match(/^changes-(\d+)$/)?.[1]) || 0));
      this._lastSessionRecord = raw;
      if (this._address.type === 'goal' && this._openGoalDraft &&
          !this._openGoalDraft.otherAutomation) this._draft = this._openGoalDraft;
      else this._restoreGoalPage();
      if (this._edits.length) void this._validateRestoredEdits();
    } catch { /* Storage is optional. */ }
  }

  async _validateRestoredEdits() {
    try {
      const edits = this._edits;
      const change_set = changeSet(this._baseGeneration, edits);
      const responses = await Promise.all(edits.map(edit => this.hass.callWS({
        type: 'heima/v3/change_set/validate_edit', edit, change_set})));
      if (this._edits !== edits) return;
      this._errors = responses.flatMap(response => response.errors || []);
      this._validationUnavailable = false;
    } catch { this._validationUnavailable = true; }
  }

  _writeSessionRecord() {
    if (!this._sessionRecordRestored || !this.hass?.user?.id) return;
    try {
      const raw = this._edits.length || this._openGoalDraft ? JSON.stringify({
        userId: this.hass.user.id, panelBundleId, baseGeneration: this._baseGeneration,
        edits: this._edits, changeGroups: this._changeGroups,
        openGoalDraft: this._openGoalDraft, goalStep: this._goalStep,
      }) : null;
      if (raw === this._lastSessionRecord) return;
      if (raw === null) window.sessionStorage?.removeItem(sessionRecordKey);
      else window.sessionStorage?.setItem(sessionRecordKey, raw);
      this._lastSessionRecord = raw;
    } catch { /* Storage is optional. */ }
  }

  _t(key, params = {}) {
    const language = this.hass?.locale?.language?.split('-')[0] || 'en';
    const source = (translations[language] || en)[key] || panelLabels[language]?.[key] ||
      en[key] || panelLabels.en[key] || '';
    return source.replace(/\{([a-z_]+)\}/g, (_, name) => String(params[name] ?? ''));
  }

  _showToast() {
    this._toast = this._t('toast_done');
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => { this._toast = null; }, 2800);
  }

  _newChangeGroup(type, values = {}) {
    this._changeGroups ||= [];
    this._changeGroupSerial ||= 0;
    const group = {id: `changes-${++this._changeGroupSerial}`, type, editKeys: [], ...values};
    this._changeGroups = [...this._changeGroups, group];
    return group.id;
  }

  _recordChangeGroup(groupId, edits, values = {}) {
    this._changeGroups ||= [];
    if (!groupId) return;
    const group = this._changeGroups.find(item => item.id === groupId);
    if (!group) return;
    const editKeys = [...new Set([...(group.editKeys || []), ...edits.map(changeEditKey)])];
    this._changeGroups = this._changeGroups.map(item => item.id === groupId
      ? {...item, ...values, editKeys} : item);
  }

  _draftGroupId(draft = this._draft) {
    if (draft?.changeGroupId) return draft.changeGroupId;
    const inherited = draft?.goalLabel ? draft.changeGroupId : this._consumerChangeGroupId();
    if (inherited) return inherited;
    const type = draft?.goalLabel ? 'goal' : draft?.suggestionBatch || draft?.sensorBatch
      ? 'batch' : draft?.suggestion ? 'suggestion' : 'object';
    const groupId = this._newChangeGroup(type, {draft: draft ? structuredClone(draft) : null,
      rowEdits: []});
    if (draft) this._draft = {...draft, changeGroupId: groupId};
    return groupId;
  }

  _consumerChangeGroupId() {
    const consumer = this._nestedStack?.[0]?.consumer || this._deviceFlow?.consumer ||
      this._producerFlow?.consumer;
    return consumer?.changeGroupId;
  }

  _openChanges(returnAddress = null) {
    this._changesReturnAddress = returnAddress ? structuredClone(returnAddress) :
      this._address.section === 'changes' ? null : structuredClone(this._address);
    this._navigate('changes');
  }

  async _reopenChangeGroup(group) {
    if (group.type === 'goal') {
      const draft = structuredClone(group.draft);
      if (!draft) return;
      if (this._openGoalDraft && this._openGoalDraft.changeGroupId !== group.id) {
        this._goalPrompt = {kind: 'reopen_group', group};
        return;
      }
      this._openGoalDraft = draft;
      this._navigate('automations', 'goal');
      this._goalStep = group.addedToChanges ? this._goalStepTokens(draft).length - 1
        : this._firstIncompleteGoalStep();
      this._setGoalAddress();
      return;
    }
    if (group.type === 'reaction_group') {
      this._draft = null;
      this._navigate('automations');
      this._groupPageKey = group.groupKey;
      return;
    }
    const edits = editsForGroup(this._edits, group);
    const edit = edits.find(item => item.object_kind === group.objectKind &&
      item.object_id === group.objectId) || edits[0];
    if (!edit) return;
    if (group.type === 'adoptions' || group.type === 'remove') {
      this._draft = null;
      this._navigate(group.section || this._sectionForKind(edit.object_kind),
        edit.object_kind, edit.object_id);
      this._selected = (this._items[edit.object_kind] || []).find(item =>
        item.object_id === edit.object_id) || null;
      return;
    }
    if (group.type === 'batch' && group.rowEdits?.length > 1) {
      this._reopenBatchRow(group, edit);
      return;
    }
    if (!['remove', 'replace', 'add'].includes(edit.operation)) return;
    const schema = edit.object_kind === 'reaction' ? null : this._formSchemas[edit.object_kind];
    const draft = {kind: edit.object_kind, id: edit.operation === 'add' ? '' : edit.object_id,
      payload: structuredClone(edit.payload), current: edit.operation === 'add' ? null :
        (this._items[edit.object_kind] || []).find(item => item.object_id === edit.object_id),
      schema, descriptor: this._descriptors.find(item => item.reaction_descriptor_id ===
        edit.payload?.reaction_descriptor_id) || null, changeGroupId: group.id};
    this._navigate(group.section || this._sectionForKind(edit.object_kind),
      edit.operation === 'add' ? undefined : edit.object_kind,
      edit.operation === 'add' ? undefined : edit.object_id);
    this._draft = draft;
    this._selected = draft.current || null;
    this._revealDraft();
  }

  _sectionForKind(kind) {
    return ({room: 'house', opening: 'house', zone: 'house', sensor: 'devices',
      actuator: 'devices', fusion_rule: 'devices', person: 'people',
      reaction: 'automations', guard_profile: 'automations'})[kind] || 'overview';
  }

  _reopenBatchRow(group, edit) {
    const draft = {kind: edit.object_kind, id: '', payload: structuredClone(edit.payload),
      schema: this._formSchemas[edit.object_kind], changeGroupId: group.id,
      batchRow: true};
    this._selected = null;
    this._navigate(group.section || this._sectionForKind(edit.object_kind));
    this._draft = draft;
    this._revealDraft();
  }

  async _discardChangeGroup(group) {
    this._changeGroups ||= [];
    this._conflicts ||= [];
    const keys = new Set(group.editKeys || []);
    const shared = new Set(this._changeGroups.filter(item => item.id !== group.id)
      .flatMap(item => item.editKeys || []));
    const originalEdits = this._edits;
    let edits = originalEdits;
    const neededBy = new Map();
    let changed;
    try {
      do {
        changed = false;
        for (const edit of edits.filter(item => keys.has(changeEditKey(item)) &&
          !shared.has(changeEditKey(item)))) {
          const without = discardEdit(edits, edit);
          const dependentKeys = [];
          for (const other of without) {
            const before = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
              edit: other, change_set: changeSet(this._baseGeneration, edits)});
            const after = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
              edit: other, change_set: changeSet(this._baseGeneration, without)});
            if (!before.errors.length && after.errors.length)
              dependentKeys.push(changeEditKey(other));
          }
          if (dependentKeys.length) {
            const dependents = neededBy.get(changeEditKey(edit)) || new Set();
            dependentKeys.forEach(key => dependents.add(key));
            neededBy.set(changeEditKey(edit), dependents);
          } else { edits = without; changed = true; }
        }
      } while (changed);
      this._validationUnavailable = false;
    } catch {
      edits = originalEdits.filter(edit => !keys.has(changeEditKey(edit)) ||
        shared.has(changeEditKey(edit)));
      this._validationUnavailable = true;
    }
    const keptEdits = edits.filter(edit => keys.has(changeEditKey(edit)));
    this._goalKeptEdits = keptEdits.map(edit => this._objectName(edit.object_kind,
      edit.payload, edit.object_id));
    this._changeKeptEdits = [...new Set([...(this._changeKeptEdits || []),
      ...keptEdits.map(edit => this._effectiveEditName(edit))])];
    this._edits = edits;
    const remainingKeys = new Set(edits.map(changeEditKey));
    this._changeGroups = this._changeGroups.filter(item => item.id !== group.id).map(item => {
      const editKeys = new Set(item.editKeys || []);
      for (const [keptKey, dependents] of neededBy) {
        if (remainingKeys.has(keptKey) && [...dependents].some(key =>
          remainingKeys.has(key) && editKeys.has(key))) editKeys.add(keptKey);
      }
      return {...item, editKeys: [...editKeys]};
    });
    this._conflicts = this._conflicts.filter(item => !keys.has(changeEditKey(item.edit)));
    this._preview = null;
    this._operationId = null;
    if (!this._conflicts.length) this._changeError = null;
    if (group.type === 'goal' && this._openGoalDraft?.changeGroupId === group.id) {
      this._openGoalDraft = null;
      this._draft = null;
      this._draftNeeds = [];
      this._goalStep = 0;
    }
    this.requestUpdate();
    if (this._address.section === 'changes' && this._edits.length)
      await this._previewChanges();
  }

  async _discardAllChanges() {
    this._edits = [];
    this._changeGroups = [];
    this._openGoalDraft = null;
    this._draft = null;
    this._preview = null;
    this._conflicts = [];
    this._operationId = null;
    this._changeKeptEdits = [];
    this._goalKeptEdits = [];
    this._draftNeeds = [];
    this._goalStep = 0;
    this._goalPrompt = null;
    this._validationUnavailable = false;
    this.requestUpdate();
  }

  _navigate(section, type, id, query = {}, options = {}) {
    this._saveOpenGoalDraft();
    const path = addressFor(section, type, id, query);
    window.history.pushState({}, '', path);
    this._address = parseAddress(path);
    this._selected = null;
    this._groupPageKey = null;
    this._draft = null;
    this._nestedStack = [];
    this._syncNestedFlows();
    this._errors = [];
    this._restoreGoalPage();
    if (options.loadReads !== false &&
      (section === 'overview' || section === 'todo' || section === 'automations'))
      this._loadPanelReads();
    if (options.loadReads !== false && section === 'changes' && this._edits.length)
      void this._previewChanges();
  }

  _handlePopState() {
    this._saveOpenGoalDraft();
    this._nestedStack = [];
    this._syncNestedFlows();
    this._selected = null;
    this._groupPageKey = null;
    this._address = parseAddress(window.location.href);
    this._restoreGoalPage();
    if (this._address.section === 'changes' && this._edits.length) void this._previewChanges();
  }

  _saveOpenGoalDraft() {
    if (this._draft?.goalLabel) this._openGoalDraft = this._draft;
    else if (this._nestedStack?.length) {
      const root = this._nestedStack[0].consumer;
      const group = this._changeGroups?.find(item => item.id === root?.changeGroupId);
      if (root?.goalLabel && !group?.addedToChanges) this._openGoalDraft = root;
    }
  }

  _pushNested(level) {
    this._nestedStack = [...(this._nestedStack || []), level];
    this._syncNestedFlows();
  }

  _replaceNested(level) {
    this._nestedStack = [...this._nestedStack.slice(0, -1), level];
    this._syncNestedFlows();
  }

  _popNested() {
    this._nestedStack = (this._nestedStack || []).slice(0, -1);
    this._syncNestedFlows();
  }

  _syncNestedFlows() {
    const top = this._nestedStack.at(-1);
    this._deviceFlow = top?.type === 'device' ? top : null;
    this._producerFlow = top?.type === 'producer' ? top : null;
  }

  _restoreGoalPage() {
    if (this._address.type !== 'goal') { this._draft = null; return; }
    this._draft = this._openGoalDraft;
    if (this._draft) {
      const step = this._address.step;
      const tokens = this._goalStepTokens();
      this._goalStep = tokens.includes(step) ? tokens.indexOf(step) : this._firstIncompleteGoalStep();
    } else {
      const room = (this._items?.room || []).find(item =>
        item.object_id === this._address.room && item.active !== false &&
        item.definition?.active !== false);
      this._goalPlace = room ? {scope: 'room', room_id: room.object_id, zone_id: null,
        room_ids: null} : null;
      this._goalStep = 0;
    }
  }

  _activeGoalRooms() {
    const active = new Set((this._items?.room || []).filter(item => item.active !== false &&
      item.definition?.active !== false).map(item => item.object_id));
    const pending = new Set((this._edits || []).filter(edit => edit.object_kind === 'room' &&
      edit.operation === 'add').map(edit => edit.object_id));
    return candidateObjects('room', this._items, this._edits).filter(room =>
      active.has(room.id) || pending.has(room.id));
  }

  async _loadPanelReads() {
    if (!this.hass || !this._session) return;
    const roles = this._session.roles || [];
    try {
      this._overview = await this.hass.callWS({type: 'heima/v3/overview'});
      this._todo = roles.includes('resident')
        ? await this.hass.callWS({type: 'heima/v3/todo'}) : null;
      this._readError = false;
      if (!this._authoritySelection) this._authoritySelection =
        [...(this._overview?.consent_authority?.person_ids || [])];
    } catch { this._readError = true; }
  }

  async _loadInfo() {
    if (!this.hass || this._address.section !== 'system' ||
        !(this._session?.roles || []).includes('administrator')) return;
    try {
      this._info = (await this.hass.callWS({type: 'heima/v3/system/info'})).versions;
      this._infoError = false;
    } catch { this._infoError = true; }
  }

  async _loadHealth(force = false) {
    if (!this.hass || !(this._session?.roles || []).includes('administrator')) return;
    if (this._healthLoading) return;
    const state = healthEntityState(this.hass);
    if (!force && this._health && this._health.state === state) return;
    this._healthLoading = true;
    try {
      this._health = await this.hass.callWS({type: 'heima/v3/system/health'});
      this._healthError = false;
    } catch { this._healthError = true; }
    finally { this._healthLoading = false; }
  }

  _healthSentences() {
    return [...(this._health?.runtime_error_causes || []).map(cause =>
      this._t(`runtime_error.${cause}`) || cause),
    ...(this._health?.degradation_codes || []).map(code =>
      this._t(`degradation.${code}`) || code)];
  }

  async _downloadDiagnostics() {
    if (this._diagnosticsBusy) return;
    this._diagnosticsBusy = true;
    this._diagnosticsError = false;
    try {
      const window = this._diagnosticsWindow;
      const result = await this.hass.callWS({type: 'heima/v3/diagnostics', window});
      const blob = new Blob([JSON.stringify(result)], {type: 'application/json'});
      const url = URL.createObjectURL(blob);
      try {
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = `heima-diagnostics-${window}-${result.generated_at.replaceAll(':', '-')}.json`;
        document.body.appendChild(anchor);
        try { anchor.click(); } finally { anchor.remove(); }
      } finally { URL.revokeObjectURL(url); }
      this._showToast();
    } catch { this._diagnosticsError = true; }
    finally { this._diagnosticsBusy = false; }
  }

  async _loadSetupProgress() {
    if (!this.hass || !(this._session?.roles || []).includes('administrator')) return;
    try {
      const kinds = ['room', 'opening', 'sensor', 'actuator', 'fusion_rule', 'person', 'reaction'];
      const responses = await Promise.all(kinds.map(object_kind =>
        this.hass.callWS({type: 'heima/v3/objects/list', object_kind})));
      this._setupStep = setupStep(Object.fromEntries(kinds.map((kind, i) =>
        [kind, responses[i].objects])), this._goalsSkipped, this._devicesContinued);
      if (this._setupActive && this._setupStep) this._navigate(setupSection(this._setupStep));
      if (!this._setupStep) this._setupActive = false;
    } catch { this._setupStep = undefined; }
  }

  _startSetup() {
    if (!this._setupStep) return;
    this._setupActive = true;
    this._navigate(setupSection(this._setupStep));
  }

  _skipGoals() {
    this._goalsSkipped = true;
    return this._loadSetupProgress();
  }

  _continueDevices() {
    this._devicesContinued = true;
    return this._loadSetupProgress();
  }

  async _loadGoals() {
    if (!this.hass || !this._session?.roles?.includes('administrator') ||
      !['automations', 'devices'].includes(this._address.section) ||
      this._baseGeneration === undefined) return;
    const serial = ++this._goalsSerial;
    const pendingRooms = new Set(this._edits.filter(edit => edit.object_kind === 'reaction' &&
      edit.operation === 'add' && edit.payload?.subject?.scope === 'room')
      .map(edit => edit.payload.subject.room_id));
    const rooms = this._activeGoalRooms().filter(room =>
      this._address.section === 'automations' || pendingRooms.has(room.id));
    try {
      const results = await Promise.all(rooms.map(room => this.hass.callWS({
        type: 'heima/v3/goals/list', room_id: room.id,
        change_set: changeSet(this._baseGeneration, this._edits)})));
      if (serial === this._goalsSerial) {
        this._goalsByRoom = Object.fromEntries(rooms.map((room, i) => [room.id, results[i]]));
        this._goalsError = false;
      }
    } catch { if (serial === this._goalsSerial) this._goalsError = true; }
  }

  _chooseGoal(roomId, goal) {
    this._goalPlace = {scope: 'room', room_id: roomId, zone_id: null, room_ids: null};
    const descriptor = this._descriptors.find(item =>
      item.reaction_descriptor_id === goal.reaction_descriptor_id && item.version === goal.version);
    if (!descriptor) return;
    const configuration = structuredClone(goal.configuration);
    const guardProfileId = configuration.canonical_descriptor_configuration.guard_profile_id;
    const profiles = candidateObjects('guard_profile', this._items, this._edits);
    const profileExists = profiles.some(profile => profile.id === guardProfileId);
    if (!profileExists) {
      this._edits = putEdit(this._edits, makeEdit('guard_profile', guardProfileId, {
        guard_profile_id: guardProfileId,
        subject: {scope: 'room', room_id: roomId, zone_id: null, room_ids: null},
        bindings: goal.required_guard_bindings,
      }));
    }
    this._startDraft('reaction', descriptor, null, false, configuration);
    this._goalStep = 1;
    this._goalCheckedPairs = {};
    this._goalCheckedSensors = {};
    this._goalAddSensorStep = null;
    this._draft = {...this._draft,
      goalLabel: this._t(goal.label_key),
      goalKey: `${roomId}\0${goal.reaction_descriptor_id}\0${goal.version}\0${goal.preset_id ?? ''}`,
      goal: goal, stagedEditKeys: !profileExists
        ? [`guard_profile\0${guardProfileId}`] : []};
    this._setDraftPayload('/subject', this._draft.payload);
    this._draft = {...this._draft, touchedPaths: []};
    const changeGroupId = this._draft.changeGroupId;
    this._changeGroups ||= [];
    this._changeGroups = this._changeGroups.map(group => group.id === changeGroupId
      ? {...group, type: 'goal', section: 'automations'} : group);
    this._recordChangeGroup(changeGroupId, this._edits.filter(edit =>
      this._draft.stagedEditKeys.includes(this._goalEditKey(edit))), {draft: structuredClone(this._draft)});
    this._openGoalDraft = this._draft;
    this._setGoalAddress();
  }

  _goalStepTokens(draft = this._draft?.goalLabel ? this._draft : this._openGoalDraft) {
    if (!draft?.goalLabel) return ['goal'];
    const needs = draft.otherAutomation ? [] : this._goalStepNeeds(draft);
    return ['goal', ...(draft.otherAutomation ? ['settings'] : needs.map(need =>
      need.kind === 'channel' ? this._goalNeedMember(need, draft).action_intent
        : need.fact_ref?.fact_type || 'fact_type')),
    'conditions', 'review'];
  }

  _firstIncompleteGoalStep() {
    const draft = this._draft?.goalLabel ? this._draft : this._openGoalDraft;
    if (!draft) return 0;
    if (draft.otherAutomation) return draft.guardCapabilities ? 2 : 1;
    const index = this._goalStepNeeds(draft).findIndex(need => !this._goalStepDone(need, draft));
    if (index >= 0) return index + 1;
    return this._goalStepNeeds(draft).length + 1;
  }

  _setGoalAddress() {
    if (!this._draft?.goalLabel) return;
    const step = this._goalStepTokens()[this._goalStep] || 'goal';
    const path = addressFor('automations', 'goal', undefined, {
      room: this._draft.payload.subject?.room_id, step});
    const current = new URL(window.location.href, 'http://heima.local');
    if (`${current.pathname}${current.search}` !== path) {
      window.history?.replaceState?.({}, '', path);
      this._address = parseAddress(path);
    }
  }

  _goalPlaceKey(place) {
    return place?.scope === 'room' ? `room:${place.room_id}`
      : place?.scope === 'zone' ? `zone:${place.zone_id}` : place?.scope || '';
  }

  _goalPlaceName(place) {
    if (place?.scope === 'room') return this._roomName(place.room_id);
    if (place?.scope === 'zone') return this._objectName('zone',
      candidateObjects('zone', this._items, this._edits)
        .find(item => item.id === place.zone_id)?.definition, place.zone_id);
    return this._t('goal_whole_house');
  }

  _selectGoalPlace(place) {
    if (this._openGoalDraft && this._goalPlaceKey(place) !==
      this._goalPlaceKey(this._openGoalDraft.payload.subject)) {
      this._goalPrompt = {kind: 'switch', place};
      return;
    }
    this._goalPlace = place;
  }

  _selectGoalChoice(choice) {
    const key = choice.goal ? `${choice.roomId}\0${choice.goal.reaction_descriptor_id}\0${
      choice.goal.version}\0${choice.goal.preset_id ?? ''}` : `other\0${choice.descriptor.reaction_descriptor_id}\0${
      choice.descriptor.version}\0${this._goalPlaceKey(choice.place)}`;
    if (this._openGoalDraft) {
      if (this._openGoalDraft.goalKey === key) return;
      this._goalPrompt = {kind: 'switch', choice: {...choice, key}};
      return;
    }
    this._startGoalChoice({...choice, key});
  }

  _startGoalChoice(choice) {
    if (choice.goal) this._chooseGoal(choice.roomId, choice.goal);
    else {
      this._startDraft('reaction', choice.descriptor, null, false);
      const placeId = choice.place.scope === 'room' ? choice.place.room_id
        : choice.place.scope === 'zone' ? choice.place.zone_id : 'casa';
      const reactionId = nextId(`${placeId}_${choice.descriptor.reaction_descriptor_id.replaceAll('.', '_')}`,
        new Set(candidateObjects('reaction', this._items, this._edits).map(item => item.id)));
      const payload = {...this._draft.payload, reaction_id: reactionId,
        subject: structuredClone(choice.place)};
      this._draft = {...this._draft, payload,
        goalLabel: this._t(choice.descriptor.label_key) || this._t('kind.reaction'),
        goalKey: choice.key, otherAutomation: true, stagedEditKeys: [],
        touchedPaths: ['/subject']};
      const changeGroupId = this._draft.changeGroupId;
      this._changeGroups ||= [];
      this._changeGroups = this._changeGroups.map(group => group.id === changeGroupId
        ? {...group, type: 'goal', section: 'automations'} : group);
      this._goalStep = 1;
      this._openGoalDraft = this._draft;
      this._setGoalAddress();
      this._validateDraft();
    }
  }

  _newGoal() {
    if (this._openGoalDraft) { this._goalPrompt = {kind: 'reopen'}; return; }
    this._navigate('automations', 'goal');
  }

  _reopenGoal() {
    this._goalPrompt = null;
    this._goalStep = this._firstIncompleteGoalStep();
    this._navigate('automations', 'goal');
    this._setGoalAddress();
  }

  _goalEditKey(edit) { return `${edit.object_kind}\0${edit.object_id}`; }

  _rememberGoalEdit(edit) {
    const root = this._draft?.goalLabel ? this._draft
      : this._nestedStack?.[0]?.consumer?.goalLabel ? this._nestedStack[0].consumer
        : this._producerFlow?.consumer?.goalLabel ? this._producerFlow.consumer : null;
    if (!root) return;
    const stagedEditKeys = [...new Set([...(root.stagedEditKeys || []), this._goalEditKey(edit)])];
    const updatedRoot = {...root, stagedEditKeys};
    this._recordChangeGroup(updatedRoot.changeGroupId, [edit], {draft: structuredClone(updatedRoot)});
    if (root === this._draft) this._draft = updatedRoot;
    if (this._nestedStack?.length) {
      this._nestedStack = this._nestedStack.map(level => level.consumer === root
        ? {...level, consumer: updatedRoot} : level);
      this._syncNestedFlows();
    }
    this._openGoalDraft = updatedRoot;
  }

  async _discardOpenGoal() {
    const goal = this._openGoalDraft;
    if (!goal) return;
    this._changeGroups ||= [];
    let group = this._changeGroups.find(item => item.id === goal.changeGroupId);
    if (!group) {
      const keys = new Set(goal.stagedEditKeys || []);
      group = {id: 'open-goal', type: 'goal', editKeys: this._edits
        .filter(edit => keys.has(this._goalEditKey(edit))).map(changeEditKey)};
    }
    await this._discardChangeGroup(group);
    this._openGoalDraft = null;
    this._draft = null;
    this._draftNeeds = [];
    this._goalStep = 0;
  }

  async _confirmGoalPrompt() {
    const prompt = this._goalPrompt;
    if (!prompt) return;
    try { await this._discardOpenGoal(); }
    catch { this._validationUnavailable = true; return; }
    this._goalPrompt = null;
    if (prompt.kind === 'reopen_group') {
      await this._reopenChangeGroup(prompt.group);
    } else if (prompt.choice) {
      this._goalPlace = prompt.choice.place || {scope: 'room', room_id: prompt.choice.roomId,
        zone_id: null, room_ids: null};
      this._selectGoalChoice(prompt.choice);
    } else {
      this._navigate('automations', 'goal');
      this._goalPlace = prompt.place || null;
    }
  }

  _setAuthorityPerson(id, checked) {
    const selected = new Set(this._authoritySelection || []);
    if (checked) selected.add(id); else selected.delete(id);
    this._authoritySelection = [...selected];
    this._pendingAction = null;
  }

  _setDisposition(grant, value) {
    this._dispositionChoices = {...this._dispositionChoices,
      [`${grant.reaction_id}\0${grant.granted_by}`]: value};
  }

  _prepareAction(action, item = null) {
    const authority = this._overview?.consent_authority;
    const selected = this._authoritySelection || [];
    const dispositions = action === 'stage_authority'
      ? requiredDispositions(authority, selected, this._dispositionChoices) : null;
    if (action === 'stage_authority' && dispositions === null) return;
    const operationId = crypto.randomUUID();
    this._pendingAction = {action, item, command: immediateCommand(
      action, item, authority, selected, dispositions, operationId)};
    this._actionError = null;
  }

  _prepareGroupAction(action, members) {
    const commands = members.filter(item => this._canOfferAction(action, item)).map(item => ({
      member: item, command: immediateCommand(action, item, null, null, null, crypto.randomUUID())}));
    this._pendingAction = {action, members, commands, results: null};
    this._actionError = null;
  }

  _canOfferAction(action, item) {
    const roles = this._session?.roles || [];
    const isAdmin = roles.includes('administrator');
    if (action === 'promote') return isAdmin && canPromote(item);
    if (action === 'disable') return isAdmin && canDisable(item);
    const canConsent = roles.includes('resident') && this._session?.consent_authority;
    const grants = this._overview?.consent_authority?.current_grants || [];
    return action === 'revoke' && canConsent && canRevoke(item) &&
      (!isAdmin || grants.some(grant => grant.reaction_id === item.reaction_id));
  }

  async _confirmAction() {
    if (!this._pendingAction || this._pendingAction.results || this._busyAction) return;
    this._busyAction = true;
    this._actionError = null;
    if (this._pendingAction.members) {
      const pending = this._pendingAction;
      const results = [];
      for (const {member, command} of pending.commands) {
        try {
          const result = await this.hass.callWS(command);
          results.push({reaction_id: member.reaction_id, outcome: result.outcome,
            code: (result.rejection_codes || []).join(', ')});
        } catch (error) {
          results.push({reaction_id: member.reaction_id, outcome: 'rejected',
            code: error.code || 'action_failed'});
        }
      }
      this._pendingAction = {...pending, results};
      this._busyAction = false;
      await this._loadPanelReads();
      return;
    }
    try {
      const result = await this.hass.callWS(this._pendingAction.command);
      if (result.outcome !== 'applied' && result.outcome !== 'idempotent_replay') {
        this._actionError = (result.rejection_codes || []).join(', ') || result.outcome;
        this._pendingAction = null;
        await this._loadPanelReads();
        return;
      }
      this._pendingAction = null;
      this._authoritySelection = null;
      this._dispositionChoices = {};
      this._showToast();
      await this._loadSession();
      await this._loadPanelReads();
    } catch (error) { this._actionError = error.code || 'action_failed'; }
    finally { this._busyAction = false; }
  }

  _isFirstStartPeopleStep() {
    return this._address.section === 'people' && this._setupActive && this._setupStep === 'people';
  }

  async _loadObjects() {
    this._suggestionSelection = [];
    this._suggestions = [];
    const roles = this._session?.roles || [];
    const kinds = formKinds[this._address.section];
    if (!this.hass || !roles.includes('administrator') || !kinds) {
      ++this._loadSerial;
      this._selected = null;
      this._suggestions = [];
      return;
    }
    const serial = ++this._loadSerial;
    this._dataError = false;
    this._loadingData = true;
    try {
      const loadedKinds = this._isFirstStartPeopleStep() ? [...kinds, 'recipient'] : kinds;
      const listedKinds = [...new Set([...loadedKinds, 'room', 'zone', 'opening', 'sensor', 'fusion_rule',
        'actuator', 'derivation_exclusion', 'reconciliation_hold',
        ...(this._address.section === 'devices' ? ['reaction'] : [])])];
      const responses = await Promise.all(listedKinds.map(object_kind =>
        this.hass.callWS({type: 'heima/v3/objects/list', object_kind})));
      const schemas = await Promise.all(loadedKinds.filter(kind => kind !== 'reaction').map(object_kind =>
        this.hass.callWS({type: 'heima/v3/forms/schema', object_kind})));
      const suggestions = await this.hass.callWS({type: 'heima/v3/suggestions/list',
        show_dismissed: this._showDismissed,
        ...(this._edits.length ? {change_set: {base_composed_generation_id: this._baseGeneration,
          edits: this._edits}} : {})});
      const descriptors = this._address.section === 'automations'
        ? (await this.hass.callWS({type: 'heima/v3/reactions/descriptors'})).descriptors : [];
      const areas = await this.hass.callWS({type: 'config/area_registry/list'}).catch(() => []);
      const persons = ['people', 'notifications'].includes(this._address.section)
        ? await this.hass.callWS({type: 'person/list'}) : null;
      const users = this._address.section === 'people'
        ? await this.hass.callWS({type: 'config/auth/list'}).catch(() => []) : [];
      if (serial !== this._loadSerial) return;
      const generation = commonGeneration(responses);
      if (suggestions.composed_generation_id !== generation) throw new Error('Stale suggestion query');
      if (!this._edits.length) this._baseGeneration = generation;
      this._items = Object.fromEntries(listedKinds.map((kind, index) => [kind, responses[index].objects]));
      this._formSchemas = Object.fromEntries(schemas.map(schema => [schema.object_kind, schema]));
      this._suggestions = suggestions.suggestions;
      this._descriptors = descriptors;
      this._haAreas = areas;
      this._haPersons = persons ? [...(persons.storage || []), ...(persons.config || [])] : [];
      this._haUsers = Array.isArray(users) ? users : users.users || [];
      this._selected = null;
      if (this._address.id) {
        const result = await this.hass.callWS({type: 'heima/v3/objects/get',
          object_kind: this._address.type, object_id: this._address.id});
        if (result.composed_generation_id !== generation) throw new Error('Stale object query');
        if (serial === this._loadSerial) {
          this._selected = result.object;
          this._renameName = result.object?.definition?.display_name ?? '';
          this._renameGroup = result.object?.definition?.group_label ?? '';
        }
      }
    } catch {
      if (serial === this._loadSerial) this._dataError = true;
    } finally {
      if (serial === this._loadSerial) this._loadingData = false;
    }
  }

  _startDraft(kind, descriptor = null, variant = null, loadDraftNeed = true, resolvedPayload = null) {
    if (!this._nestedStack?.length && !this._deviceFlow?.consumer) this._deviceFlow = null;
    this._addedToConsumer = null;
    const schema = this._formSchemas[kind];
    const payload = resolvedPayload || (schema ? payloadFromSchema(schema) : newPayload(kind, descriptor, variant));
    if (!payload) return;
    const parentGroupId = this._consumerChangeGroupId();
    const changeGroupId = parentGroupId || this._newChangeGroup('object', {
      objectKind: kind, section: this._sectionForKind(kind)});
    this._draft = {kind, id: '', payload, descriptor, schema, changeGroupId,
      templateChoice: schema?.templates?.length ? '' : null, touchedPaths: [], saveAttempted: false};
    this._errors = [];
    this._validationUnavailable = false;
    this._revealDraft();
    if (loadDraftNeed) this._loadDraftNeed();
  }

  _startGroupMember(group) {
    this._deviceFlow = null;
    const saved = group.members.map(member => (this._items.reaction || []).find(item =>
      item.object_id === member.reaction_id));
    if (saved.some(item => !item)) return;
    const payload = addMemberDraft(saved);
    if (!payload) return;
    const descriptor = this._descriptors.find(item => item.reaction_descriptor_id ===
      payload.reaction_descriptor_id && item.version === payload.reaction_descriptor_version);
    const changeGroupId = this._newChangeGroup('object', {objectKind: 'reaction',
      section: 'automations'});
    this._draft = {kind: 'reaction', id: '', payload, descriptor, schema: null, changeGroupId,
      touchedPaths: [], saveAttempted: false};
    this._errors = [];
    this._validationUnavailable = false;
    this._revealDraft();
    this._loadDraftNeed();
  }

  _startVariant(source) {
    const descriptor = this._descriptors.find(item =>
      item.reaction_descriptor_id === source.definition.reaction_descriptor_id &&
      item.version === source.definition.reaction_descriptor_version);
    if (!descriptor?.optional_direct_axes?.length || source.authored === false) return;
    const groupLabel = source.definition.group_label || source.definition.display_name ||
      (this._overview?.automations || []).find(item => item.reaction_id === source.object_id)
        ?.display_name ||
      this._objectName('reaction', source.definition, source.object_id);
    const payload = variantDraft(source, groupLabel,
      (this._items.reaction || []).map(item => item.object_id).concat(
        this._edits.filter(edit => edit.object_kind === 'reaction').map(edit => edit.object_id)));
    const included = payload.canonical_descriptor_configuration.canonical_envelope.axes;
    this._draft = {kind: 'reaction', id: '', payload, descriptor, schema: null,
      changeGroupId: this._newChangeGroup('object', {objectKind: 'reaction', section: 'automations'}),
      variantSource: source, variantAxis: null, variantReplaceSource: true,
      touchedPaths: [], saveAttempted: false};
    if (included.length === 1) this._setVariantAxis(included[0].slot_id);
    this._errors = [];
    this._preview = null;
    this._validationUnavailable = false;
    this._revealDraft();
    this._loadDraftNeed();
  }

  _variantSourceEdit(draft) {
    if (!draft.variantSource) return null;
    const source = draft.variantSource;
    const sourcePayload = structuredClone(unwrap(source.definition));
    const sourceChoices = this._whenChoices({payload: sourcePayload});
    const choices = this._whenChoices(draft);
    const selected = this._whenAxes(draft).find(axis => axis.slot_id === draft.variantAxis);
    if (selected && sourceChoices[selected.slot_id] == null && draft.variantReplaceSource &&
      choices[selected.slot_id] != null) {
      sourcePayload.canonical_descriptor_configuration.canonical_envelope = scenarioEnvelope(
        draft.descriptor, {...sourceChoices, [selected.slot_id]: !choices[selected.slot_id]});
      sourcePayload.group_label = draft.payload.group_label;
      if (!sourcePayload.display_name) sourcePayload.display_name = scenarioName(
        draft.payload.group_label, draft.descriptor,
        {...sourceChoices, [selected.slot_id]: !choices[selected.slot_id]}, key => this._t(key));
      return savedEdit(source, 'replace', sourcePayload);
    }
    return !sourcePayload.group_label
      ? {...reactionRenameEdit(source, sourcePayload.display_name || ''),
        payload: {display_name: sourcePayload.display_name,
          group_label: draft.payload.group_label}}
      : null;
  }

  _setGroupMode(enabled) {
    const heading = this._draft.goalLabel ? `${this._draft.goalLabel} · ${this._roomName(
      this._draft.payload.subject.room_id)}` : this._draft.payload.display_name || '';
    this._draft = {...this._draft, groupCreate: enabled,
      groupBaseId: enabled ? this._draft.groupBaseId || this._draft.payload.reaction_id : '',
      memberNames: enabled ? this._draft.memberNames || [] : [],
      payload: {...this._draft.payload,
        group_label: enabled ? this._draft.payload.group_label || heading : null}};
    this._errors = [];
  }

  _groupChoice() {
    const draft = this._draft;
    const members = draft?.payload?.canonical_descriptor_configuration?.bundle || [];
    const count = members.filter(member => member.actuator_id).length;
    const show = draft?.kind === 'reaction' && !!draft.descriptor && !draft.current && count >= 2;
    const path = draft?.payload?.canonical_descriptor_configuration?.timing_path_id;
    const forced = show && (draft.descriptor.max_actuation_members === 1 ||
      draft.descriptor.single_member_timing_paths?.includes(path));
    return {show, forced};
  }

  _syncGroupChoice() {
    if (!this._draft.descriptor) return;
    const {show, forced} = this._groupChoice();
    if (!show) {
      if (this._draft.groupCreate) this._setGroupMode(false);
      return;
    }
    if (forced || this._draft.groupCreate === undefined) this._setGroupMode(true);
    if (this._draft.groupCreate && !this._draft.groupBaseId && this._draft.payload.reaction_id)
      this._draft = {...this._draft, groupBaseId: this._draft.payload.reaction_id};
  }

  _revealDraft() {
    if (!this.isConnected) return;
    this.updateComplete.then(() => {
      const page = this.renderRoot.querySelector('main .form-card');
      page?.scrollIntoView({block: 'start'});
      page?.querySelector('input, select, textarea, ha-entity-picker, ha-area-picker, ha-device-picker, ha-generic-picker, button')?.focus();
    });
  }

  _startSuggestion(suggestion) {
    this._addedToConsumer = null;
    const payload = suggestionPayload(suggestion);
    let current = null;
    if (suggestion.operation === 'replace') {
      const objectId = suggestion.definition.ha_person_id;
      const listed = (this._items.person || []).find(item => item.object_id === objectId);
      if (!listed) return;
      current = {...listed, fingerprint: suggestion.expected_fingerprint};
    }
    const changeGroupId = this._consumerChangeGroupId() || this._newChangeGroup('suggestion', {
      objectKind: suggestion.object_kind, section: this._sectionForKind(suggestion.object_kind)});
    this._draft = {kind: suggestion.object_kind, id: '', payload, current, changeGroupId,
      decisionBaseline: structuredClone(payload),
      requiredDecisions: suggestion.required_decisions || [], question: suggestion.question
        ? suggestion.question : null,
      questionAnswer: suggestion.question ? '' : null, suggestion,
      schema: this._formSchemas[suggestion.object_kind]};
    this._errors = [];
    this._validationUnavailable = false;
    this._revealDraft();
  }

  _toggleSuggestion(suggestion, checked) {
    const key = `${suggestion.key.source}\0${suggestion.key.source_id}`;
    const selected = new Set(this._suggestionSelection);
    if (checked) selected.add(key); else selected.delete(key);
    this._suggestionSelection = [...selected];
  }

  _isSuggestionStaged(suggestion) {
    return suggestionStaged(suggestion, this._edits);
  }

  _takenSuggestionIds(kind) {
    return new Set([...(this._items[kind] || []).map(item => item.object_id),
      ...this._edits.filter(edit => edit.object_kind === kind).map(edit => edit.object_id)]);
  }

  _chooseTemplate(templateId) {
    const draft = this._draft;
    this._draft = {...draft, payload: payloadFromSchema(draft.schema), templateChoice: templateId,
      templateEntityId: '', templateError: null, templateLoading: false,
      suggestion: null, requiredDecisions: [], confirmedDecisions: [], question: null,
      questionAnswer: null, idEdited: false, factTypeEdited: false};
    this._errors = [];
    this._validationUnavailable = false;
  }

  async _prefillTemplateEntity(entityId) {
    const draft = this._draft;
    const templateId = draft.templateChoice;
    this._draft = {...draft, templateEntityId: entityId, templateError: null,
      templateLoading: Boolean(entityId), payload: payloadFromSchema(draft.schema),
      suggestion: null, requiredDecisions: [], confirmedDecisions: [], question: null,
      questionAnswer: null};
    this._errors = [];
    if (!entityId) return;
    const pendingIds = new Set(this._edits.filter(edit => edit.object_kind === draft.kind &&
      edit.operation === 'add').map(edit => edit.object_id));
    try {
      const prefill = await this.hass.callWS({type: 'heima/v3/forms/template_prefill',
        template_id: templateId, entity_id: entityId});
      if (this._draft.templateChoice !== templateId || this._draft.templateEntityId !== entityId) return;
      let payload = structuredClone(prefill.definition);
      const id = objectIdFor(draft.kind, payload);
      if (pendingIds.has(id)) payload = rederiveSuggestionId(prefill, payload, pendingIds,
        false, false, undefined, this._suggestionSlot(prefill));
      if (this._producerFlow?.step === 'sensor') {
        const subject = this._producerFlow.consumer.payload.subject;
        if (this._producerFlow.requirement.location_kinds.includes(subject?.scope)) {
          payload.where = structuredClone(subject);
          payload = rederiveSuggestionId(prefill, payload, this._takenSuggestionIds('sensor'),
            false, false, undefined, this._suggestionSlot(prefill));
        }
        if (this._producerFlow.requirement.fact_type &&
          (!this._producerFlow.requirement.fusion || this._draft.templateChoice === 'layer2.boolean_state'))
          payload.fact_type = this._producerFlow.requirement.fact_type;
      }
      if (this._draft.deviceFlow === true && this._deviceFlow?.kind === 'sensor') {
        payload.where = structuredClone(this._deviceFlow.consumer.payload.subject);
        payload = rederiveSuggestionId(prefill, payload, this._takenSuggestionIds('sensor'),
          false, false, undefined, this._suggestionSlot(prefill));
      }
      const decisions = (prefill.required_decisions || []).filter(path => path !== '/where' &&
        !(this._producerFlow?.step === 'sensor' && !this._producerFlow.requirement.fusion &&
          path === '/fact_type'));
      const producerDecisions = payload.where?.scope === 'room' && payload.where.room_id ||
        payload.where?.scope === 'casa' || payload.where?.scope === 'zone' && payload.where.zone_id ||
        payload.where?.scope === 'room_group' && payload.where.room_ids?.length
        ? decisions : [...decisions, '/where'];
      this._draft = {...this._draft, payload, suggestion: prefill,
        decisionBaseline: structuredClone(payload),
        requiredDecisions: producerDecisions,
        question: prefill.question || null, questionAnswer: prefill.question ? '' : null,
        templateLoading: false};
      this._validateDraft();
    } catch (error) {
      if (this._draft.templateChoice === templateId && this._draft.templateEntityId === entityId) {
        const reason = ['template_not_applicable.entity_missing',
          'template_not_applicable.rule_mismatch'].includes(error.message)
          ? error.message : 'template_not_applicable';
        this._draft = {...this._draft, templateLoading: false, templateError: this._t(reason)};
      }
    }
  }

  _startSuggestionQueue(suggestions) {
    const [first, ...queue] = suggestions;
    this._startSuggestion(first);
    if (this._draft) this._draft = {...this._draft, suggestionQueue: queue};
  }

  async _dismissSuggestion(suggestion, restore = false) {
    try {
      await this.hass.callWS({type: `heima/v3/suggestions/${restore ? 'restore' : 'dismiss'}`,
        key: suggestion.key, operation_id: crypto.randomUUID()});
      await this._loadObjects();
    } catch { this._dataError = true; }
  }

  async _dismissAllSuggestions(suggestions) {
    try {
      for (const suggestion of suggestions.filter(item => !item.dismissed)) {
        await this.hass.callWS({type: 'heima/v3/suggestions/dismiss',
          key: suggestion.key, operation_id: crypto.randomUUID()});
      }
      await this._loadObjects();
    } catch { this._dataError = true; }
  }

  _suggestionEntityId(suggestion) {
    return suggestion.object_kind === 'sensor'
      ? suggestion.definition.binding?.entity_id : suggestion.definition.entity_id;
  }

  _suggestionTitle(suggestion) {
    const name = suggestion.definition.display_name ||
      (suggestion.key.source === 'floor'
        ? this._t('suggestion.floor_zone', {level: suggestion.key.source_id})
        : this._entityName(this._suggestionEntityId(suggestion)) ||
          this._suggestionEntityId(suggestion) || suggestion.key.source_id);
    return `${this._t(`kind.${suggestion.object_kind}`)} · ${name}`;
  }

  _suggestionSummary(suggestion) {
    const {source} = suggestion.key;
    const definition = suggestion.definition;
    const language = this.hass?.locale?.language || 'en';
    const objectLabel = (kind, id) => referenceLabel({reference: kind}, id, '',
      this._items, this._edits, key => this._t(key), language,
      (kind, definition) => this._objectName(kind, definition, ''));
    if (source === 'ha_label' || source === 'floor') return new Intl.ListFormat(language).format(
      (definition.room_ids || []).map(id => objectLabel('room', id)));
    if (['discovery_entity', 'device_sibling', 'actuator_entity'].includes(source)) {
      const id = this._suggestionEntityId(suggestion);
      return [this._entityName(id) || id,
        suggestion.template_id ? this._t(`template.${suggestion.template_id}`) : '',
        suggestion.suggested_location ? locationLabel(suggestion.suggested_location,
          objectLabel, key => this._t(key), language) : ''].filter(Boolean).join(' · ');
    }
    if (source === 'person_user') return [this._haPersons.find(person =>
      person.id === definition.ha_person_id)?.name || definition.display_name || suggestion.key.source_id,
    this._haUsers.find(user => user.id === definition.ha_user_id)?.name ||
      definition.ha_user_id].filter(Boolean).join(' · ');
    return '';
  }

  _renderSuggestions(section) {
    const registeredDevices = new Set(['sensor', 'actuator'].flatMap(kind =>
      (this._items[kind] || []).map(item => item.definition?.device_id).filter(Boolean)));
    const groups = suggestionGroups(this._suggestions, section, registeredDevices);
    if (!['house', 'devices', 'people'].includes(section)) return '';
    if (section === 'devices') return html`<ha-card><section class="suggestions">
      <h3>${this._t('suggestions')}</h3>
      <label class="suggestion-toggle"><ha-checkbox aria-label=${this._t('show_dismissed')}
        .checked=${this._showDismissed}
        @change=${event => { this._showDismissed = event.target.checked; this._loadObjects(); }}></ha-checkbox>
        ${this._t('show_dismissed')}</label>
      ${groups.length ? groups.map(group => this._renderDeviceSuggestionGroup(group))
        : html`<p class="hint">${this._t('no_suggestions')}</p>`}</section></ha-card>`;
    return html`<ha-card><section class="suggestions"><h3>${this._t('suggestions')}</h3>
      <label class="suggestion-toggle"><ha-checkbox aria-label=${this._t('show_dismissed')}
        .checked=${this._showDismissed}
        @change=${event => { this._showDismissed = event.target.checked; this._loadObjects(); }}></ha-checkbox>
        ${this._t('show_dismissed')}</label>
      ${section === 'house' && this._showDismissed ?
        (this._items.derivation_exclusion || []).map(item => html`<div class="suggestion">
          <strong>${item.definition.key.source === 'ha_area'
            ? this._haAreas?.find(area => area.area_id === item.definition.key.source_id)?.name ||
              item.definition.key.source_id : item.definition.key.source_id}</strong>
          <p>${this._t('excluded_derived_object')}</p>
          <ha-button @click=${() => this._restoreExclusion(item)}>${this._t('restore_suggestion')}</ha-button>
        </div>`) : ''}
      ${groups.length ? groups.map(group => html`<article class="suggestion-group">
        ${group.key.startsWith('room:') ? html`<h4>${this._t('suggested_room',
          {id: this._roomName(group.key.split(':')[1])})}</h4>` : group.key.startsWith('device:')
          ? html`<h4>${this._t('suggested_device', {id: group.key.slice('device:'.length)})}</h4>`
          : group.key.startsWith('actuator:') ? html`<h4>${this._t('suggested_actuator_group', {
            room: this._roomName(group.items[0].suggested_location?.room_id || '')})}</h4>` : ''}
        ${group.items.map(suggestion => html`<div class="suggestion">
          ${((group.key.startsWith('actuator:') ||
            (group.key.startsWith('room:') && group.key.endsWith(':sensor') &&
              suggestion.key.source === 'discovery_entity' &&
              (suggestion.template_id === 'layer2.occupancy_evidence' ||
                suggestion.template_id?.startsWith('layer2.environmental.'))))
            ? html`<ha-checkbox ?disabled=${this._isSuggestionStaged(suggestion)}
              .checked=${this._suggestionSelection.includes(
              `${suggestion.key.source}\0${suggestion.key.source_id}`)}
              aria-label=${this._t('select_suggestion')}
              @change=${event => this._toggleSuggestion(suggestion, event.target.checked)}></ha-checkbox>` : '')}
          <strong>${this._suggestionTitle(suggestion)}</strong>
          <p>${this._suggestionSummary(suggestion)}</p>
          ${(suggestion.required_decisions || []).map(path => html`<p>
            ${this._t('confirm_decision', {field: this._t(`field.${path.split('/').filter(Boolean).at(-1)}`)})}
          </p>`)}
          ${suggestion.question ? html`<p>${this._t(suggestion.question)}</p>` : ''}
          ${suggestion.dismissed ? html`<ha-button class="primary" @click=${() => this._dismissSuggestion(suggestion, true)}>
            ${this._t('restore_suggestion')}</ha-button>` : html`<ha-button
            class="primary"
            ?disabled=${this._isSuggestionStaged(suggestion)}
            @click=${() => this._startSuggestion(suggestion)}>${this._t(this._isSuggestionStaged(suggestion)
              ? 'suggestion_staged' : 'accept_suggestion')}</ha-button><ha-button @click=${() => this._dismissSuggestion(suggestion)}>
            ${this._t('dismiss_suggestion')}</ha-button>`}
        </div>`)}
        ${group.items.length > 1 && (group.key.startsWith('actuator:') ||
          (group.key.startsWith('room:') && group.key.endsWith(':sensor'))) ? (() => {
          const selected = group.items.filter(item => !this._isSuggestionStaged(item) &&
            (group.key.endsWith(':sensor') ? item.key.source === 'discovery_entity' &&
              (item.template_id === 'layer2.occupancy_evidence' ||
                item.template_id?.startsWith('layer2.environmental.')) : true) &&
            this._suggestionSelection.includes(`${item.key.source}\0${item.key.source_id}`));
          return html`<ha-button ?disabled=${selected.length < 2}
            @click=${() => group.key.startsWith('actuator:')
              ? this._startSuggestionBatch(selected) : group.key.endsWith(':sensor')
                ? this._startSensorBatch(selected) : this._startSuggestionQueue(selected)}>
            ${this._t('accept_group', {count: selected.length})}</ha-button>`;
        })() : ''}
      </article>`) : html`<p class="hint">${this._t('no_suggestions')}</p>`}</section></ha-card>`;
  }

  _renderDeviceSuggestionCard(suggestion, selectable = false) {
    return html`<div class="suggestion">
      ${selectable ? html`<ha-checkbox ?disabled=${this._isSuggestionStaged(suggestion)}
        .checked=${this._suggestionSelection.includes(
          `${suggestion.key.source}\0${suggestion.key.source_id}`)}
        aria-label=${this._t('select_suggestion')}
        @change=${event => this._toggleSuggestion(suggestion, event.target.checked)}></ha-checkbox>` : ''}
      <strong>${this._suggestionTitle(suggestion)}</strong>
      <p>${this._suggestionSummary(suggestion)}</p>
      ${(suggestion.required_decisions || []).map(path => html`<p>${this._t('confirm_decision',
        {field: this._t(`field.${path.split('/').filter(Boolean).at(-1)}`)})}</p>`)}
      ${suggestion.question ? html`<p>${this._t(suggestion.question)}</p>` : ''}
      ${suggestion.dismissed ? html`<ha-button class="primary" @click=${() => this._dismissSuggestion(suggestion, true)}
        >${this._t('restore_suggestion')}</ha-button>` : html`<ha-button
        class="primary"
        ?disabled=${this._isSuggestionStaged(suggestion)}
        @click=${() => this._startSuggestion(suggestion)}>${this._t(this._isSuggestionStaged(suggestion)
          ? 'suggestion_staged' : 'accept_suggestion')}</ha-button><ha-button
        @click=${() => this._dismissSuggestion(suggestion)}>${this._t('dismiss_suggestion')}</ha-button>`}
    </div>`;
  }

  _renderDeviceSuggestionGroup(group) {
    const roomId = group.key.startsWith('room:')
      ? group.key.slice('room:'.length) : null;
    const staged = roomId ? this._goalsByRoom?.[roomId]?.staged_reactions || [] : [];
    const pendingIds = new Set(this._edits.filter(edit => edit.object_kind === 'reaction' &&
      edit.operation === 'add' && edit.payload?.subject?.scope === 'room' &&
      edit.payload.subject.room_id === roomId).map(edit => edit.object_id));
    const openKeys = new Set(staged.filter(item => pendingIds.has(item.reaction_id))
      .flatMap(item => item.needs || []).flatMap(need => need.suggestion_keys || [])
      .map(key => `${key.source}\0${key.source_id}`));
    const open = group.items.filter(item => roomId && !item.dismissed &&
      openKeys.has(`${item.key.source}\0${item.key.source_id}`));
    const other = group.items.filter(item => !open.includes(item));
    const selectable = item => !item.dismissed && (item.key.source === 'actuator_entity' ||
      (roomId && item.key.source === 'discovery_entity' &&
        (item.template_id === 'layer2.occupancy_evidence' ||
          item.template_id?.startsWith('layer2.environmental.'))));
    const selected = other.filter(item => selectable(item) &&
      this._suggestionSelection.includes(`${item.key.source}\0${item.key.source_id}`));
    const actuatorBatch = selected.length > 1 && !!selected[0].grouping_key && selected.every(item =>
      item.key.source === 'actuator_entity' && item.grouping_key === selected[0].grouping_key);
    const sensorBatch = roomId && selected.length > 1 && selected.every(item =>
      item.key.source === 'discovery_entity');
    return html`<article class="suggestion-group">
      <h4>${roomId ? this._t('suggested_room', {id: this._roomName(roomId)}) : group.key === 'no-room'
        ? this._t('no_room') : group.key.startsWith('device:')
          ? this._t('suggested_device', {id: group.key.slice(7)}) : ''}</h4>
      ${open.map(item => this._renderDeviceSuggestionCard(item))}
      ${group.key.startsWith('room:') || group.key === 'no-room' ? html`<ha-expansion-panel><summary>${this._t('other_devices_in_room',
        {count: other.filter(item => !item.dismissed).length})}</summary>
        ${other.map(item => this._renderDeviceSuggestionCard(item, selectable(item)))}
        <ha-button ?disabled=${!(actuatorBatch || sensorBatch)} @click=${() => actuatorBatch
          ? this._startSuggestionBatch(selected) : this._startSensorBatch(selected)}
          >${this._t('accept_group', {count: selected.length})}</ha-button>
        <ha-button @click=${() => this._dismissAllSuggestions(other)}
          >${this._t('dismiss_all')}</ha-button></ha-expansion-panel>`
        : other.map(item => this._renderDeviceSuggestionCard(item))}
    </article>`;
  }

  _answerSuggestionQuestion(answer) {
    const channels = answer === 'yes' ? this._draft.suggestion.definition.channels : [];
    this._draft = {...this._draft, questionAnswer: answer,
      payload: {...this._draft.payload, channels: structuredClone(channels)}};
  }

  _confirmSuggestionDecision(path, checked) {
    const confirmed = new Set(this._draft.confirmedDecisions || []);
    if (checked) confirmed.add(path); else confirmed.delete(path);
    this._draft = {...this._draft, confirmedDecisions: [...confirmed]};
  }

  _missingSuggestionDecision() {
    return (this._draft.requiredDecisions || []).find(path =>
      !(this._draft.confirmedDecisions || []).includes(path) && !this._decisionChanged(path));
  }

  _decisionValue(payload, path) {
    return path.slice(1).split('/').reduce((value, part) =>
      value?.[part.replaceAll('~1', '/').replaceAll('~0', '~')], payload);
  }

  _decisionChanged(path) {
    return JSON.stringify(this._decisionValue(this._draft.decisionBaseline, path)) !==
      JSON.stringify(this._decisionValue(this._draft.payload, path));
  }

  _decisionNeedsConfirmation(path) {
    if (this._decisionChanged(path)) return false;
    const value = this._decisionValue(this._draft.payload, path);
    if (value !== null && value !== undefined && value !== '' &&
      (!Array.isArray(value) || value.length)) return true;
    const field = this._draft.schema?.fields.find(item => item.field_path === path);
    return field?.widget === 'variant' && schemaVariantFor(field, value)?.variant === 'null';
  }

  _startSuggestionBatch(suggestions) {
    const first = suggestions[0];
    this._startSuggestion(first);
    if (this._draft) {
      this._draft = {...this._draft, suggestionBatch: suggestions};
      this._changeGroups = this._changeGroups.map(group => group.id === this._draft.changeGroupId
        ? {...group, type: 'batch'} : group);
    }
  }

  _startSensorBatch(suggestions, changeGroupId = null) {
    const sections = ['environmental', 'evidence'].map(kind => {
      const selected = suggestions.filter(item => kind === 'environmental'
        ? item.template_id?.startsWith('layer2.environmental.')
        : item.template_id === 'layer2.occupancy_evidence');
      if (!selected.length) return null;
      return {kind, where: structuredClone(selected[0].suggested_location), confirmed: false,
        rows: selected.map(suggestion => {
          const payload = suggestionPayload(suggestion);
          if (kind === 'evidence') {
            payload.physical_evidence_admission = 'immediate';
            payload.physical_evidence_vacancy = 'required';
          }
          return {suggestion, payload, kind: kind === 'evidence'
            ? suggestion.definition.fact_type?.split('.')[2] || '' : null, confirmed: []};
        })};
    }).filter(Boolean);
    const groupId = changeGroupId || this._newChangeGroup('batch', {section: 'devices'});
    this._draft = {kind: 'sensor', sensorBatch: sections, payload: {}, changeGroupId: groupId,
      schema: this._formSchemas.sensor};
    this._errors = [];
    this._validationUnavailable = false;
    this._revealDraft();
  }

  _setSensorBatchWhere(index, where) {
    const sections = structuredClone(this._draft.sensorBatch);
    sections[index].where = where;
    this._draft = {...this._draft, sensorBatch: sections};
    this._errors = [];
  }

  _setSensorBatchKind(sectionIndex, rowIndex, kind) {
    const sections = structuredClone(this._draft.sensorBatch);
    sections[sectionIndex].rows[rowIndex].kind = kind;
    this._draft = {...this._draft, sensorBatch: sections};
    this._errors = [];
  }

  _setSensorBatchRow(sectionIndex, rowIndex, field, value) {
    const sections = structuredClone(this._draft.sensorBatch);
    sections[sectionIndex].rows[rowIndex].payload[field] = value;
    this._draft = {...this._draft, sensorBatch: sections};
    this._errors = [];
  }

  async _stageSensorBatch() {
    ++this._validateSerial;
    this._draftGroupId();
    const sections = this._draft.sensorBatch;
    const edits = sensorBatchEdits(sections, this._takenSuggestionIds('sensor'),
      this._formSchemas.sensor?.templates || []);
    const missing = [];
    let editIndex = 0;
    const required = (objectId, fieldPath) => missing.push({object_kind: 'sensor',
      object_id: objectId, field_path: fieldPath, code: 'required', params: {}});
    for (const section of sections) {
      const sectionEdits = edits.slice(editIndex, editIndex + section.rows.length);
      editIndex += section.rows.length;
      const whereValid = section.where?.scope === 'room' ? Boolean(section.where.room_id)
        : section.kind === 'environmental' && section.where?.scope === 'casa';
      if (!whereValid || (!section.confirmed && JSON.stringify(section.where) ===
        JSON.stringify(section.rows[0].suggestion.suggested_location))) {
        required(sectionEdits[0].object_id, '/where');
      }
      section.rows.forEach((row, rowIndex) => {
        if (section.kind !== 'evidence') return;
        const objectId = sectionEdits[rowIndex].object_id;
        if (!row.kind.trim()) required(objectId, '/fact_type');
        if (!row.payload.physical_evidence_admission) required(objectId,
          '/physical_evidence_admission');
        for (const path of row.suggestion.required_decisions || []) {
          if (path === '/where' || path === '/physical_evidence_admission' ||
            (path === '/fact_type' && !row.kind.trim())) continue;
          const changed = path === '/fact_type'
            ? row.kind !== row.suggestion.definition.fact_type?.split('.')[2]
            : JSON.stringify(this._decisionValue(row.payload, path)) !==
              JSON.stringify(this._decisionValue(row.suggestion.definition, path));
          if (!changed && !row.confirmed.includes(path)) required(objectId, path);
        }
      });
    }
    if (missing.length) {
      this._errors = missing;
      return;
    }
    try {
      let next = this._edits;
      for (const edit of edits) {
        next = putEdit(next, edit);
        const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit', edit,
          change_set: changeSet(this._baseGeneration, next)});
        if (response.errors.length) { this._errors = response.errors; return; }
      }
      this._edits = next;
      if (this._nestedStack?.at(-1)?.type === 'goal_sensor_batch')
        edits.forEach(edit => this._rememberGoalEdit(edit));
      const goalFlow = this._nestedStack?.at(-1)?.type === 'goal_sensor_batch'
        ? this._nestedStack.at(-1) : null;
      this._recordChangeGroup(this._draft.changeGroupId, edits, goalFlow
        ? {draft: structuredClone(goalFlow.consumer)}
        : {rowEdits: edits.map(changeEditKey), section: 'devices'});
      this._preview = null;
      this._operationId = null;
      this._changeError = null;
      this._draft = goalFlow?.consumer || null;
      if (goalFlow) {
        this._popNested();
        this._goalStep = goalFlow.goalStep + 1;
        this._goalAddSensorStep = null;
        this._goalCheckedSensors = {};
        void this._loadDraftNeed();
      }
      this._errors = [];
      this._validationUnavailable = false;
    } catch { this._validationUnavailable = true; }
  }

  async _stageSuggestionBatch() {
    ++this._validateSerial;
    this._draftGroupId();
    const {suggestionBatch, payload: shared} = this._draft;
    const missingDecision = this._missingSuggestionDecision();
    if (missingDecision) {
      this._errors = [{object_kind: 'actuator', object_id: shared.actuator_id,
        field_path: missingDecision, code: 'required', params: {}}];
      return;
    }
    if (this._draft.question && !this._draft.questionAnswer) return;
    try {
      const edits = actuatorBatchEdits(suggestionBatch, shared, this._takenSuggestionIds('actuator'));
      let next = this._edits;
      for (const edit of edits) {
        next = putEdit(next, edit);
        const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit', edit,
          change_set: changeSet(this._baseGeneration, next)});
        if (response.errors.length) { this._errors = response.errors; return; }
      }
      this._edits = next;
      this._recordChangeGroup(this._draft.changeGroupId, edits, {rowEdits: edits.map(changeEditKey),
        section: this._sectionForKind('actuator')});
      this._preview = null;
      this._operationId = null;
      this._changeError = null;
      this._draft = null;
      this._errors = [];
      this._validationUnavailable = false;
    } catch { this._validationUnavailable = true; }
  }

  _editSelected() {
    this._deviceFlow = null;
    const current = this._selected;
    if (!current) return;
    const descriptor = current.object_kind === 'reaction'
      ? this._descriptors.find(item => item.reaction_descriptor_id ===
        current.definition.reaction_descriptor_id) : null;
    const payload = savedPayload(current.object_kind, current.definition);
    if (!payload) return;
    this._draft = {kind: current.object_kind, id: current.object_id, payload,
      descriptor, current: current.authored === false ? null : current,
      schema: this._formSchemas[current.object_kind]};
    this._errors = [];
    this._validationUnavailable = false;
    this._revealDraft();
  }

  _setId(event) {
    if (this._draft.groupCreate) {
      this._draft = {...this._draft, groupBaseId: event.target.value};
      return;
    }
    const payload = structuredClone(this._draft.payload);
    payload[this._draft.kind === 'reaction' ? 'reaction_id' : 'guard_profile_id'] = event.target.value;
    this._draft = {...this._draft, id: event.target.value, payload,
      touchedPaths: [...new Set([...(this._draft.touchedPaths || []),
        this._draft.kind === 'reaction' ? '/reaction_id' : '/guard_profile_id'])]};
    this._validateDraft();
  }

  _setField(path, raw) {
    if (!this._draft && this._openGroupKey !== null) {
      const group = reactionGroupEntries(this._overview?.automations || [])
        .find(entry => entry.key === this._openGroupKey);
      if (group) this._stageGroupField(group, path, raw);
      return;
    }
    this._setDraftPayload(path, setPayloadField(this._draft.payload, path, raw));
  }

  _setDraftPayload(path, payload) {
    const draft = this._draft;
    const fusionFlow = this._producerFlow?.step === 'fusion' && draft.kind === 'fusion_rule';
    if (path === '/group_label' && draft.variantSource &&
      !(draft.touchedPaths || []).includes('/display_name') && draft.variantAxis &&
      this._whenChoices({payload})[draft.variantAxis] != null) {
      payload.display_name = scenarioName(payload.group_label, draft.descriptor,
        this._whenChoices({payload}), key => this._t(key));
    }
    const idEdited = draft.idEdited || path === `/${draft.kind}_id` ||
      (fusionFlow && path === '/fusion_id');
    const factTypeEdited = draft.factTypeEdited || path === '/fact_type';
    const producesEdited = draft.producesEdited || (fusionFlow && path === '/produces');
    if (fusionFlow && (path === '/where' || path.startsWith('/where/')) &&
      JSON.stringify(payload.where) !== JSON.stringify(draft.payload.where)) {
      const prefill = this._fusionProducerPrefill(payload.where);
      if (!idEdited) payload.fusion_id = prefill.fusion_id;
      if (!this._producerFlow.requirement.fact_type && !producesEdited)
        payload.produces = prefill.produces;
    }
    if (draft.suggestion && !draft.suggestionBatch &&
      (path === '/where' || path.startsWith('/where/')) &&
      JSON.stringify(payload.where) !== JSON.stringify(draft.payload.where)) {
      payload = rederiveSuggestionId(draft.suggestion, payload,
        this._takenSuggestionIds(draft.kind), idEdited, factTypeEdited,
        undefined, this._suggestionSlot(draft.suggestion));
    }
    if (fusionFlow && (path === '/where' || path.startsWith('/where/') || path === '/produces'))
      payload.inputs[1] = {fact_type: payload.produces, where: structuredClone(payload.where),
        previous_cycle: true};
    this._draft = {...draft, payload, idEdited, factTypeEdited, producesEdited,
      touchedPaths: [...new Set([...(draft.touchedPaths || []), path])]};
    this._syncGroupChoice();
    this._validateDraft();
  }

  _unionKinds(path) {
    if (path === '/interpretation') return ['mapping_interpretation', 'numeric_interpretation', 'bucket_interpretation'];
    if (path === '/strategy') return ['formula_strategy'];
    if (path === '/binding') return ['state_read_binding', 'attribute_read_binding'];
    if (path === '/interpretation/default') return ['no_default'];
    if (path === '/stability') return ['window', 'stability'];
    return [];
  }

  _changeArray(path, index) {
    const draft = structuredClone(this._draft);
    const parts = path.slice(1).split('/');
    let items = draft.payload;
    for (const part of parts) items = items[part];
    if (index === null) items.push(structuredClone(items[0]));
    else {
      items.splice(index, 1);
      if (draft.groupCreate && path === '/canonical_descriptor_configuration/bundle')
        draft.memberNames.splice(index, 1);
    }
    this._draft = draft;
    this._syncGroupChoice();
    this._validateDraft();
  }

  async _validateDraft() {
    const draft = this._draft;
    this._loadDraftNeed();
    if (draft?.groupCreate) { this._errors = []; return; }
    const objectId = draft && objectIdFor(draft.kind, draft.payload, draft.id);
    if (!objectId) { this._errors = []; return; }
    const edit = draft.current ? savedEdit(draft.current, 'replace', draft.payload)
      : makeEdit(draft.kind, objectId, draft.payload);
    const sourceEdit = this._variantSourceEdit(draft);
    const edits = sourceEdit ? putEdit(putEdit(this._edits, edit), sourceEdit)
      : putEdit(this._edits, edit);
    const serial = ++this._validateSerial;
    this._validationUnavailable = false;
    try {
      const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
        edit, change_set: changeSet(this._baseGeneration, edits)});
      if (serial === this._validateSerial) {
        this._errors = response.errors;
        if (draft.goalLabel && draft.kind === 'reaction')
          this._receiveGoalGuardCapabilities(response);
      }
    } catch {
      if (serial === this._validateSerial) this._validationUnavailable = true;
    }
  }

  _receiveGoalGuardCapabilities(response) {
    const draft = this._draft;
    if (!Array.isArray(response.permitted_guard_capabilities) ||
        !Array.isArray(response.required_guard_capabilities)) {
      this._draft = {...draft, guardCapabilities: null};
      return;
    }
    const required = response.required_guard_capabilities;
    const permitted = response.permitted_guard_capabilities;
    const allowed = new Set(permitted.map(item => item.capability_id));
    const subject = draft.payload.subject;
    const profiles = candidateObjects('guard_profile', this._items, this._edits);
    const place = this._goalPlaceKey(subject);
    const compatible = profiles.filter(profile =>
      this._goalPlaceKey(profile.definition?.subject) === place &&
      (profile.definition?.bindings || []).every(binding =>
        allowed.has(binding.capability.capability_id)));
    const currentId = draft.payload.canonical_descriptor_configuration.guard_profile_id;
    const ownCurrent = draft.guardCapabilities && (draft.stagedEditKeys || [])
      .includes(`guard_profile\0${currentId}`);
    const selected = ownCurrent ? compatible.find(profile => profile.id === currentId)
      : compatible.length === 1 ? compatible[0] : null;
    let profileId = selected?.id;
    let nextEdits = this._edits;
    let created = false;
    if (!profileId) {
      const taken = new Set(profiles.map(profile => profile.id));
      const placeId = subject.scope === 'room' ? subject.room_id
        : subject.scope === 'zone' ? subject.zone_id : 'casa';
      const base = `${placeId}_guards`;
      profileId = base;
      for (let suffix = 2; taken.has(profileId); suffix++) profileId = `${base}_${suffix}`;
      const definition = {guard_profile_id: profileId, subject: structuredClone(subject),
        bindings: required.map(item => item.default_binding).filter(Boolean)};
      nextEdits = putEdit(nextEdits, makeEdit('guard_profile', profileId, definition));
      created = true;
    }
    if (currentId && currentId !== profileId) {
      const old = nextEdits.find(edit => edit.object_kind === 'guard_profile' &&
        edit.object_id === currentId && edit.operation === 'add');
      if (old && !nextEdits.some(edit => edit.object_kind === 'reaction' &&
        edit.object_id !== draft.id &&
        edit.payload?.canonical_descriptor_configuration?.guard_profile_id === currentId))
        nextEdits = discardEdit(nextEdits, old);
    }
    const configuration = {...draft.payload.canonical_descriptor_configuration,
      guard_profile_id: profileId};
    const profile = candidateObjects('guard_profile', this._items, nextEdits)
      .find(item => item.id === profileId)?.definition;
    const previous = draft.conditionsProfile;
    const bindings = previous?.guard_profile_id === profileId
      ? structuredClone(previous.bindings) : structuredClone(profile?.bindings || []);
    for (const item of required) {
      if (!bindings.some(binding =>
        binding.capability.capability_id === item.capability.capability_id)) {
        const variant = this._conditionVariants().find(row =>
          row.variant === item.capability.capability_id);
        const binding = item.default_binding || variant?.default;
        if (binding) bindings.push(structuredClone(binding));
      }
    }
    for (const item of draft.goal?.preset_guard_bindings || []) {
      const id = item.capability.capability_id;
      if (bindings.some(binding => binding.capability.capability_id === id)) continue;
      const variant = this._conditionVariants().find(row => row.variant === id);
      const binding = item.binding || variant?.default;
      if (binding) bindings.push(structuredClone(binding));
    }
    bindings.sort((a, b) => a.capability.capability_id.localeCompare(b.capability.capability_id));
    const stagedEditKeys = [...new Set([...(draft.stagedEditKeys || []),
      ...(created ? [`guard_profile\0${profileId}`] : [])])]
      .filter(key => key !== `guard_profile\0${currentId}` || currentId === profileId ||
        nextEdits.some(edit => this._goalEditKey(edit) === key));
    this._edits = nextEdits;
    this._draft = {...draft,
      payload: {...draft.payload, canonical_descriptor_configuration: configuration},
      guardCapabilities: {required, permitted}, stagedEditKeys,
      guardUsers: currentId === profileId ? draft.guardUsers : [],
      conditionsProfile: {...structuredClone(profile || {}), guard_profile_id: profileId,
        subject: structuredClone(subject), bindings}};
    this._recordChangeGroup(draft.changeGroupId, nextEdits.filter(edit =>
      stagedEditKeys.includes(this._goalEditKey(edit))), {draft: structuredClone(this._draft)});
    this._openGoalDraft = this._draft;
    if (!created && (this._items.guard_profile || []).some(item => item.object_id === profileId) &&
      !draft.guardUsersLoadedFor?.includes(profileId))
      this._loadGoalProfileUsers(profileId);
    if (currentId !== profileId) this._validateDraft();
  }

  _conditionVariants() {
    return this._formSchemas?.guard_profile?.fields?.find(field =>
      field.field_path === '/bindings')?.item_fields?.[0]?.variants || [];
  }

  async _loadGoalProfileUsers(profileId) {
    const draft = this._draft;
    this._draft = {...draft, guardUsersLoadedFor: [...(draft.guardUsersLoadedFor || []), profileId]};
    this._openGoalDraft = this._draft;
    try {
      const result = await this.hass.callWS({type: 'heima/v3/objects/get',
        object_kind: 'guard_profile', object_id: profileId});
      if (result.composed_generation_id !== this._baseGeneration ||
        this._draft?.payload.canonical_descriptor_configuration.guard_profile_id !== profileId) return;
      this._draft = {...this._draft, guardUsers: (result.object?.used_by || [])
        .filter(id => id !== this._draft.payload.reaction_id)};
      this._openGoalDraft = this._draft;
    } catch { /* The Conditions step can still stage the profile. */ }
  }

  _setConditionProfile(profile) {
    this._draft = {...this._draft, conditionsProfile: profile};
    this._openGoalDraft = this._draft;
  }

  async _loadDraftNeed(preserveGoalAddress = false) {
    const draft = this._draft;
    if (this._nestedStack?.length && draft?.kind !== 'reaction') return;
    const serial = ++this._needSerial;
    if (draft?.kind !== 'reaction' || draft.current || draft.otherAutomation ||
      draft.payload.subject?.scope !== 'room' ||
      !draft.payload.subject.room_id) {
      this._draftNeed = null;
      this._draftNeeds = [];
      this._draftNeedsLoading = false;
      this._draftNeedBinding = null;
      return;
    }
    const payload = draft.payload;
    const binding = {reaction_id: payload.reaction_id, room_id: payload.subject.room_id};
    if (!this._needMatchesDraft(this._draftNeedBinding)) this._draftNeed = null;
    this._draftNeedBinding = binding;
    this._draftNeedsLoading = !!draft.goalLabel && !draft.needsAnswered;
    const edit = makeEdit('reaction', payload.reaction_id, payload);
    try {
      const response = await this.hass.callWS({type: 'heima/v3/goals/list',
        room_id: payload.subject.room_id,
        change_set: changeSet(this._baseGeneration, putEdit(this._edits, edit))});
      if (serial !== this._needSerial || !this._needMatchesDraft(binding)) return;
      const firstAnswer = !this._draft.needsAnswered;
      this._draft = {...this._draft, needsAnswered: true};
      if (response.errors?.length || response.goals == null) {
        this._draftNeed = null; this._draftNeeds = []; this._draftNeedsLoading = false; return;
      }
      this._draftNeeds = response.staged_reactions?.find(item =>
        item.reaction_id === payload.reaction_id)?.needs || [];
      this._draftNeed = this._draftNeeds.find(item => item.kind === 'generated_producer') || null;
      this._draftNeedsLoading = false;
      for (const need of this._draftNeeds.filter(item => item.kind === 'channel')) {
        const member = this._goalNeedMember(need);
        if (member.actuator_id || this._goalStepMembers(need).some(item => item.actuator_id)) continue;
        const choices = this._goalChannelChoices(need);
        if (choices.length === 1) { this._bindGoalNeedChoice(need, choices[0]); break; }
      }
      if (preserveGoalAddress) {
        this._openGoalDraft = this._draft;
        this._restoreGoalPage();
      } else if (firstAnswer && draft.goalLabel) {
        const steps = this._goalStepNeeds();
        const index = steps.findIndex(item => !this._goalStepDone(item));
        this._goalStep = index < 0 ? steps.length + 1 : index + 1;
      }
    } catch { if (serial === this._needSerial && this._needMatchesDraft(binding)) {
      this._draft = {...this._draft, needsAnswered: true};
      this._draftNeed = null; this._draftNeeds = []; this._draftNeedsLoading = false;
    } }
  }

  _needMatchesDraft(binding) {
    return binding && this._draft?.kind === 'reaction' && !this._draft.current &&
      this._draft.payload.reaction_id === binding.reaction_id &&
      this._draft.payload.subject?.scope === 'room' &&
      this._draft.payload.subject.room_id === binding.room_id;
  }

  async _ensureDeviceSchema(kind) {
    if (this._formSchemas[kind]) return true;
    try {
      const schema = await this.hass.callWS({type: 'heima/v3/forms/schema', object_kind: kind});
      this._formSchemas = {...this._formSchemas, [kind]: schema};
      return true;
    } catch { this._validationUnavailable = true; return false; }
  }

  async _startDeviceFlow(path, kind, pairs = [], need = null) {
    if (!await this._ensureDeviceSchema(kind)) return;
    this._pushNested({type: 'device', path, kind, pairs, showAll: false,
      goalNeed: !!need, need, consumer: this._draft,
      goalStep: this._draft?.goalLabel ? this._goalStep : null});
    try {
      this._deviceEntities = await this.hass.callWS({type: 'config/entity_registry/list'});
    } catch { this._deviceEntities = []; }
    this.requestUpdate();
  }

  _deviceTemplates() {
    if (!this._deviceFlow) return [];
    if (this._deviceFlow.kind === 'sensor') return generatedProducerOffers(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions, this._formSchemas.sensor?.templates).templates;
    const {path, need} = this._deviceFlow;
    const member = need ? this._goalNeedMember(need)
      : path.slice(1).split('/').reduce((value, part) => value?.[part], this._draft.payload);
    return memberChannelOffers(member, this._draft.payload.subject, this._draft.descriptor,
      this._suggestions, this._formSchemas.actuator?.templates,
      this._items, this._edits).templates;
  }

  _deviceTemplateFor(row) {
    const state = this.hass?.states?.[row.entity_id];
    const deviceClass = row.device_class || state?.attributes?.device_class;
    const flow = this._deviceFlow;
    if (flow.kind === 'actuator') {
      const member = flow.need ? this._goalNeedMember(flow.need)
        : flow.path.slice(1).split('/').reduce((value, part) => value?.[part], this._draft.payload);
      return memberPickerTemplateFor(member, this._draft.descriptor,
        this._formSchemas.actuator?.templates, row.entity_id, deviceClass);
    }
    return this._deviceTemplates().find(({picker = {}}) =>
      (!picker.domains?.length || picker.domains.includes(row.entity_id.split('.')[0])) &&
      (!picker.device_classes?.length || picker.device_classes.includes(deviceClass)));
  }

  _chooseDeviceSuggestion(suggestion) {
    const flow = {...this._deviceFlow, consumer: this._draft};
    this._startSuggestion(suggestion);
    if (this._draft && this._draft !== flow.consumer) {
      if (flow.kind === 'sensor' && flow.consumer.payload.subject?.scope === 'room') {
        const payload = rederiveSuggestionId(suggestion, {...this._draft.payload,
          where: structuredClone(flow.consumer.payload.subject)},
        this._takenSuggestionIds('sensor'), false, false, undefined,
        this._suggestionSlot(suggestion));
        this._draft = {...this._draft, payload, decisionBaseline: structuredClone(payload),
          requiredDecisions: this._draft.requiredDecisions.filter(path => path !== '/where')};
      }
      this._replaceNested(flow);
      this._draft = {...this._draft, deviceFlow: true};
    }
  }

  _chooseGoalNeedSuggestion(suggestion) {
    this._pushNested({type: 'device', path: null, kind: suggestion.object_kind,
      pairs: [], showAll: false, goalNeed: true, goalStep: this._goalStep,
      consumer: this._draft});
    this._chooseDeviceSuggestion(suggestion);
  }

  _goalNeedMember(need, draft = this._draft) {
    const bundle = draft?.payload?.canonical_descriptor_configuration?.bundle || [];
    const adapters = need?.actuation_adapter_ids || [];
    const matches = bundle.filter(member =>
      (draft?.descriptor?.member_channel_pairs?.[member.action_intent] || [])
        .some(pair => adapters.includes(pair.actuation_adapter_id)));
    const previous = (this._draftNeeds || []).slice(0, (this._draftNeeds || []).indexOf(need))
      .filter(item => item.kind === 'channel' && item.actuation_adapter_ids?.some(id => adapters.includes(id)));
    return matches[previous.length] ||
      {action_intent: (draft?.descriptor?.legal_action_intents || []).find(intent =>
        (draft?.descriptor?.member_channel_pairs?.[intent] || [])
          .some(pair => adapters.includes(pair.actuation_adapter_id)))};
  }

  _goalNeedLabel(need, draft = this._draft) {
    return need.kind === 'generated_producer' ? this._t('goal_need_presence_sensor')
      : this._memberKindLabel(this._goalNeedMember(need, draft));
  }

  _goalStepNeeds(draft = this._draft) {
    const seen = new Set();
    return (this._draftNeeds || []).filter(need => {
      if (need.kind !== 'channel') return true;
      const intent = this._goalNeedMember(need, draft).action_intent;
      if (seen.has(intent)) return false;
      seen.add(intent);
      return true;
    });
  }

  _goalStepMembers(need, draft = this._draft) {
    const intent = this._goalNeedMember(need, draft).action_intent;
    return (draft.payload.canonical_descriptor_configuration.bundle || [])
      .filter(member => member.action_intent === intent);
  }

  _goalStepDone(need, draft = this._draft) {
    return need.kind === 'channel' ? this._goalStepMembers(need, draft).some(member => member.actuator_id)
      : need.met;
  }

  _goalPairKey(pair) {
    return JSON.stringify([pair.actuator_id, pair.controlled_channel]);
  }

  _goalChecked(need, step) {
    return this._goalCheckedPairs?.[step] || this._goalStepMembers(need)
      .filter(member => member.actuator_id).map(member => this._goalPairKey(member));
  }

  _setGoalChecked(step, checked) {
    this._goalCheckedPairs = {...this._goalCheckedPairs, [step]: checked};
  }

  _goalSensorKey(suggestion) {
    return `${suggestion.key.source}\0${suggestion.key.source_id}`;
  }

  _goalSensorChecked(step) {
    return this._goalCheckedSensors?.[step] || [];
  }

  _setGoalSensorChecked(step, checked) {
    this._goalCheckedSensors = {...this._goalCheckedSensors, [step]: checked};
  }

  _showGoalSensorOffers(step) {
    this._goalAddSensorStep = step;
  }

  _goalEvidenceSensors(roomId) {
    const saved = new Map((this._items.sensor || []).filter(item => item.active !== false &&
      item.definition?.active !== false).map(item => [item.object_id, item.definition]));
    for (const edit of this._edits.filter(item => item.object_kind === 'sensor')) {
      if (edit.operation === 'remove') saved.delete(edit.object_id);
      else if (edit.operation === 'add' || edit.operation === 'replace')
        saved.set(edit.object_id, edit.payload);
    }
    return [...saved].filter(([, definition]) =>
      definition?.fact_type?.startsWith('occupancy.evidence.') &&
      definition.where?.scope === 'room' && definition.where.room_id === roomId)
      .map(([id, definition]) => ({id, definition}));
  }

  _startGoalSensorBatch(suggestions) {
    this._pushNested({type: 'goal_sensor_batch', consumer: this._draft,
      goalStep: this._goalStep});
    this._startSensorBatch(suggestions, this._draft.changeGroupId);
  }

  _renderGoalSensorStep(need, step, offers, name, back) {
    const sensors = this._goalEvidenceSensors(this._draft.payload.subject.room_id);
    const adding = this._goalAddSensorStep === step;
    const visible = offers.filter(item => !this._isSuggestionStaged(item) &&
      !sensors.some(sensor => sensor.definition?.binding?.entity_id ===
        item.definition?.binding?.entity_id));
    const checked = this._goalSensorChecked(step);
    const batch = visible.filter(item => item.key.source !== 'device_sibling');
    const selected = batch.filter(item => checked.includes(this._goalSensorKey(item)));
    const showOffers = !need.met || adding;
    const names = sensors.map(sensor => this._objectName('sensor', sensor.definition, sensor.id));
    return html`<section class="goal-steps"><div class="suggestions">
      <h3>${need.met && names.length ? `${name}: ${new Intl.ListFormat(
        this.hass?.locale?.language || 'en', {type: 'conjunction'}).format(names)}` : name}</h3>
      ${need.met ? html`<p>${this._t('goal_step_done')}</p>` : ''}
      ${showOffers ? html`${visible.map(item => item.key.source === 'device_sibling'
        ? html`<div class="suggestion"><strong>${this._suggestionTitle(item)}</strong>
          <p>${this._suggestionSummary(item)}</p><ha-button
            @click=${() => this._chooseGoalNeedSuggestion(item)}
            >${this._t('accept_suggestion')}</ha-button></div>`
        : html`<label><ha-checkbox .checked=${checked.includes(this._goalSensorKey(item))}
          @change=${event => { const key = this._goalSensorKey(item);
            this._setGoalSensorChecked(step, event.target.checked
              ? [...checked, key] : checked.filter(value => value !== key)); }}></ha-checkbox>
          ${this._suggestionTitle(item)}</label>`)}
        <ha-button class="primary" ?disabled=${!selected.length}
          @click=${() => this._startGoalSensorBatch(selected)}>${this._t(selected.length > 1
            ? 'goal_use_selection' : 'goal_use_this_sensor', selected.length > 1
            ? {count: selected.length} : {step: name})}</ha-button>
        <ha-button @click=${() => this._startDeviceFlow(
          '/canonical_descriptor_configuration/trigger', 'sensor')}
          >${this._t('create_from_ha_entity')}</ha-button>`
        : html`<ha-button class="primary" @click=${() => { this._goalStep = step + 2; }}
          >${this._t('goal_step_next')}</ha-button>
          <ha-button @click=${() => this._showGoalSensorOffers(step)}
          >${this._t('goal_add_another_sensor')}</ha-button>`}
      ${this._deviceFlow?.path === '/canonical_descriptor_configuration/trigger'
        ? this._renderDeviceOffers() : ''}${back}
    </div></section>`;
  }

  _memberKindLabel(member) {
    return new Intl.ListFormat(this.hass?.locale?.language || 'en', {type: 'disjunction'})
      .format([...new Set((this._draft?.descriptor?.member_channel_pairs?.[
        member.action_intent] || []).map(pair => pair.channel_kind))]
        .map(kind => this._t(`choice.channel_kind.${kind}`) || kind));
  }

  _goalChannelChoices(need) {
    return memberChannelChoices(this._goalNeedMember(need), this._draft.payload.subject,
      this._draft.descriptor, this._items, this._edits, id => this._entityName(id));
  }

  _goalActuatorName(id) {
    const actuator = candidateObjects('actuator', this._items, this._edits)
      .find(item => item.id === id);
    return this._objectName('actuator', actuator?.definition, id);
  }

  _bindGoalNeedChoice(need, choice) {
    const bundle = this._draft.payload.canonical_descriptor_configuration.bundle;
    const member = this._goalNeedMember(need);
    const index = bundle.indexOf(member);
    if (index < 0) return;
    const updated = [...bundle];
    updated[index] = {...member, actuator_id: choice.actuator_id,
      controlled_channel: choice.controlled_channel};
    this._setDraftPayload('/canonical_descriptor_configuration/bundle',
      setPayloadField(this._draft.payload, '/canonical_descriptor_configuration/bundle', updated));
  }

  _bindGoalNeedChoices(need, choices, advance = true) {
    if (!choices.length) return;
    const bundle = this._draft.payload.canonical_descriptor_configuration.bundle;
    const members = this._goalStepMembers(need);
    const index = bundle.indexOf(members[0]);
    if (index < 0 || bundle.length - members.length + choices.length >
      this._draft.descriptor.max_actuation_members) return;
    const byPair = new Map(members.filter(member => member.actuator_id)
      .map(member => [this._goalPairKey(member), member]));
    const template = members[0];
    const replacements = choices.map(choice => byPair.get(this._goalPairKey(choice)) ||
      {...template, actuator_id: choice.actuator_id,
        controlled_channel: choice.controlled_channel,
        parameters: structuredClone(template.parameters)});
    const updated = [...bundle];
    updated.splice(index, members.length, ...replacements);
    this._setDraftPayload('/canonical_descriptor_configuration/bundle',
      setPayloadField(this._draft.payload, '/canonical_descriptor_configuration/bundle', updated));
    this._goalChangeStep = null;
    this._goalCheckedPairs = {};
    if (advance) this._goalStep += 1;
  }

  _renderGoalGroupChoice() {
    const choice = this._groupChoice();
    return choice.forced ? html`<p>${this._t('group.automatic_notice', {count:
      this._draft.payload.canonical_descriptor_configuration.bundle.length,
      member: this._memberKindLabel(this._draft.payload.canonical_descriptor_configuration.bundle[0])})}</p>`
      : html`<label>${this._t('group.choice')}<ha-select
        .value=${this._draft.groupCreate === false ? 'together' : 'each'}
        @change=${event => this._setGroupMode(event.target.value === 'each')}>
        <option value="each">${this._t('group.each')}</option>
        <option value="together">${this._t('group.together')}</option>
      </ha-select></label>`;
  }

  _renderGoalNeedCards() {
    if (!this._draft?.goalLabel) return '';
    if (this._draftNeedsLoading) return html`<section class="goal-steps"><p>${this._t('loading')}</p></section>`;
    const needs = this._goalStepNeeds();
    const step = Math.min(Math.max((this._goalStep || 1) - 1, 0), needs.length);
    const need = needs[step];
    const keys = new Set((need?.suggestion_keys || [])
      .map(key => `${key.source}\0${key.source_id}`));
    const offers = (this._suggestions || []).filter(item => !item.dismissed &&
      item.room_id === this._draft.payload.subject.room_id &&
      keys.has(`${item.key.source}\0${item.key.source_id}`));
    const flowPath = need?.kind === 'generated_producer'
      ? '/canonical_descriptor_configuration/trigger' : null;
    const member = need?.kind === 'channel' ? this._goalNeedMember(need) : null;
    const choices = member ? this._goalChannelChoices(need) : [];
    const members = member ? this._goalStepMembers(need) : [];
    const bound = members.filter(item => item.actuator_id);
    const changing = this._goalChangeStep === step;
    const name = need ? this._goalNeedLabel(need) : '';
    const checked = member ? this._goalChecked(need, step) : [];
    const selected = choices.filter(choice => checked.includes(this._goalPairKey(choice)));
    const available = member ? this._draft.descriptor.max_actuation_members -
      (this._draft.payload.canonical_descriptor_configuration.bundle.length - members.length) : 0;
    const back = html`<ha-button @click=${() => { this._goalStep = step;
      this._goalChangeStep = null; this._goalCheckedPairs = {}; }}>${this._t('goal_back')}</ha-button>`;
    if (need?.kind === 'generated_producer')
      return this._renderGoalSensorStep(need, step, offers, name, back);
    return html`<section class="goal-steps">
      ${need ? html`<div class="suggestions"><h3>${bound.length
        ? `${name}: ${new Intl.ListFormat(this.hass?.locale?.language || 'en',
          {type: 'conjunction'}).format(bound.map(item => this._goalActuatorName(item.actuator_id)))}`
        : member && choices.length > 1
          ? this._t('goal_which', {step: name}) : name}</h3>
      ${member && (changing || (!bound.length && choices.length > 1))
        ? html`${choices.map(choice => html`<label><ha-checkbox
          .checked=${checked.includes(this._goalPairKey(choice))}
          ?disabled=${!checked.includes(this._goalPairKey(choice)) && checked.length >= available}
          @change=${event => { const key = this._goalPairKey(choice);
            this._setGoalChecked(step, event.target.checked
              ? [...checked, key] : checked.filter(item => item !== key)); }}></ha-checkbox>
          ${choice.label}</label>`)}
          ${selected.length > 1 || this._groupChoice().show ? this._renderGoalGroupChoice() : ''}
          <ha-button class="primary" ?disabled=${!selected.length}
            @click=${() => this._bindGoalNeedChoices(need, selected)}>
            ${this._t(selected.length > 1 ? 'goal_use_selection' : 'goal_use_this',
              selected.length > 1 ? {count: selected.length} : {step: name})}</ha-button>${back}`
        : bound.length ? html`<p>${this._t('goal_step_done')}</p>
          <ha-button @click=${() => { this._goalChangeStep = step; this._goalCheckedPairs = {}; }}
            >${this._t('change')}</ha-button>
          <ha-button class="primary" @click=${() => { this._goalStep = step + 2; }}
            >${this._t('goal_step_next')}</ha-button>${back}`
        : need.met && !member ? html`<p>${this._t('goal_step_done')}</p>
          <ha-button class="primary" @click=${() => { this._goalStep = step + 2; }}
            >${this._t('goal_step_next')}</ha-button>${back}`
        : offers.map((item, index) => html`<div class="suggestion"><strong>${this._suggestionTitle(item)}</strong>
        <p>${this._suggestionSummary(item)}</p><ha-button
        class=${index === 0 ? 'primary' : ''}
        ?disabled=${this._isSuggestionStaged(item)}
        @click=${() => this._chooseGoalNeedSuggestion(item)}>${this._t(this._isSuggestionStaged(item)
          ? 'suggestion_staged' : 'accept_suggestion')}</ha-button>
      </div>`)}
      ${!bound.length && !choices.length && !offers.length && !need.met
        ? html`<ha-button class="primary"
        @click=${() => {
          this._startDeviceFlow(flowPath,
          need.kind === 'generated_producer' ? 'sensor' : 'actuator',
            this._draft.descriptor?.member_channel_pairs?.[this._goalNeedMember(need).action_intent] || [],
            need.kind === 'channel' ? need : null);
        }}>
        ${this._t('create_from_ha_entity')}</ha-button>` : ''}
      ${this._deviceFlow && (this._deviceFlow.goalNeed ? this._deviceFlow.need === need
        : this._deviceFlow.path === flowPath) ? this._renderDeviceOffers() : ''}
      ${!bound.length && !choices.length ? back : ''}</div>` : back}</section>`;
  }

  _chooseDeviceTemplate(templateId, entityId = null) {
    const flow = {...this._deviceFlow, consumer: this._draft};
    this._startDraft(flow.kind);
    this._replaceNested(flow);
    this._draft = {...this._draft, deviceFlow: true};
    this._chooseTemplate(templateId);
    if (entityId) this._prefillTemplateEntity(entityId);
  }

  _finishDeviceFlow(payload) {
    const flow = this._deviceFlow;
    let consumerPayload = flow.consumer.payload;
    if (flow.kind === 'actuator') {
      if (flow.goalNeed) consumerPayload = bindGoalNeedChannel(consumerPayload,
        flow.consumer.descriptor, payload);
      else {
        const choice = firstMemberChannel(payload, flow.pairs);
        if (choice) {
          consumerPayload = setPayloadField(consumerPayload, `${flow.path}/actuator_id`, choice.actuator_id);
          consumerPayload = setPayloadField(consumerPayload, `${flow.path}/controlled_channel`,
            choice.controlled_channel);
        }
      }
    }
    this._popNested();
    this._draft = {...flow.consumer, payload: consumerPayload};
    if (flow.goalStep != null && flow.consumer.goalLabel) this._goalStep = flow.goalStep + 1;
    this._syncGroupChoice();
    this._addedToConsumer = this._t('added_to_consumer',
      {object: payload.display_name || this._entityName(payload.entity_id ||
        payload.binding?.entity_id) || payload.entity_id || payload.binding?.entity_id ||
        payload.sensor_id || payload.actuator_id});
    this._errors = [];
    this._validateDraft();
  }

  _cancelDeviceFlow() {
    this._draft = this._deviceFlow.consumer;
    this._popNested();
    this._addedToConsumer = null;
    this._errors = [];
    this._validateDraft();
  }

  _cancelDraft() {
    this._validateSerial += 1;
    const goalBatch = this._nestedStack?.at(-1);
    if (this._draft?.sensorBatch && goalBatch?.type === 'goal_sensor_batch') {
      this._draft = goalBatch.consumer;
      this._popNested();
      this._goalStep = goalBatch.goalStep;
      this._errors = [];
      this._validationUnavailable = false;
      return;
    }
    if (this._producerFlow) { this._cancelProducerFlow(); return; }
    if (this._draft?.deviceFlow === true && this._deviceFlow) {
      this._cancelDeviceFlow();
      return;
    }
    this._draftNeed = null;
    this._draftNeeds = [];
    this._draftNeedBinding = null;
    ++this._needSerial;
    this._nestedStack = [];
    this._deviceFlow = null;
    this._draft = null;
    this._errors = [];
    this._validationUnavailable = false;
  }

  async _stageDraft() {
    ++this._validateSerial;
    this._draft = {...this._draft, saveAttempted: true};
    this._draftGroupId();
    if (this._draft.sensorBatch) return this._stageSensorBatch();
    if (this._draft.suggestionBatch) return this._stageSuggestionBatch();
    if (this._draft.groupCreate) return this._stageGroupCreate();
    const missingDecision = this._missingSuggestionDecision();
    if (missingDecision) {
      this._errors = [{object_kind: this._draft.kind,
        object_id: objectIdFor(this._draft.kind, this._draft.payload),
        field_path: missingDecision, code: 'required', params: {}}];
      return;
    }
    if (this._draft.question && !this._draft.questionAnswer) {
      this._errors = [{object_kind: this._draft.kind, object_id: objectIdFor(this._draft.kind,
        this._draft.payload), field_path: '/channels', code: 'required', params: {}}];
      return;
    }
    const {kind, id, payload} = this._draft;
    if (this._draft.variantSource &&
      (!this._draft.variantAxis ||
        this._whenChoices()[this._draft.variantAxis] == null)) {
      this._errors = [{object_kind: 'reaction', object_id: payload.reaction_id,
        field_path: '/canonical_envelope', code: 'required', params: {}}];
      return;
    }
    const goalDraft = Boolean(this._draft.goalLabel);
    const objectId = objectIdFor(kind, payload, id);
    if (!objectId) {
      this._errors = [{object_kind: kind, object_id: objectId, field_path: null, code: 'required', params: {}}];
      return;
    }
    const edit = this._draft.current ? savedEdit(this._draft.current, 'replace', payload)
      : makeEdit(kind, objectId, payload);
    const sourceEdit = this._variantSourceEdit(this._draft);
    const edits = sourceEdit ? putEdit(putEdit(this._edits, edit), sourceEdit)
      : putEdit(this._edits, edit);
    try {
      const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
        edit, change_set: changeSet(this._baseGeneration, edits)});
      this._errors = response.errors;
      if (response.errors.length) return;
      this._edits = edits;
      const groupId = this._draft.changeGroupId;
      this._rememberGoalEdit(edit);
      this._recordChangeGroup(groupId, sourceEdit ? [edit, sourceEdit] : [edit],
        {draft: structuredClone(this._draft)});
      this._preview = null;
      this._operationId = null;
      this._changeError = null;
      this._validationUnavailable = false;
      if (kind === 'reaction') this._deviceFlow = null;
      if (this._deviceFlow && this._draft.deviceFlow === true) {
        this._finishDeviceFlow(payload);
        return;
      }
      if (this._producerFlow?.step === 'sensor') {
        if (this._producerFlow.requirement.fusion && this._draft.templateChoice !== 'layer2.boolean_state')
          this._startFusionProducer({fact_type: payload.fact_type, where: payload.where,
            unit: payload.unit});
        else this._finishProducerFlow({produces: payload.fact_type, where: payload.where,
          display_name: payload.display_name, unit: payload.unit});
        return;
      }
      if (this._producerFlow?.step === 'fusion') {
        this._finishProducerFlow(payload);
        return;
      }
      const draft = this._draft;
      const [next, ...queue] = this._draft.suggestionQueue || [];
      this._draft = null;
      if (goalDraft) {
        const groupId = draft.changeGroupId;
        this._changeGroups = this._changeGroups.map(group => group.id === groupId
          ? {...group, addedToChanges: true, draft: structuredClone(draft)} : group);
        this._openGoalDraft = null;
      }
      if (next) {
        this._startSuggestion(next);
        this._draft = {...this._draft, suggestionQueue: queue};
      }
      this.requestUpdate();
      if (goalDraft && !next &&
        !(this._setupActive && this._setupStep === 'goals')) {
        this._nestedStack = [];
        this._syncNestedFlows();
        this._openChanges(parseAddress('/heima/automations'));
      }
    } catch { this._validationUnavailable = true; }
  }

  _startProducerFlow(path, requirement) {
    this._pushNested({type: 'producer', consumer: this._draft, path, requirement,
      step: 'input', showAll: false});
    this._draft = null;
    this._errors = [];
    this.hass.callWS({type: 'config/entity_registry/list'}).then(rows => {
      if (this._producerFlow?.step === 'input') this._producerEntities = rows;
    }).catch(() => { this._producerEntities = []; });
  }

  _suggestionSlot(suggestion) {
    return (this._formSchemas.sensor?.templates || [])
      .find(template => template.template_id === suggestion.template_id)?.slot ?? null;
  }

  _producerTemplates() {
    const requirement = this._producerFlow?.requirement;
    const slots = requirement?.fusion?.input_slots || (requirement?.slot ? [requirement.slot] : []);
    return (this._formSchemas.sensor?.templates || []).filter(template =>
      slots.includes(template.slot) ||
      (requirement?.value_contract?.kind === 'boolean' && requirement?.fact_type != null &&
        template.template_id === 'layer2.boolean_state'));
  }

  _producerInputs() {
    const templates = this._producerTemplates();
    const active = (this._items.sensor || []).map(item => ({id: item.object_id,
      definition: item.definition}));
    const pending = this._edits.filter(edit => edit.operation === 'add' &&
      edit.object_kind === 'sensor').map(edit => ({id: edit.object_id, definition: edit.payload}));
    return [...active, ...pending].filter(item => templates.some(template => {
      if (template.template_id.startsWith('layer2.attribute.')) {
        const binding = item.definition?.binding;
        return binding?.kind === 'attribute_read_binding' &&
          template.picker?.domains?.includes(binding.entity_id?.split('.')[0]) &&
          binding.attribute === template.template_id.split('.').at(-1);
      }
      return (template.picker?.device_classes || []).includes(item.definition?.expected_device_class);
    }));
  }

  _producerTemplateFor(row) {
    const state = this.hass?.states?.[row.entity_id];
    const deviceClass = row.device_class || state?.attributes?.device_class;
    return this._producerTemplates().find(({picker = {}}) =>
      (!picker.domains?.length || picker.domains.includes(row.entity_id.split('.')[0])) &&
      (!picker.device_classes?.length || picker.device_classes.includes(deviceClass)));
  }

  _producerEntityChoices() {
    return this._producerEntities.filter(row => this._producerTemplateFor(row) &&
      (this._producerFlow.showAll || (!row.disabled_by && !row.hidden_by && !row.entity_category)));
  }

  _groupMembers(entityId) {
    const attributes = this.hass?.states?.[entityId]?.attributes || {};
    for (const key of ['entity_id', 'group_entities']) {
      const value = attributes[key];
      const members = value instanceof Set ? [...value] : value;
      if (Array.isArray(members) && members.length &&
        members.every(id => typeof id === 'string' && id.includes('.')))
        return members;
    }
    return null;
  }

  _actuatorGroupOverlaps() {
    const entityId = this._draft?.payload?.entity_id;
    if (!entityId) return [];
    const members = this._groupMembers(entityId);
    const active = (this._items.actuator || []).map(item => ({id: item.object_id,
      definition: item.definition}));
    const pending = this._edits.filter(edit => edit.object_kind === 'actuator' &&
      edit.operation === 'add').map(edit => ({id: edit.object_id, definition: edit.payload}));
    return [...active, ...pending].filter(item => item.id !== this._draft.id &&
      item.definition?.entity_id && (members?.includes(item.definition.entity_id) ||
        this._groupMembers(item.definition.entity_id)?.includes(entityId)))
      .map(item => item.definition.display_name || item.id);
  }

  _createProducerSensor(entityId) {
    const row = this._producerEntities.find(item => item.entity_id === entityId) || {entity_id: entityId};
    const template = this._producerTemplateFor(row);
    if (!template) return undefined;
    this._replaceNested({...this._producerFlow, step: 'sensor'});
    this._startDraft('sensor');
    this._chooseTemplate(template.template_id);
    return this._prefillTemplateEntity(entityId);
  }

  _startFusionProducer(input) {
    const flow = this._producerFlow;
    const requirement = flow.requirement;
    const schema = this._formSchemas.fusion_rule;
    const payload = payloadFromSchema(schema);
    payload.strategy = {kind: 'formula_strategy', formula_id: requirement.fusion.strategy_id,
      configuration: {...requirement.fusion.parameters, source_unit: input.unit,
        entry_threshold: null, exit_threshold: null}};
    payload.where = structuredClone(input.where);
    const prefill = this._fusionProducerPrefill(input.where);
    payload.produces = prefill.produces;
    payload.inputs = [{fact_type: input.fact_type, where: structuredClone(input.where),
      previous_cycle: false},
    {fact_type: payload.produces, where: structuredClone(payload.where), previous_cycle: true}];
    payload.fusion_id = prefill.fusion_id;
    this._pushNested({...flow, step: 'fusion', input, parentDraft: this._draft,
      headingConsumer: this._draft?.kind === 'sensor' ? this._draft : null});
    this._draft = {kind: 'fusion_rule', id: '', payload, schema,
      requiredDecisions: [...(payload.fusion_id ? [] : ['/fusion_id']),
        ...(payload.produces ? [] : ['/produces']),
        '/strategy/configuration/entry_threshold',
        '/strategy/configuration/exit_threshold'],
      decisionBaseline: structuredClone(payload), idEdited: false, producesEdited: false};
    this._errors = [];
    this._revealDraft();
  }

  _fusionProducerPrefill(where) {
    const flow = this._producerFlow;
    const requirement = flow.requirement;
    const path = flow.path || '';
    const consumer = flow.consumer || this._draft;
    const source = consumer?.goalLabel && path.startsWith('/bindings/')
      ? consumer.conditionsProfile : consumer?.payload;
    const match = path.match(/^\/bindings\/(\d+)\//);
    const token = requirement.fact_type?.split('.').at(-1) ||
      (match ? source?.bindings?.[Number(match[1])]?.capability?.capability_id : null);
    const scope = where?.scope;
    const locationId = scope === 'room' ? where.room_id : scope === 'zone' ? where.zone_id :
      scope === 'casa' ? 'outdoor' : null;
    if (!token || !locationId) return {fusion_id: '', produces: requirement.fact_type || ''};
    const baseId = `${locationId}_${token}`;
    const fusion_id = nextId(baseId, this._takenSuggestionIds('fusion_rule'));
    const produces = requirement.fact_type ||
      `${scope === 'room' ? 'room_signal' : scope === 'zone' ? 'zone_signal' : 'external'}.${token}.${fusion_id}`;
    return {fusion_id, produces};
  }

  _finishProducerFlow(fusion) {
    const {consumer, path} = this._producerFlow;
    if (path === '/canonical_envelope') {
      this._popNested();
      if (this._producerFlow) this._popNested();
      this._draft = consumer;
      this._addedToConsumer = this._t('added_to_consumer',
        {object: fusion.display_name || fusion.produces});
      this._errors = [];
      this._validateDraft();
      return;
    }
    const condition = consumer.goalLabel && path.startsWith('/bindings/');
    let payload = setPayloadField(condition ? consumer.conditionsProfile : consumer.payload,
      path, fusion.produces);
    payload = setPayloadField(payload, path.replace(/\/fact_type$/, '/where'), fusion.where);
    if (this._producerFlow.requirement.value_contract?.kind === 'numeric')
      payload = setPayloadField(payload, path.replace(/\/fact_type$/, '/unit'), fusion.unit);
    this._popNested();
    if (this._producerFlow) this._popNested();
    this._draft = condition ? {...consumer, conditionsProfile: payload} : {...consumer, payload};
    if (consumer.goalLabel && !condition) this._goalStep += 1;
    if (condition) this._openGoalDraft = this._draft;
    this._addedToConsumer = this._t('added_to_consumer',
      {object: fusion.display_name || fusion.produces});
    this._errors = [];
    if (!condition) this._validateDraft();
  }

  _cancelProducerFlow() {
    if (!this._producerFlow) return;
    const flow = this._producerFlow;
    this._draft = flow.step === 'fusion' && flow.parentDraft ? flow.parentDraft : flow.consumer;
    this._popNested();
    this._addedToConsumer = null;
    this._errors = [];
    this._validateDraft();
  }

  async _stageGroupCreate() {
    this._draftGroupId();
    const draft = this._draft;
    const {payload, groupBaseId, memberNames} = draft;
    const goalDraft = Boolean(draft.goalLabel);
    if (!groupBaseId || !payload.group_label) {
      this._errors = [{object_kind: 'reaction', object_id: '',
        field_path: !groupBaseId ? '/reaction_id' : '/group_label', code: 'required', params: {}}];
      return;
    }
    const label = actuatorId => referenceLabel({reference: 'actuator'}, actuatorId, '',
      this._items, this._edits, () => actuatorId, this.hass?.locale?.language || 'en',
      (kind, definition) => this._objectName(kind, definition, actuatorId));
    const editsToStage = groupCreateEdits(payload, groupBaseId,
      this._takenSuggestionIds('reaction'), label, memberNames);
    let edits = this._edits;
    this._validationUnavailable = false;
    try {
      for (const edit of editsToStage) {
        edits = putEdit(edits, edit);
        const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
          edit, change_set: changeSet(this._baseGeneration, edits)});
        if (response.errors.length) { this._errors = response.errors; return; }
      }
      this._edits = edits;
      this._recordChangeGroup(draft.changeGroupId, editsToStage, {section: 'automations'});
      this._preview = null;
      this._operationId = null;
      this._changeError = null;
      this._draft = null;
      if (goalDraft) {
        const groupId = draft.changeGroupId;
        this._changeGroups = this._changeGroups.map(group => group.id === groupId
          ? {...group, addedToChanges: true, draft: structuredClone(draft)} : group);
        this._openGoalDraft = null;
      }
      this._errors = [];
      this.requestUpdate();
      if (goalDraft && !(this._setupActive && this._setupStep === 'goals')) {
        this._nestedStack = [];
        this._syncNestedFlows();
        this._openChanges(parseAddress('/heima/automations'));
      }
    } catch { this._validationUnavailable = true; }
  }

  async _stageReactionRename() {
    if (this._address.type !== 'reaction' || !this._selected) return;
    const edit = reactionRenameEdit(this._selected, this._renameName);
    edit.payload.group_label = this._renameGroup || null;
    const edits = putEdit(this._edits, edit);
    this._validationUnavailable = false;
    try {
      const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
        edit, change_set: changeSet(this._baseGeneration, edits)});
      this._errors = response.errors;
      if (response.errors.length) return;
      this._edits = edits;
      const group = this._changeGroups.find(item => item.type === 'object' &&
        item.objectKind === 'reaction' && item.objectId === this._selected.object_id) ||
        {id: this._newChangeGroup('object', {objectKind: 'reaction',
          objectId: this._selected.object_id, section: 'automations'})};
      this._recordChangeGroup(group.id, [edit], {
        objectKind: 'reaction', objectId: this._selected.object_id, section: 'automations'});
      this._preview = null;
      this._operationId = null;
      this._changeError = null;
      this.requestUpdate();
    } catch { this._validationUnavailable = true; }
  }

  async _stageGroupRename(group) {
    const saved = group.members.map(member => (this._items.reaction || []).find(item =>
      item.object_id === member.reaction_id));
    if (saved.some(item => !item)) return;
    const editsToStage = groupRenameEdits(saved, this._groupLabels[group.key] ?? group.label);
    let edits = this._edits;
    try {
      for (const edit of editsToStage) {
        edits = putEdit(edits, edit);
        const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
          edit, change_set: changeSet(this._baseGeneration, edits)});
        if (response.errors.length) { this._errors = response.errors; return; }
      }
      this._edits = edits;
      const groupId = this._changeGroups.find(item => item.type === 'reaction_group' &&
        item.groupKey === group.key)?.id || this._newChangeGroup('reaction_group', {
        groupKey: group.key, objectKind: 'reaction', objectId: group.members[0]?.reaction_id,
        section: 'automations', label: group.label});
      this._recordChangeGroup(groupId, editsToStage, {groupKey: group.key,
        objectKind: 'reaction', objectId: group.members[0]?.reaction_id,
        section: 'automations', label: group.label});
      this._preview = null;
      this._operationId = null;
      this._changeError = null;
      this._errors = [];
      this.requestUpdate();
    } catch { this._validationUnavailable = true; }
  }

  async _stageGroupField(group, path, raw) {
    const saved = group.members.map(member => (this._items.reaction || []).find(item =>
      item.object_id === member.reaction_id));
    if (saved.some(item => !item) || !groupCommonFields(saved, this._edits)?.some(field =>
      field.path === path && field.editableMemberIds.length)) return;
    const editsToStage = groupFieldEdits(saved, this._edits, path, raw);
    let edits = this._edits;
    this._validationUnavailable = false;
    try {
      for (const edit of editsToStage) {
        edits = putEdit(edits, edit);
        const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
          edit, change_set: changeSet(this._baseGeneration, edits)});
        if (response.errors.length) { this._errors = response.errors; return; }
      }
      this._edits = edits;
      const groupId = this._changeGroups.find(item => item.type === 'reaction_group' &&
        item.groupKey === group.key)?.id || this._newChangeGroup('reaction_group', {
        groupKey: group.key, objectKind: 'reaction', objectId: group.members[0]?.reaction_id,
        section: 'automations', label: group.label});
      this._recordChangeGroup(groupId, editsToStage, {groupKey: group.key,
        objectKind: 'reaction', objectId: group.members[0]?.reaction_id,
        section: 'automations', label: group.label});
      this._preview = null;
      this._operationId = null;
      this._changeError = null;
      this._errors = [];
      this.requestUpdate();
    } catch { this._validationUnavailable = true; }
  }

  async _stageRemove(current = this._selected) {
    if (!current) return;
    const key = current.derivation_key;
    const edit = key ? {owner_layer: 'layer2', object_kind: 'derivation_exclusion',
      object_id: `${key.source}:${key.source_id}`, operation: 'add', expected_fingerprint: null,
      payload: {key}} : savedEdit(current, 'remove');
    const hold = key ? (this._items.reconciliation_hold || []).find(item =>
      item.object_id === `${current.object_kind}:${current.object_id}`) : null;
    const groupEdits = hold ? [edit, savedEdit(hold, 'remove')] : [edit];
    const edits = groupEdits.reduce((all, item) => putEdit(all, item), this._edits);
    this._validationUnavailable = false;
    try {
      const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
        edit, change_set: changeSet(this._baseGeneration, edits)});
      this._errors = response.errors;
      if (response.errors.length) return;
      this._edits = edits;
      const groupId = this._newChangeGroup('remove', {objectKind: edit.object_kind,
        objectId: edit.object_id, section: this._address.section});
      this._recordChangeGroup(groupId, groupEdits);
      this._preview = null;
      this._operationId = null;
      this._changeError = null;
      this.requestUpdate();
    } catch { this._validationUnavailable = true; }
  }

  async _restoreExclusion(item) {
    const edit = savedEdit(item, 'remove');
    const edits = putEdit(this._edits, edit);
    this._validationUnavailable = false;
    try {
      const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
        edit, change_set: changeSet(this._baseGeneration, edits)});
      this._errors = response.errors;
      if (response.errors.length) return;
      this._edits = edits;
      const groupId = this._newChangeGroup('remove', {objectKind: edit.object_kind,
        objectId: edit.object_id, section: 'house'});
      this._recordChangeGroup(groupId, [edit]);
      this._preview = null;
      this._operationId = null;
      this._changeError = null;
      this.requestUpdate();
    } catch { this._validationUnavailable = true; }
  }

  _discardEdit(edit) {
    this._edits = discardEdit(this._edits, edit);
    this._conflicts = (this._conflicts || []).filter(item => item.edit !== edit);
    if (!this._conflicts.length) this._changeError = null;
    this._preview = null;
    this._operationId = null;
    this.requestUpdate();
    if (this._address?.section === 'changes' && this._edits.length) void this._previewChanges();
  }

  async _editStagedAdd(edit) {
    this._deviceFlow = null;
    let schema = null;
    if (edit.object_kind !== 'reaction') {
      schema = this._formSchemas[edit.object_kind];
      if (!schema) {
        try {
          schema = await this.hass.callWS({type: 'heima/v3/forms/schema',
            object_kind: edit.object_kind});
        } catch {
          this._validationUnavailable = true;
          return;
        }
        this._formSchemas = {...this._formSchemas, [edit.object_kind]: schema};
      }
    }
    const descriptor = this._descriptors.find(item =>
      item.reaction_descriptor_id === edit.payload?.reaction_descriptor_id) || null;
    const group = this._changeGroups?.find(item => (item.editKeys || []).includes(changeEditKey(edit)));
    const draft = {kind: edit.object_kind, id: edit.object_id,
      payload: structuredClone(edit.payload), descriptor, schema};
    if (group) draft.changeGroupId = group.id;
    this._discardEdit(edit);
    if (this._address?.section === 'changes') {
      this._navigate(group?.section || this._sectionForKind(edit.object_kind));
    }
    this._draft = draft;
    this._revealDraft();
    this._loadDraftNeed();
  }

  async _previewChanges() {
    if (!this._edits.length || this._busyChange) return;
    this._busyChange = true;
    this._changeError = null;
    this._preview = null;
    try {
      while (this._edits.length) {
        const stagedEdits = structuredClone(this._edits);
        const stagedFingerprint = JSON.stringify(stagedEdits);
        const preview = await this.hass.callWS({type: 'heima/v3/change_set/preview',
          change_set: changeSet(this._baseGeneration, stagedEdits)});
        const reactions = await this.hass.callWS({type: 'heima/v3/objects/list', object_kind: 'reaction'});
        if (reactions.composed_generation_id !== this._baseGeneration) {
          throw Object.assign(new Error('Reaction list changed since the preview'), {code: 'conflict'});
        }
        this._reactionItems = reactions.objects;
        if (JSON.stringify(this._edits) !== stagedFingerprint) continue;
        this._preview = preview;
        this._lastPreviewWarnings = preview.warnings || [];
        break;
      }
    } catch (error) {
      this._changeError = error.code === 'conflict' ? 'base_changed' : 'preview_failed';
      if (error.code === 'conflict') await this._rebaseChanges();
    } finally { this._busyChange = false; }
  }

  async _adoptReactions(reactionIds) {
    if (this._busyChange || !reactionIds.length) return;
    this._busyChange = true;
    this._changeError = null;
    try {
      const groupId = this._changeGroups.find(item => item.type === 'adoptions')?.id ||
        this._newChangeGroup('adoptions', {section: 'automations'});
      const adoptedEdits = [];
      const objects = await Promise.all(reactionIds.map(object_id =>
        this.hass.callWS({type: 'heima/v3/objects/get', object_kind: 'reaction', object_id})));
      if (objects.some(result => result.composed_generation_id !== this._baseGeneration ||
        !result.object)) {
        throw new Error('Reaction changed since the preview');
      }
      for (const result of objects) {
        const edit = savedEdit(result.object, 'replace', result.object.definition);
        this._edits = putEdit(this._edits, edit);
        adoptedEdits.push(edit);
      }
      this._recordChangeGroup(groupId, adoptedEdits, {rowEdits: adoptedEdits.map(changeEditKey),
        section: 'automations'});
      this._preview = null;
      this._operationId = null;
      this._busyChange = false;
      await this._previewChanges();
    } catch {
      this._changeError = 'adopt_failed';
    } finally {
      this._busyChange = false;
      this.requestUpdate();
    }
  }

  async _rebaseChanges() {
    try {
      const kinds = [...new Set(this._edits.map(edit => edit.object_kind))];
      const responses = await Promise.all(kinds.map(object_kind =>
        this.hass.callWS({type: 'heima/v3/objects/list', object_kind})));
      const generation = commonGeneration(responses);
      const objects = Object.fromEntries(kinds.map((kind, index) => [kind, responses[index].objects]));
      const {edits, conflicts} = rebaseEdits(this._edits, objects);
      this._edits = edits;
      this._conflicts = conflicts;
      this._baseGeneration = generation;
      this._preview = null;
      this._operationId = null;
      if (conflicts.length) this._changeError = 'resolve_conflicts';
      else { this._changeError = null; this._busyChange = false; await this._previewChanges(); }
      this.requestUpdate();
    } catch { this._changeError = 'rebase_failed'; }
  }

  async _applyChanges() {
    if (!previewReady(this._preview) || this._conflicts.length || this._busyChange) return;
    this._busyChange = true;
    this._changeError = null;
    this._operationId = retryOperationId(this._operationId);
    const hadOpenGoal = Boolean(this._openGoalDraft);
    try {
      await this.hass.callWS({type: 'heima/v3/change_set/apply',
        change_set: changeSet(this._baseGeneration, this._edits),
        impact_fingerprint: reviewedFingerprint(this._preview),
        operation_id: this._operationId});
      this._edits = [];
      this._changeGroups = [];
      this._changeKeptEdits = [];
      this._openGoalDraft = null;
      if (this._draft?.goalLabel) this._draft = null;
      this._preview = null;
      this._conflicts = [];
      this._operationId = null;
      const returnAddress = this._changesReturnAddress;
      this._changesReturnAddress = null;
      this._navigate(returnAddress?.section || 'overview', returnAddress?.type,
        returnAddress?.id, {room: returnAddress?.room, step: returnAddress?.step},
        {loadReads: false});
      this._showToast();
      if (hadOpenGoal) this._toast = this._t('goal_apply_draft_notice');
      await this._loadSession();
      await this._loadObjects();
      await this._loadSetupProgress();
      await this._loadPanelReads();
    } catch (error) {
      this._changeError = error.code === 'conflict' ? 'base_changed' : 'apply_failed';
      if (error.code === 'conflict') await this._rebaseChanges();
    } finally { this._busyChange = false; this.requestUpdate(); }
  }

  _renderChangesLink() {
    if (!this._edits.length) return '';
    return html`<ha-button class="change-summary" @click=${() => this._openChanges()}>
      ${this._t('review_changes', {count: this._edits.length})}</ha-button>`;
  }

  _changeVerb(operation) {
    return operation === 'add' ? this._t('new_change')
      : operation === 'remove' ? this._t('remove_change') : this._t('change_change');
  }

  _effectiveEditName(edit) {
    const saved = (this._items?.[edit.object_kind] || []).find(item =>
      item.object_id === edit.object_id);
    const name = this._objectName(edit.object_kind, edit.payload || saved?.definition, '');
    if (name) return name;
    return '';
  }

  _warningReactionName(id) {
    const edit = this._edits.find(item => item.object_kind === 'reaction' && item.object_id === id);
    if (edit) return this._effectiveEditName(edit) || id;
    const saved = (this._items?.reaction || []).find(item => item.object_id === id);
    return this._objectName('reaction', saved?.definition, '') || id;
  }

  _schemaFieldFor(kind, path) {
    const fields = this._formSchemas?.[kind]?.fields || [];
    const parts = path.split('/').filter(Boolean);
    let name = parts.at(-1);
    const arrayItem = /^\d+$/.test(name || '');
    if (arrayItem) name = parts.at(-2);
    const visit = rows => (rows || []).flatMap(field => [field,
      ...visit(field.item_fields), ...visit(field.variants?.flatMap(item => item.fields || []))]);
    const field = visit(fields).find(item =>
      item.field_path?.split('/').filter(Boolean).at(-1) === name);
    if (arrayItem && field?.widget === 'list') return field.item_fields?.find(item =>
      item.field_path === '') || field.item_fields?.[0] || field;
    return field;
  }

  _changeFieldLabel(path) {
    const parts = path.split('/').filter(Boolean);
    let name = parts.at(-1);
    if (/^\d+$/.test(name || '')) name = parts.at(-2);
    return this._t(`field.${name || ''}`);
  }

  _changeValue(kind, path, value) {
    if (value === null || value === undefined) return this._t('empty_value');
    const field = this._schemaFieldFor(kind, path);
    if (field?.widget === 'location' || path.endsWith('/where') || path.endsWith('/subject'))
      return locationLabel(value, (refKind, id) => this._objectName(refKind,
        (this._items[refKind] || []).find(item => item.object_id === id)?.definition, id),
      key => this._t(key), this.hass?.locale?.language || 'en');
    if (Array.isArray(value)) return value.map((item, index) =>
      this._changeValue(kind, `${path}/${index}`, item)).join(', ');
    if (typeof value === 'object') {
      const parts = Object.entries(value).map(([key, item]) =>
        `${this._t(`field.${key}`)}: ${this._changeValue(kind, `${path}/${key}`, item)}`);
      return parts.join(', ');
    }
    if (kind === 'reaction') {
      const key = path.split('/').filter(Boolean).at(-1);
      const label = this._reactionValueLabel(key, value);
      if (label !== undefined) return label;
    }
    if (field?.widget === 'choice') {
      if (field.reference) return referenceLabel(field, value,
        path.split('/').filter(Boolean).at(-1), this._items, this._edits,
        key => this._t(key), this.hass?.locale?.language || 'en',
        (refKind, definition) => this._objectName(refKind, definition, ''));
      const choices = field.choices || [];
      const index = choices.findIndex((choice, i) => choice === value ||
        field.choice_values?.[i]?.[''] === value);
      if (index >= 0) return this._t(`choice.${path.split('/').filter(Boolean).at(-1)}.${value}`) ||
        this._t(choices[index]) || String(value);
    }
    if (typeof value === 'boolean') return this._t(value ? 'yes' : 'no');
    return String(value);
  }

  _reactionValueLabel(key, value) {
    const kind = {actuator_id: 'actuator', guard_profile_id: 'guard_profile',
      sensor_id: 'sensor', room_id: 'room', zone_id: 'zone'}[key];
    if (kind) {
      const object = candidateObjects(kind, this._items, this._edits)
        .find(item => item.id === value);
      return this._objectName(kind, object?.definition, this._t(`kind.${kind}`));
    }
    if (key === 'action_intent') return this._t(`action_intent.${value}`) || value;
    return undefined;
  }

  _leafValueRows(kind, value, prefix = '') {
    if (value && typeof value === 'object' && !Array.isArray(value))
      return Object.entries(value).flatMap(([key, item]) =>
        this._leafValueRows(kind, item, `${prefix}/${key}`));
    if (Array.isArray(value)) return value.flatMap((item, index) =>
      this._leafValueRows(kind, item, `${prefix}/${index}`));
    return [{path: prefix, label: this._changeFieldLabel(prefix) || this._t(`kind.${kind}`),
      value: this._changeValue(kind, prefix, value)}];
  }

  _conflictRows(edit, current) {
    if (!current) return [];
    const oldRows = new Map(this._leafValueRows(edit.object_kind, current.definition)
      .map(row => [row.path, row]));
    const newRows = new Map(this._leafValueRows(edit.object_kind, edit.payload)
      .map(row => [row.path, row]));
    return [...new Set([...oldRows.keys(), ...newRows.keys()])].filter(path =>
      oldRows.get(path)?.value !== newRows.get(path)?.value).map(path => ({
      label: this._changeFieldLabel(path),
      current: oldRows.get(path)?.value ?? this._t('empty_value'),
      edited: newRows.get(path)?.value ?? this._t('empty_value')}));
  }

  _renderChangeSetPage() {
    const validationNotice = this._validationUnavailable
      ? html`<p role="alert">${this._t('validation_unavailable')}</p>` : '';
    if (!this._edits.length) return html`<div class="empty">${validationNotice}
      <p>${this._t('no_staged_changes')}</p></div>`;
    const preview = this._preview;
    const groups = (this._changeGroups || []).map(group => ({...group,
      edits: editsForGroup(this._edits, group)})).filter(group => group.edits.length);
    return html`<section class="change-set" aria-label=${this._t('change_set')}>
      ${validationNotice}
      ${this._goalPrompt ? this._renderGoalPrompt() : ''}
      ${this._openGoalDraft ? html`<p role="status">${this._t('goal_apply_draft_warning')}</p>` : ''}
      ${this._changeKeptEdits?.length ? html`<p role="status">${this._t('change_kept_edits',
        {names: this._changeKeptEdits.join(', ')})}</p>` : ''}
      <div class="change-groups">${groups.map(group => {
        const title = group.type === 'goal' ? this._t('change_group_goal', {name:
          group.draft?.goalLabel || this._t('kind.reaction')})
          : group.type === 'adoptions' ? this._t('change_group_adoptions')
            : group.type === 'reaction_group' ? this._t('change_group_reaction', {name: group.label ||
              this._effectiveEditName(group.edits[0])})
              : group.type === 'remove' ? this._t('change_group_remove')
                : group.type === 'batch' ? this._t('change_group_batch')
                  : this._t('change_group_object', {name: this._effectiveEditName(group.edits[0])});
        const rows = group.edits.map(edit => {
          const change = (preview?.changes || []).find(item =>
            item.object_kind === edit.object_kind && item.object_id === edit.object_id);
          return html`<li class="row">
          <span class="nm">${this._changeVerb(edit.operation)} ${this._t(`kind.${edit.object_kind}`)}${
            this._effectiveEditName(edit) ? ` ${this._effectiveEditName(edit)}` : ''}</span>
          ${edit.operation === 'replace' ? html`<ul class="change-fields">${(change?.fields || [])
            .map(field => html`<li>${this._changeFieldLabel(field.field_path)}:
              ${this._changeValue(edit.object_kind, field.field_path, field.old)} →
              ${this._changeValue(edit.object_kind, field.field_path, field.new)}</li>`)}</ul>
            ${change && !change.fields?.length
              ? html`<p class="hint">${this._t('preview_no_field_change')}</p>` : ''}` : ''}
          ${group.type === 'batch' || group.type === 'adoptions' ? html`<ha-button
            @click=${() => this._reopenChangeGroup({...group, editKeys: [changeEditKey(edit)]})}
            >${this._t('reopen_change')}</ha-button>` : ''}
        </li>`;});
        return html`<article class="change-group"><h3>${title}</h3><ul class="rows">${rows}</ul>
          <div class="actions">
            ${group.type !== 'batch' && group.type !== 'adoptions' ? html`<ha-button
              @click=${() => this._reopenChangeGroup(group)}>${this._t('reopen_change')}</ha-button>` : ''}
            <ha-button @click=${() => this._discardChangeGroup(group)}>${this._t('discard_change')}</ha-button>
          </div></article>`;
      })}</div>
      ${this._changeError ? html`<p role="alert">${this._t(this._changeError)}</p>` : ''}
      ${(this._conflicts || []).map(({edit, current}) => html`<section class="change-conflict" role="alert">
        <h3>${this._t('edit_conflict', {kind: this._t(`kind.${edit.object_kind}`),
          name: this._effectiveEditName(edit)})}</h3>
        ${current ? html`<ul>${this._conflictRows(edit, current).map(row => html`<li>
          ${row.label}: ${this._t('current_value', {value: row.current})} ·
          ${this._t('edited_value', {value: row.edited})}</li>`)}</ul>` : html`<p>${this._t('object_removed')}</p>`}
        ${edit.operation === 'add' ? html`<ha-button @click=${() => this._editStagedAdd(edit)}>${this._t('reopen_change')}</ha-button>` : ''}
        <ha-button @click=${() => this._discardEdit(edit)}>${this._t('discard_change')}</ha-button></section>`)}
      ${preview ? html`<div class="preview">
        <section><h3>${this._t('house_effects')}</h3>
          ${(preview.warnings || []).map(warning => html`<p class="banner">
            ${this._t('reaction_overlap_warning', {
              name: this._warningReactionName(warning.object_id),
              other: this._warningReactionName(warning.params.reference_id)})}
            <ha-button @click=${() => this._navigate('automations', 'reaction', warning.object_id)}
              >${this._warningReactionName(warning.object_id)}</ha-button>
            <ha-button @click=${() => this._navigate('automations', 'reaction', warning.params.reference_id)}
              >${this._warningReactionName(warning.params.reference_id)}</ha-button></p>`)}
          ${this._edits.filter(edit => edit.object_kind === 'reaction' &&
          edit.operation === 'replace').map(edit => html`<p>${
              this._t('reaction_adopted_trial', {name: this._effectiveEditName(edit)})}</p>`)}
          ${preview.impact?.entries.length ? html`${(() => {
            const adoptable = adoptableReactionIds(preview.impact.entries, this._reactionItems);
            return html`${preview.impact.entries.map(entry => {
              const canAdopt = adoptable.includes(entry.consumer_id);
              return html`<p>${this._t(canAdopt ? `impact.${entry.classification}_reaction`
                : `impact.${entry.classification}`, {id: entry.consumer_id})}
                ${canAdopt ? html`<ha-button ?disabled=${this._busyChange}
                  @click=${() => this._adoptReactions([entry.consumer_id])}>${this._t('adopt_change')}</ha-button>` : ''}
                <ha-button @click=${() => this._navigate(entry.layer === 'layer5' ? 'automations' : 'devices')}
                  >${this._t('open_related')}</ha-button></p>`;
            })}${adoptable.length ? html`<ha-button ?disabled=${this._busyChange}
              @click=${() => this._adoptReactions(adoptable)}>${this._t('adopt_all')}</ha-button>` : ''}`;
          })()}` : !(preview.warnings || []).length ? html`<p class="hint">${this._t('no_effects')}</p>` : ''}</section>
        <section><h3>${this._t('blocking_errors')}</h3>
          ${preview.errors.length ? preview.errors.map(error => html`<p role="alert">
            ${error.params?.reference_kind === 'household_consent_authority'
              ? html`${this._t('remove_consent_authority_first', {id: error.object_id})}
                <ha-button @click=${() => this._navigate('people')}>${this._t('open_related')}</ha-button>`
              : html`${this._errorObject(error)} ${this._errorText(error)}`}</p>`)
            : html`<p class="ok-item">${this._t('no_errors')}</p>`}</section>
        <div class="actions"><ha-button class="outlined" ?disabled=${this._busyChange}
          @click=${() => this._discardAllChanges()}>${this._t('discard_all')}</ha-button>
          <ha-button class="primary" ?disabled=${this._busyChange || !previewReady(preview) ||
            !!(this._conflicts || []).length} @click=${() => this._applyChanges()}>${this._t('apply_changes')}</ha-button></div>
      </div>` : html`<p class="hint">${this._t('loading')}</p>`}
    </section>`;
  }

  // The object whose form shows the errors; others keep their own reference (Layer 8 §6.3).
  _errorOwner() {
    if (this._draft) {
      const {kind, id, payload} = this._draft;
      return {kind, id: objectIdFor(kind, payload, id)};
    }
    return {kind: this._address.type, id: this._selected?.object_id};
  }

  _errorObject(error) {
    return this._t('error_object', {kind: this._t(`kind.${error.object_kind}`), id: error.object_id});
  }

  _errorText(error) {
    const params = {...error.params};
    if (params.reference_kind) params.reference_kind = this._t(`reference_kind.${params.reference_kind}`);
    return this._t(`staging_error.${error.code}`, params);
  }

  _visibleFieldErrors(path) {
    if (!this._draft) return fieldErrors(this._errors, path, this._errorOwner());
    if (!this._draft.saveAttempted && !(this._draft.touchedPaths || []).some(touched =>
      touched === path || path.startsWith(`${touched}/`) || touched.startsWith(`${path}/`))) return [];
    return fieldErrors(this._errors, path, this._errorOwner()).map(error => {
      if (error.code !== 'invalid_type') return error;
      const value = path.slice(1).split('/').reduce((part, key) => part?.[key], this._draft.payload);
      return value === null || value === '' || value === undefined
        ? {...error, code: 'required'} : error;
    });
  }

  _renderErrors(path) {
    return this._visibleFieldErrors(path).map(error => this._renderError(error));
  }

  _producerRequirementCard(path, requirement, variantLabel) {
    if (!this._visibleFieldErrors(path).some(error =>
      error.code === 'unknown_reference')) return '';
    const {kind, id} = this._errorOwner();
    const consumer = referenceLabel({reference: kind}, id, '', this._items, this._edits,
      key => this._t(key), this.hass?.locale?.language || 'en',
      (kind, definition) => this._objectName(kind, definition, id));
    const subject = requirement.fact_type || (requirement.slot ? `slot.${requirement.slot}` : variantLabel);
    const key = {source: 'producer_requirement', source_id: `${kind}:${id}:${path}`};
    return html`<div class="suggestion producer-requirement" data-source=${key.source}
      data-source-id=${key.source_id}>
      <p>${subject} · ${consumer}</p>
      <ha-button @click=${() => this._startProducerFlow(path, requirement)}>${this._t('accept_suggestion')}</ha-button>
    </div>`;
  }

  _schemaPath(prefix, fieldPath) {
    return `${prefix}${fieldPath}` || prefix || '';
  }

  _schemaFieldName(field, prefix) {
    const path = this._schemaPath(prefix, field.field_path);
    return path.split('/').filter(Boolean).at(-1) || this._draft.kind;
  }

  _setSchemaField(path, raw, field) {
    const condition = path.startsWith('/bindings/') && this._draft?.goalLabel;
    const current = condition ? this._draft.conditionsProfile : this._draft.payload;
    let payload;
    if (field.choice_values) {
      const index = field.choices.indexOf(raw);
      const values = field.choice_values[index];
      payload = current;
      if (field.field_path === '') {
        let existing = current;
        for (const part of path.slice(1).split('/')) {
          existing = existing?.[part.replaceAll('~1', '/').replaceAll('~0', '~')];
        }
        if (existing === null) payload = setPayloadField(payload, path, {});
      }
      for (const [relative, value] of Object.entries(values || {})) {
        payload = setPayloadField(payload, `${path}${relative}`, value);
      }
    } else if (field.widget === 'number') {
      payload = setPayloadField(current, path, raw === '' ? null : Number(raw));
    } else if (field.widget === 'boolean') {
      payload = setPayloadField(current, path, raw === '' ? null : raw === 'true');
    } else {
      payload = setPayloadField(current, path, raw);
    }
    if (path.endsWith('/canonical_binding/fact_type') && path.startsWith('/bindings/')) {
      const bindingPath = path.replace(/\/fact_type$/, '');
      const parts = path.slice(1).split('/');
      const binding = current?.bindings?.[Number(parts[1])]?.canonical_binding;
      if (binding?.kind === 'reading') {
        const producers = [...(this._items.sensor || []).map(item => item.definition),
          ...this._edits.filter(edit => edit.object_kind === 'sensor' && edit.operation === 'add')
            .map(edit => edit.payload)];
        const sensor = producers.find(item => item?.fact_type === raw && item?.where?.scope === 'casa');
        payload = setPayloadField(payload, `${bindingPath}/unit`, sensor?.unit_contract?.canonical_unit || sensor?.unit || null);
      }
    }
    if (condition) this._setConditionProfile(payload);
    else this._setDraftPayload(path, payload);
  }

  _renderSchemaFields(fields, value, prefix = '', advancedMode = false, parentName = '', mapValue = false,
    variantLabel = '') {
    const isAdvanced = field => {
      const path = this._schemaPath(prefix, field.field_path);
      if (/^\/bindings\/\d+\/canonical_binding\/where$/.test(path)) return true;
      const name = field.field_path.split('/').at(-1);
      const baselinePath = path.slice(1).split('/');
      const baselineKey = baselinePath.pop();
      const baselineParent = baselinePath.reduce((part, key) => part?.[key],
        this._draft?.decisionBaseline);
      const hasBaselineValue = baselineParent != null && Object.hasOwn(baselineParent, baselineKey) &&
        (baselineParent[baselineKey] !== null || !field.required_decision);
      const prefilled = this._draft?.suggestion && this._draft?.decisionBaseline && hasBaselineValue;
      const visible = this._draft?.deviceFlow && path === '/hold_duration' ||
        field.widget === 'variant' && value?.[name]?.scope === 'room' ||
        value?.scope === 'room' && ['room_id', 'scope'].includes(name);
      return !visible && !requiredDecision(this._draft?.requiredDecisions || [], path) &&
        (Boolean(field.advanced) || Boolean(prefilled));
    };
    const matching = fields.filter(field => isAdvanced(field) === advancedMode);
    const regular = matching.map(field => this._renderSchemaField(field, value, prefix, false, parentName,
      mapValue, variantLabel));
    const advanced = advancedMode ? [] : fields.filter(isAdvanced);
    if (!advanced.length) return regular;
    const hasAdvancedError = advanced.some(field => {
      const path = this._schemaPath(prefix, field.field_path);
      return this._errors.some(error =>
        (error.field_path === path || error.field_path?.startsWith(`${path}/`)) &&
        (this._draft?.saveAttempted || (this._draft?.touchedPaths || []).some(touched =>
          touched === path || touched.startsWith(`${path}/`))));
    });
    return [...regular, html`<ha-expansion-panel ?open=${hasAdvancedError}><summary>${this._t('advanced')}</summary>
      ${advanced.map(field => this._renderSchemaField(field, value, prefix, true, parentName,
        mapValue, variantLabel))}</ha-expansion-panel>`];
  }

  _variantDefault(path, variant) {
    if (path.startsWith('/bindings/') && variant?.variant === 'opening_security')
      return {...structuredClone(variant.default),
        canonical_binding: openingSecurityBinding(this._items, this._edits)};
    return variant?.default ?? null;
  }

  _renderSchemaField(field, parent, prefix, advancedMode = false, parentName = '', mapValue = false,
    variantLabel = '') {
    const path = this._schemaPath(prefix, field.field_path);
    const name = field.field_path === '' ? parentName : this._schemaFieldName(field, prefix);
    const required = field.required_decision || requiredDecision(this._draft?.requiredDecisions || [], path);
    const value = field.field_path === '' ? parent : parent?.[name];
    const label = `${this._t(`field.${name}`)}${required ? ` · ${this._t('required_field')}` : ''}`;
    const readonly = this._readonlyPage || isReadonlyField(path, this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields);
    if (field.widget === 'object') return html`<fieldset><legend>${label}</legend>
      ${this._renderErrors(path)}${this._renderSchemaFields(field.item_fields || [], value || {}, path, false,
        name, false, variantLabel)}</fieldset>`;
    if (field.widget === 'list') {
      const items = Array.isArray(value) ? value : [];
      const fixed = field.length !== null && field.length !== undefined;
      return html`<fieldset><legend>${label}</legend>${this._renderErrors(path)}
        ${items.map((item, index) => {
          const itemPath = `${path}/${index}`;
          return html`<div class="array-item">${this._renderErrors(itemPath)}
            ${this._renderSchemaFields(field.item_fields || [], item, itemPath, false, name, false, variantLabel)}
            ${!readonly && !fixed ? html`<ha-button @click=${() => this._removeSchemaItem(path, index)}>${this._t('remove_item')}</ha-button>` : ''}
          </div>`;
        })}
        ${!readonly && !fixed ? html`<ha-button @click=${() => this._addSchemaItem(path, field.item_fields || [])}>${this._t('add_item')}</ha-button>` : ''}
      </fieldset>`;
    }
    if (field.widget === 'map') return html`<fieldset><legend>${label}</legend>${this._renderErrors(path)}
      ${Object.entries(value || {}).map(([key, item]) => {
        const itemPath = `${path}/${key.replaceAll('~', '~0').replaceAll('/', '~1')}`;
        return html`<div class="array-item"><ha-input aria-label=${this._t('map_key')}
          .value=${key} ?readonly=${readonly} @change=${event => this._renameMapKey(path, key, event.target.value)}></ha-input>
          ${this._renderSchemaFields(field.item_fields || [], item, itemPath, false, name, true, variantLabel)}
          ${!readonly ? html`<ha-button @click=${() => this._removeMapItem(path, key)}>${this._t('remove_item')}</ha-button>` : ''}</div>`;
      })}
      ${!readonly ? html`<ha-button @click=${() => this._addMapItem(path, field.item_fields || [])}>${this._t('add_item')}</ha-button>` : ''}
    </fieldset>`;
    if (field.widget === 'variant') {
      const selected = schemaVariantFor(field, value);
      if (!this._readonlyPage && value?.scope === 'room' && value.room_id &&
        selected?.widget === 'object') {
        const environmentalWhere = path === '/where' && this._draft?.kind === 'sensor' &&
          [this._draft.suggestion?.template_id, this._draft.templateChoice]
            .some(id => id?.startsWith('layer2.environmental.'));
        return html`<ha-expansion-panel><summary>${this._t('room_summary',
          {room: this._roomName(value.room_id)})} · ${this._t('change_room')}</summary>
          <ha-select .label=${this._t(`field.${name}`)} .value=${selected.variant}
            @change=${event => this._replaceSchemaValue(path,
              field.variants.find(item => item.variant === event.target.value)?.default ?? null)}>
            ${(field.variants || []).map(item => html`<option value=${item.variant}
              ?selected=${selected.variant === item.variant}>${this._t(environmentalWhere && item.variant === 'casa'
                ? 'scope.casa.outdoor' : `variant.${name}.${item.variant}`) ||
                this._t(`variant.${item.variant}`)}</option>`)}</ha-select>
          ${environmentalWhere ? html`<p class="hint">${this._t('scope.casa.outdoor.help')}</p>` : ''}
          ${this._renderSchemaFields((selected.item_fields || []).filter(item =>
            !['/zone_id', '/room_ids'].includes(item.field_path)), value, path, false, name)}
          ${this._renderErrors(path)}</ha-expansion-panel>`;
      }
      const environmentalWhere = path === '/where' && this._draft?.kind === 'sensor' &&
        [this._draft.suggestion?.template_id, this._draft.templateChoice]
          .some(id => id?.startsWith('layer2.environmental.'));
      const variantKey = variant => environmentalWhere && variant === 'casa'
        ? 'scope.casa.outdoor' : `variant.${name}.${variant}`;
      return html`<fieldset>${mapValue ? '' : html`<legend>${label}</legend>`}
        <ha-select .label=${this._t(`field.${name}`)} .value=${selected?.variant || ''} ?disabled=${readonly}
          @change=${event => this._replaceSchemaValue(path,
            this._variantDefault(path, field.variants.find(item => item.variant === event.target.value)))}>
          <option value="">${this._t('choose_variant')}</option>${(field.variants || []).map(item => html`
            <option value=${item.variant} ?selected=${selected?.variant === item.variant}>
              ${this._t(variantKey(item.variant)) || this._t(`variant.${item.variant}`)}</option>`)}</ha-select>
        ${environmentalWhere ? html`<p class="hint">${this._t('scope.casa.outdoor.help')}</p>` : ''}
        ${selected?.widget === 'list' ? this._renderSchemaField({...field, widget: 'list',
          item_fields: selected.item_fields, default: selected.default}, parent, prefix) : ''}
        ${selected?.widget === 'object' && selected.item_fields ? this._renderSchemaFields(selected.item_fields.filter(item =>
          !Object.keys(selected.match || {}).some(key =>
            (key.startsWith('/') ? key.slice(1).split('/')[0].replaceAll('~1', '/').replaceAll('~0', '~') : key)
              === item.field_path.slice(1))), value, path, false, name, false,
          this._t(variantKey(selected.variant))) : ''}
        ${selected && selected.variant !== 'null' && !selected.item_fields && selected.widget !== 'object'
          ? this._renderSchemaScalar(selected, value, path, name, required, readonly, label, true) : ''}
        ${this._renderErrors(path)}</fieldset>`;
    }
    return this._renderSchemaScalar(field, value, path, name, required, readonly, label, mapValue,
      variantLabel);
  }

  _replaceSchemaValue(path, value) {
    const condition = path.startsWith('/bindings/') && this._draft?.goalLabel;
    const payload = structuredClone(condition ? this._draft.conditionsProfile : this._draft.payload);
    const parts = path.slice(1).split('/').map(part => part.replaceAll('~1', '/').replaceAll('~0', '~'));
    let parent = payload;
    for (const part of parts.slice(0, -1)) parent = parent[part];
    parent[parts.at(-1)] = structuredClone(value);
    if (condition) this._setConditionProfile(payload);
    else this._setDraftPayload(path, payload);
  }

  _renderSchemaScalar(field, value, path, name, required, readonly, label = this._t(`field.${name}`),
    hideLabel = false, variantLabel = '') {
    const controlLabel = this._t(`field.${name}`);
    if (field.requirement && /^\/bindings\/\d+\/canonical_binding\/fact_type$/.test(path)) {
      const where = this._draft?.goalLabel
        ? this._draft.conditionsProfile?.bindings?.[Number(path.split('/')[2])]?.canonical_binding?.where
        : this._draft?.payload?.bindings?.[Number(path.split('/')[2])]?.canonical_binding?.where;
      const producers = this._requirementProducers(field.requirement);
      const selected = producers.find(item =>
        (item.kind === 'sensor' ? item.definition.fact_type : item.definition.produces) === value &&
        this._goalPlaceKey(item.definition.where) === this._goalPlaceKey(where));
      return html`<label>${hideLabel ? '' : this._t('field.producer')}<ha-select
        .label=${this._t('field.producer')} .value=${selected ? `${selected.kind}:${selected.id}` : ''}
        ?required=${required} ?disabled=${readonly}
        @change=${event => this._selectRequirementProducer(path, producers.find(item =>
          `${item.kind}:${item.id}` === event.target.value))}>
        <option value=""></option>${producers.map(item => html`<option value=${`${item.kind}:${item.id}`}
          ?selected=${item === selected}>${this._objectName(item.kind, item.definition, item.id)}</option>`)}
        </ha-select>${this._renderErrors(path)}</label>${!readonly ? html`<ha-button
          @click=${() => this._startProducerFlow(path, field.requirement)}>${this._t('create_from_ha_entity')}</ha-button>` : ''}
        ${field.requirement && !readonly ? this._producerRequirementCard(path, field.requirement,
          variantLabel) : ''}`;
    }
    if (this._draft?.templateChoice &&
      ((this._draft.kind === 'sensor' && path === '/binding/entity_id') ||
        (this._draft.kind === 'actuator' && path === '/entity_id'))) return '';
    if (field.widget === 'choice') {
      const offered = field.reference ? referenceChoices(field, value, this._items, this._edits) :
        {choices: field.choices || [], values: field.choice_values, selected: value ?? ''};
      const language = this.hass?.locale?.language || 'en';
      return html`<label>${hideLabel ? '' : label}<ha-select .label=${controlLabel}
         .value=${offered.selected}
        ?required=${required} ?disabled=${readonly} @change=${event => this._setSchemaField(path,
          event.target.value, {...field, choices: offered.choices, choice_values: offered.values})}>
        <option value=""></option>${offered.choices.map(choice => html`<option value=${choice}
          ?selected=${choice === offered.selected}>
          ${field.reference ? referenceLabel(field, choice, name, this._items || {}, this._edits || [],
            key => this._t(key), language,
            (kind, definition) => this._objectName(kind, definition, choice)) :
            (this._t(`choice.${name}.${choice}`) || choice)}</option>`)}</ha-select>
        ${this._renderErrors(path)}</label>${field.requirement?.fusion && !readonly ? html`
          <ha-button @click=${() => this._startProducerFlow(path, field.requirement)}
            >${this._t('create_from_ha_entity')}</ha-button>` : ''}
        ${field.requirement && !readonly ? this._producerRequirementCard(path, field.requirement,
          variantLabel) : ''}`;
    }
    if (field.widget === 'ha_picker') {
      const registry = field.picker?.registry;
      const filters = field.picker || {};
      const changed = event => this._setHAPickerField(path,
        event.detail?.value ?? event.target.value ?? null, registry);
      if (registry === 'entity') return html`<label>${hideLabel ? '' : label}<ha-entity-picker
        aria-label=${label}
        .hass=${this.hass} .value=${value ?? ''}
        .includeDomains=${filters.domains?.length ? filters.domains : undefined}
        .includeDeviceClasses=${filters.device_classes?.length ? filters.device_classes : undefined}
        ?disabled=${readonly}
        ?required=${required} @value-changed=${changed} @change=${changed}></ha-entity-picker>
        ${this._renderErrors(path)}</label>`;
      if (registry === 'area') return html`<label>${hideLabel ? '' : label}<ha-area-picker
        aria-label=${label} .hass=${this.hass}
        .value=${value ?? ''} ?disabled=${readonly} ?required=${required}
        @value-changed=${changed} @change=${changed}></ha-area-picker>${this._renderErrors(path)}</label>`;
      if (registry === 'device') return html`<label>${hideLabel ? '' : label}<ha-device-picker
        aria-label=${label} .hass=${this.hass}
        .value=${value ?? ''} ?disabled=${readonly} ?required=${required}
        @value-changed=${changed} @change=${changed}></ha-device-picker>${this._renderErrors(path)}</label>`;
      return html`<label>${hideLabel ? '' : label}<ha-generic-picker
        aria-label=${label} .label=${label} .value=${value ?? ''}
        .getItems=${this._personPickerItems} .valueRenderer=${id =>
          this._haPersons.find(person => person.id === id)?.name || id}
        ?disabled=${readonly} ?required=${required} @value-changed=${changed}>
        </ha-generic-picker>${this._renderErrors(path)}</label>`;
    }
    if (field.widget === 'boolean') return html`<label>${hideLabel ? '' : label}<ha-select
      .label=${controlLabel}  .value=${value === null ? '' : String(value)}
      ?required=${required} ?disabled=${readonly} @change=${event => this._setSchemaField(path, event.target.value, field)}>
      <option value=""></option><option value="true">${this._t('yes')}</option><option value="false">${this._t('no')}</option>
      </ha-select>${this._renderErrors(path)}</label>`;
    if (field.widget === 'duration') return html`<label>${hideLabel ? '' : label}<ha-input type="number"
      .label=${controlLabel}
      .value=${value?.seconds ?? ''} ?readonly=${readonly} @input=${event => this._setField(`${path}/seconds`,
        event.target.value === '' ? null : Number(event.target.value))}></ha-input>${this._renderErrors(path)}</label>`;
    return html`<label>${hideLabel ? '' : label}<ha-input type=${field.widget === 'number' ? 'number' : 'text'}
      .label=${controlLabel}
      .value=${value ?? ''} ?required=${required} ?readonly=${readonly}
      @input=${event => this._setSchemaField(path, event.target.value, field)}></ha-input>${this._renderErrors(path)}</label>`;
  }

  async _setHAPickerField(path, value, registry) {
    this._setField(path, value);
    if (!value) {
      if (registry === 'person' && path === '/ha_person_id' &&
        Object.hasOwn(this._draft.payload, 'ha_user_id'))
        this._replaceSchemaValue('/ha_user_id', null);
      if (registry === 'entity' && Object.hasOwn(this._draft.payload, 'device_id'))
        this._replaceSchemaValue('/device_id', null);
      return;
    }
    if (!this.hass) return;
    let relatedPath; let relatedValue;
    try {
      if (registry === 'person' && path === '/ha_person_id' &&
        Object.hasOwn(this._draft.payload, 'ha_user_id')) {
        const persons = await this.hass.callWS({type: 'person/list'});
        const person = [...(persons.storage || []), ...(persons.config || [])]
          .find(item => item.id === value);
        relatedPath = '/ha_user_id'; relatedValue = person?.user_id ?? null;
      } else if (registry === 'entity') {
        const entities = await this.hass.callWS({type: 'config/entity_registry/list'});
        if (Object.hasOwn(this._draft.payload, 'device_id')) {
          relatedPath = '/device_id';
          relatedValue = entities.find(item => item.entity_id === value)?.device_id ?? null;
        }
      }
      const current = path.slice(1).split('/').reduce((item, part) => item?.[part],
        this._draft?.payload);
      if (relatedPath && current === value) this._replaceSchemaValue(relatedPath, relatedValue);
    } catch {
      this._validationUnavailable = true;
    }
  }

  _changeSchemaList(path, change) {
    const payload = structuredClone(this._draft.payload);
    let items = payload;
    for (const part of path.slice(1).split('/')) items = items[part.replaceAll('~1', '/').replaceAll('~0', '~')];
    change(items);
    this._draft = {...this._draft, payload};
    this._validateDraft();
  }

  _addSchemaItem(path, fields) { this._changeSchemaList(path, items => items.push(defaultListItem(fields))); }
  _removeSchemaItem(path, index) { this._changeSchemaList(path, items => items.splice(index, 1)); }
  _addMapItem(path, fields) {
    const payload = structuredClone(this._draft.payload);
    let map = payload;
    for (const part of path.slice(1).split('/')) map = map[part.replaceAll('~1', '/').replaceAll('~0', '~')];
    let key = ''; let suffix = 2;
    while (Object.hasOwn(map, key)) key = `key_${suffix++}`;
    map[key] = defaultListItem(fields);
    this._draft = {...this._draft, payload};
    this._validateDraft();
  }
  _removeMapItem(path, key) {
    const payload = structuredClone(this._draft.payload);
    let map = payload;
    for (const part of path.slice(1).split('/')) map = map[part.replaceAll('~1', '/').replaceAll('~0', '~')];
    delete map[key];
    this._draft = {...this._draft, payload};
    this._validateDraft();
  }
  _renameMapKey(path, oldKey, newKey) {
    if (!newKey || newKey === oldKey) return;
    const payload = structuredClone(this._draft.payload);
    let map = payload;
    for (const part of path.slice(1).split('/')) map = map[part.replaceAll('~1', '/').replaceAll('~0', '~')];
    if (Object.hasOwn(map, newKey)) return;
    map[newKey] = map[oldKey];
    delete map[oldKey];
    this._draft = {...this._draft, payload};
    this._validateDraft();
  }

  _renderError(error, showPath = false) {
    const field = error.field_path && this._draft?.schema?.fields?.find(item =>
      item.field_path === error.field_path);
    const fieldName = field?.label_key ? this._t(field.label_key)
      : error.field_path ? this._t(`field.${error.field_path.split('/').filter(Boolean).at(-1)}`) : '';
    return html`<span class="field-error" role="alert">${foreignError(error, this._errorOwner())
      ? html`${this._errorObject(error)} ` : ''}${showPath && error.field_path
      ? html`${fieldName}: ` : ''}${this._errorText(error)}
      ${error.code === 'out_of_range' && error.params?.min !== undefined && error.params?.max !== undefined
        ? this._t('staging_error.range_bounds', error.params) : ''}</span>`;
  }

  _renderDeviceOffers() {
    const flow = this._deviceFlow;
    if (!flow || this._draft?.kind !== 'reaction') return '';
    const templates = this._deviceTemplates();
    const offers = flow.kind === 'sensor' ? generatedProducerOffers(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions, this._formSchemas.sensor?.templates).suggestions : (() => {
      const member = flow.need ? this._goalNeedMember(flow.need)
        : flow.path.slice(1).split('/').reduce((value, part) => value?.[part], this._draft.payload);
      return memberChannelOffers(member, this._draft.payload.subject, this._draft.descriptor,
        this._suggestions, this._formSchemas.actuator?.templates,
        this._items, this._edits).suggestions;
    })();
    const rows = flow.showAll ? this._deviceEntities.filter(row => this._deviceTemplateFor(row)) : [];
    return html`<div class="device-offers">
      ${offers.map(item => html`<ha-button @click=${() => this._chooseDeviceSuggestion(item)}
        >${item.definition.display_name || item.key.source_id}</ha-button>`)}
      ${templates.map(item => html`<ha-button @click=${() => this._chooseDeviceTemplate(item.template_id)}
        >${this._t(`template.${item.template_id}`)}</ha-button>`)}
      <label><ha-checkbox aria-label=${this._t('producer_show_all')} .checked=${flow.showAll}
        @change=${event => this._replaceNested({...flow, showAll: event.target.checked})}
        ></ha-checkbox>${this._t('producer_show_all')}</label>
      ${flow.showAll ? html`<ha-select .label=${this._t('create_from_ha_entity')}
        @change=${event => {
        const row = this._deviceEntities.find(item => item.entity_id === event.target.value);
        const template = row && this._deviceTemplateFor(row);
        if (template) this._chooseDeviceTemplate(template.template_id, row.entity_id);
      }}><option value=""></option>${rows.map(row => html`<option value=${row.entity_id}
        >${row.name || row.entity_id}</option>`)}</ha-select>` : ''}
      <ha-button @click=${() => this._cancelDeviceFlow()}>${this._t('cancel')}</ha-button>
    </div>`;
  }

  _renderMemberChannel(path) {
    const parts = path.split('/');
    const memberPath = parts.slice(0, -1).join('/');
    const member = parts.slice(1, -1).reduce((value, part) => value?.[part], this._draft.payload);
    const choices = memberChannelChoices(member, this._draft.payload.subject,
      this._draft.descriptor, this._items, this._edits, id => this._entityName(id));
    const selected = choices.findIndex(item => item.actuator_id === member.actuator_id &&
      item.controlled_channel === member.controlled_channel);
    const readonly = this._readonlyPage || isReadonlyField(path, this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields);
    return html`<label>${this._t('field.actuator_channel')}<ha-select
      ?disabled=${readonly} @change=${event => {
        const choice = choices[Number(event.target.value)];
        if (!choice) return;
        let payload = setPayloadField(this._draft.payload, `${memberPath}/actuator_id`, choice.actuator_id);
        payload = setPayloadField(payload, `${memberPath}/controlled_channel`, choice.controlled_channel);
        this._setDraftPayload(memberPath, payload);
      }}><option value="-1" ?selected=${selected < 0}></option>${choices.map((choice, index) => html`
        <option value=${String(index)} ?selected=${selected === index}>${choice.label}</option>`)}</ha-select>
      ${this._renderErrors(path)}${this._renderErrors(`${memberPath}/controlled_channel`)}
      ${this._renderErrors(memberPath)}</label>
      ${!readonly ? html`<ha-button @click=${() => this._startDeviceFlow(memberPath, 'actuator',
        this._draft.descriptor?.member_channel_pairs?.[member.action_intent] || [])}
        >${this._t('create_from_ha_entity')}</ha-button>` : ''}
      ${this._deviceFlow?.path === memberPath ? this._renderDeviceOffers() : ''}`;
  }

  _renderTriggerNeed() {
    if (this._draft?.kind !== 'reaction' || this._draft.current ||
      this._draft.payload.subject?.scope !== 'room' || !this._draftNeed ||
      (this._draftNeedBinding && !this._needMatchesDraft(this._draftNeedBinding))) return '';
    const need = this._draftNeed;
    const path = '/canonical_descriptor_configuration/trigger';
    return html`<p>${this._t(need.met ? 'generated_producer_met' : 'generated_producer_unmet')}</p>
      ${!need.met ? html`<ha-button @click=${() => this._startDeviceFlow(path, 'sensor')}
        >${this._t('create_from_ha_entity')}</ha-button>` : ''}
      ${this._deviceFlow?.path === path ? this._renderDeviceOffers() : ''}`;
  }

  _renderSensorBatch() {
    const rooms = candidateObjects('room', this._items, this._edits);
    const sections = this._draft.sensorBatch;
    const whereField = this._formSchemas.sensor?.fields?.find(field => field.field_path === '/where');
    const admissionChoices = this._formSchemas.sensor?.fields?.find(field =>
      field.field_path === '/physical_evidence_admission')?.choices || [];
    const vacancyChoices = this._formSchemas.sensor?.fields?.find(field =>
      field.field_path === '/physical_evidence_vacancy')?.choices || [];
    const edits = sensorBatchEdits(sections, this._takenSuggestionIds('sensor'),
      this._formSchemas.sensor?.templates || []);
    let editIndex = 0;
    const errorAt = (ids, path) => this._errors.filter(error =>
      ids.includes(error.object_id) && error.field_path === path)
      .map(error => html`<span class="field-error" role="alert">${this._errorText(error)}</span>`);
    return html`<h2>${this._t('sensor_batch_title')}</h2>
      ${sections.map((section, sectionIndex) => {
        const sectionEdits = edits.slice(editIndex, editIndex + section.rows.length);
        editIndex += section.rows.length;
        const sectionIds = sectionEdits.map(edit => edit.object_id);
        return html`<section class="sensor-batch-section">
        <h3>${this._t(`sensor_batch.${section.kind}`)}</h3>
        ${whereField?.widget === 'variant' ? html`<label>${this._t('field.where')}
          <ha-select .value=${section.where?.scope || ''}
            @change=${event => this._setSensorBatchWhere(sectionIndex,
              structuredClone(whereField.variants.find(item => item.variant === event.target.value)?.default || null))}>
            ${(whereField.variants || []).filter(item => item.variant === 'room' ||
              (section.kind === 'environmental' && item.variant === 'casa')).map(item => html`<option value=${item.variant}
              ?selected=${section.where?.scope === item.variant}>${this._t(item.variant === 'casa' &&
                section.kind === 'environmental' ? 'scope.casa.outdoor' : `variant.where.${item.variant}`)}</option>`)}
          </ha-select>${section.where?.scope === 'room' ? '' : errorAt(sectionIds, '/where')}</label>` : ''}
        ${section.where?.scope === 'room' ? html`
        <label>${this._t('field.where')} · ${this._t('required_field')}
          <ha-select .value=${section.where?.room_id || ''} required
            @change=${event => this._setSensorBatchWhere(sectionIndex,
              {...section.where, scope: 'room', room_id: event.target.value})}>
            <option value=""></option>${rooms.map(room => html`<option value=${room.id}
              ?selected=${room.id === section.where?.room_id}>${room.definition?.display_name || room.id}</option>`)}
          </ha-select>${errorAt(sectionIds, '/where')}</label>` : ''}
        <label class="suggestion-decision"><ha-checkbox
          aria-label=${this._t('confirm_decision', {field: this._t('field.where')})} required
          .checked=${section.confirmed} @change=${event => {
            const updated = structuredClone(this._draft.sensorBatch);
            updated[sectionIndex].confirmed = event.target.checked;
            this._draft = {...this._draft, sensorBatch: updated};
          }}></ha-checkbox>${this._t('confirm_decision', {field: this._t('field.where')})}</label>
        ${section.rows.map((row, rowIndex) => {
          const rowId = sectionEdits[rowIndex].object_id;
          const rowErrors = this._errors.filter(error => error.object_id === rowId &&
            !['/where', '/fact_type',
              '/physical_evidence_admission', '/physical_evidence_vacancy'].includes(error.field_path));
          return html`<div class="sensor-batch-row">
          <strong>${this._suggestionTitle(row.suggestion)}</strong>
          ${rowErrors.map(error => html`<p role="alert">${this._errorText(error)}</p>`)}
          ${section.kind === 'evidence' ? html`
            <label>${this._t('sensor_batch.kind')}
              <ha-input type="text" .value=${row.kind} required
                @input=${event => this._setSensorBatchKind(sectionIndex, rowIndex, event.target.value)}></ha-input>
              ${errorAt([rowId], '/fact_type')}</label>
            ${(row.suggestion.required_decisions || []).filter(path =>
              path !== '/where' && path !== '/physical_evidence_admission' &&
              !(path === '/fact_type' && row.kind !== row.suggestion.definition.fact_type?.split('.')[2]))
              .map(path => html`
              <label class="suggestion-decision"><ha-checkbox
                aria-label=${this._t('confirm_decision', {field: this._t(`field.${path.split('/').at(-1)}`)})}
                required
                .checked=${row.confirmed.includes(path)} @change=${event => {
                  const updated = structuredClone(this._draft.sensorBatch);
                  const confirmed = new Set(updated[sectionIndex].rows[rowIndex].confirmed);
                  if (event.target.checked) confirmed.add(path); else confirmed.delete(path);
                  updated[sectionIndex].rows[rowIndex].confirmed = [...confirmed];
                  this._draft = {...this._draft, sensorBatch: updated};
                }}></ha-checkbox>${this._t('confirm_decision', {field: this._t(`field.${path.split('/').at(-1)}`)})}</label>`)}
            <label>${this._t('field.physical_evidence_admission')} · ${this._t('required_field')}
              <ha-select .value=${row.payload.physical_evidence_admission || ''} required
                @change=${event => this._setSensorBatchRow(sectionIndex, rowIndex,
                  'physical_evidence_admission', event.target.value || null)}>
                <option value=""></option>${admissionChoices.map(choice => html`<option value=${choice}
                  ?selected=${choice === row.payload.physical_evidence_admission}
                  >${this._t(`choice.physical_evidence_admission.${choice}`)}</option>`)}
              </ha-select>${errorAt([rowId], '/physical_evidence_admission')}</label>
            <label>${this._t('field.physical_evidence_vacancy')}
              <ha-select .value=${row.payload.physical_evidence_vacancy}
                @change=${event => this._setSensorBatchRow(sectionIndex, rowIndex,
                  'physical_evidence_vacancy', event.target.value)}>
                ${vacancyChoices.map(choice => html`<option value=${choice}
                  ?selected=${choice === row.payload.physical_evidence_vacancy}
                  >${this._t(`choice.physical_evidence_vacancy.${choice}`)}</option>`)}
              </ha-select>${errorAt([rowId], '/physical_evidence_vacancy')}</label>` : ''}
        </div>`;})}
      </section>`;})}
      ${this._validationUnavailable ? html`<p role="alert">${this._t('validation_unavailable')}</p>` : ''}
      <ha-button class="primary" @click=${() => this._stageSensorBatch()}>${this._t(
        this._nestedStack?.at(-1)?.type === 'goal_sensor_batch' ? 'add_to_consumer' : 'stage_add')}</ha-button>
      <ha-button @click=${() => this._cancelDraft()}>${this._t(
        this._nestedStack?.at(-1)?.type === 'goal_sensor_batch' ? 'back_to_automation' : 'cancel')}</ha-button>`;
  }

  _renderField(key, value, path, groupDescriptor = null, blank = false) {
    if (this._draft?.kind === 'reaction' && /^\/canonical_descriptor_configuration\/bundle\/\d+\/actuator_id$/.test(path))
      return this._renderMemberChannel(path);
    if (this._draft?.kind === 'reaction' && /^\/canonical_descriptor_configuration\/bundle\/\d+\/controlled_channel$/.test(path))
      return '';
    const originalValue = value;
    if (blank) value = null;
    const groupMode = !this._draft && this._openGroupKey !== null;
    const required = requiredDecision(this._draft?.requiredDecisions || [], path);
    const controlLabel = this._t(`field.${key}`);
    const fieldLabel = `${controlLabel}${required ? ` · ${this._t('required_field')}` : ''}`;
    const readonly = this._readonlyPage || isReadonlyField(path, this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields);
    if (this._readonlyPage && typeof value === 'string') {
      const label = this._reactionValueLabel(key, value);
      if (label !== undefined) return html`<label>${fieldLabel}<ha-input .value=${label}
        readonly></ha-input></label>`;
    }
    if (value?.scope === 'room' && value.room_id &&
      (key === 'subject' || key === 'where')) return html`<ha-expansion-panel>
        <summary>${this._t('room_summary', {room: this._roomName(value.room_id)})}${this._readonlyPage
          ? '' : ` · ${this._t('change_room')}`}</summary>
        ${this._renderField('scope', value.scope, `${path}/scope`)}
        ${this._renderField('room_id', value.room_id, `${path}/room_id`)}
        ${this._renderErrors(path)}</ha-expansion-panel>`;
    if (key === 'default' && path === '/interpretation/default') return html`<label>${fieldLabel}
      <ha-select .label=${controlLabel}
        .value=${value && typeof value === 'object' ? 'no_default'
        : typeof value === 'boolean' ? 'boolean_default' : 'string_default'}
        ?disabled=${readonly}
        @change=${event => this._setField(path, event.target.value)}>
        <option value="no_default">${this._t('kind.no_default')}</option>
        <option value="boolean_default">${this._t('yes_no_default')}</option>
        <option value="string_default">${this._t('text_default')}</option></ha-select>
      ${value && typeof value === 'object' ? '' : typeof value === 'boolean'
        ? html`<ha-select .label=${this._t('yes_no_default')}
          .value=${String(value)}
          ?disabled=${readonly} @change=${event => this._setField(path, event.target.value === 'true')}>
          <option value="true">${this._t('yes')}</option><option value="false">${this._t('no')}</option></ha-select>`
        : html`<ha-input .label=${controlLabel}
          .value=${String(value)} ?readonly=${readonly} @input=${event => this._setField(path, event.target.value)}></ha-input>`}
      ${this._renderErrors(path)}</label>`;
    if (key === 'kind') {
      const unionPath = path.slice(0, path.lastIndexOf('/'));
      const choices = this._unionKinds(unionPath);
      if (choices.length) return html`<label>${fieldLabel}<ha-select
        .label=${controlLabel}  .value=${value} ?required=${required}
        ?disabled=${readonly}
        @change=${event => this._setField(path, event.target.value)}>
        ${choices.map(choice => html`<option value=${choice} ?selected=${choice === value}>${this._t(`kind.${choice}`)}</option>`)}</ha-select>
        ${this._renderErrors(path)}</label>`;
    }
    if (key === 'stability' && value === null && path === '/stability') return html`<label>${fieldLabel}
      <ha-select .label=${controlLabel}
        .value="" ?disabled=${readonly} @change=${event => event.target.value && this._setField('/stability/kind', event.target.value)}>
        <option value=""></option><option value="window">${this._t('kind.window')}</option>
        <option value="stability">${this._t('kind.stability')}</option></ha-select></label>`;
    if (Array.isArray(value)) return html`<fieldset><legend>${this._t(`field.${key}`)}</legend>
      ${this._renderErrors(path)}
      ${value.map((item, index) => html`<div class="array-item">
        ${this._renderErrors(`${path}/${index}`)}
        ${item !== null && typeof item === 'object'
          ? this._renderFields(item, `${path}/${index}`)
          : this._renderField(key, item, `${path}/${index}`)}
        ${!readonly && (value.length > 1 || path === '/bindings') ? html`<ha-button @click=${() => this._changeArray(path, index)}>${this._t('remove_item')}</ha-button>` : ''}</div>`)}
      ${!readonly && value.length && path !== '/bindings' && (path !== '/canonical_descriptor_configuration/bundle' || this._draft?.groupCreate || value.length < this._draft?.descriptor?.max_actuation_members)
        ? html`<ha-button @click=${() => this._changeArray(path, null)}>${this._t('add_item')}</ha-button>` : ''}
    </fieldset>`;
    if (key === 'canonical_envelope') return this._draft?.kind === 'reaction'
      ? this._renderWhen() : html`<fieldset><legend>${this._t(`field.${key}`)}</legend>
        <p>${this._t('descriptor_provided')}</p>${this._renderErrors(path)}</fieldset>`;
    if (value !== null && typeof value === 'object') return html`<fieldset>
      <legend>${this._t(`field.${key}`)}</legend>${this._renderErrors(path)}
      ${this._renderFields(value, path)}
      ${path === '/canonical_descriptor_configuration/trigger' ? this._renderTriggerNeed() : ''}</fieldset>`;
    return html`<label>${fieldLabel}
      ${readonly
        ? html`<ha-input .label=${controlLabel}
          .value=${value === null ? '' : String(value)} readonly></ha-input>`
        : key === 'action_intent' ? html`<ha-select .label=${controlLabel}
           .value=${value}
          @change=${event => this._setField(path, event.target.value)}>
          ${blank ? html`<option value=""></option>` : ''}
          ${(this._draft?.descriptor?.legal_action_intents || groupDescriptor?.legal_action_intents || []).map(intent => html`
            <option value=${intent} ?selected=${intent === value}>${this._t(`action_intent.${intent}`)}</option>`)}</ha-select>`
        : key === 'timing_path_id' ? html`<ha-select .label=${controlLabel}
           .value=${value || ''}
        @change=${event => this._setField(path, event.target.value)}>
        <option value="">${this._t('timing_path.none')}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || groupDescriptor?.delay_timer_paths || {}).map(id => html`
          <option value=${id} ?selected=${id === value}>${this._t(`timing_path.${id}`)}</option>`)}</ha-select>`
        : key === 'scope' ? html`<ha-select .label=${controlLabel}
           .value=${value} ?required=${required}
          @change=${event => this._setField(path, event.target.value)}>
          ${blank ? html`<option value=""></option>` : ''}
          <option value="room">${this._t('scope.room')}</option>
          <option value="casa">${this._t('scope.casa')}</option></ha-select>`
        : key === 'physical_evidence_vacancy' && originalValue !== null ? html`<ha-select
          .label=${controlLabel}  .value=${value ?? ''} ?required=${required}
          @change=${event => this._setField(path, event.target.value)}>
          ${blank ? html`<option value=""></option>` : ''}
          <option value="required">${this._t('vacancy.required')}</option>
          <option value="sufficient">${this._t('vacancy.sufficient')}</option></ha-select>`
        : typeof originalValue === 'boolean' ? html`<ha-select .label=${controlLabel}
           .value=${value === null ? '' : String(value)} ?required=${required}
        @change=${event => this._setField(path, event.target.value)}>
        ${blank ? html`<option value=""></option>` : ''}
        <option value="true">${this._t('yes')}</option><option value="false">${this._t('no')}</option></ha-select>`
        : html`<ha-input .label=${controlLabel}
          .value=${value === null ? '' : String(value)} ?required=${required}
          type=${typeof originalValue === 'number' || numericNullableFields.includes(key) ? 'number' : 'text'}
          @input=${event => { if (!groupMode) this._setField(path, event.target.value); }}
          @change=${event => { if (groupMode) this._setField(path, event.target.value); }}></ha-input>`}
      ${this._renderErrors(path)}</label>`;
  }

  _renderFields(value, prefix = '') {
    return Object.entries(value).filter(([key]) => !this._draft?.groupCreate || prefix ||
      (key !== 'reaction_id' && key !== 'display_name'))
      .map(([key, item]) => this._renderField(key, item, `${prefix}/${key}`));
  }

  _roomName(roomId) {
    const room = candidateObjects('room', this._items, this._edits)
      .find(item => item.id === roomId);
    return this._objectName('room', room?.definition, roomId);
  }

  _entityName(entityId) {
    const state = this.hass?.states?.[entityId];
    return state?.attributes?.friendly_name || state?.name || '';
  }

  _objectName(kind, definition, id) {
    if (definition?.display_name) return definition.display_name;
    if (kind === 'person') return this._haPersons?.find(person =>
      person.id === definition?.ha_person_id)?.name || '';
    if (kind === 'reaction') {
      const descriptor = this._descriptors?.find(item => item.reaction_descriptor_id ===
        definition?.reaction_descriptor_id);
      const descriptorName = descriptor?.label_key ? this._t(descriptor.label_key) : '';
      const subjectName = definition?.subject
        ? this._changeValue('reaction', '/subject', definition.subject) : '';
      return [descriptorName, subjectName].filter(Boolean).join(' · ');
    }
    if (kind === 'room') return this._haAreas?.find(area =>
      area.area_id === definition?.ha_area_id)?.name || id;
    if (kind === 'opening') {
      const language = this.hass?.locale?.language?.split('-')[0] || 'en';
      const type = this._t(`opening_type.${definition?.type}`);
      const orientation = definition?.orientation
        ? this._t(`opening_orientation.${definition.orientation}`) : '';
      const prefix = orientation ? (language === 'it'
        ? `${type[0]?.toLocaleUpperCase('it')}${type.slice(1)} ${orientation}`
        : `${orientation} ${type}`)
        : `${type[0]?.toLocaleUpperCase(language)}${type.slice(1)}`;
      const room = candidateObjects('room', this._items, this._edits)
        .find(item => item.id === definition?.room_id);
      const roomName = room?.definition?.display_name?.trim() ||
        this._haAreas?.find(area => area.area_id === room?.definition?.ha_area_id)?.name?.trim();
      return definition?.display_name?.trim() || (roomName ? `${prefix} · ${roomName}` : '');
    }
    if (kind === 'sensor' || kind === 'actuator')
      return this._entityName(definition?.entity_id || definition?.binding?.entity_id) || id;
    return id;
  }

  _nestedFlow() {
    return this._nestedStack?.at(-1) ||
      (this._draft?.deviceFlow ? this._deviceFlow : this._producerFlow);
  }

  _nestedConsumerKind(consumer) {
    return this._t(`consumer_kind.${consumer.kind}`) ||
      this._t(`kind.${consumer.kind}`).toLocaleLowerCase(this.hass?.locale?.language || 'en');
  }

  _nestedHeading() {
    const consumer = this._nestedFlow()?.headingConsumer || this._nestedFlow()?.consumer;
    if (!consumer) return null;
    const label = consumer.kind === 'reaction'
      ? consumer.payload.display_name || consumer.goalLabel ||
        (consumer.descriptor?.label_key && this._t(consumer.descriptor.label_key))
      : consumer.payload.display_name || consumer.current?.definition?.display_name ||
        objectIdFor(consumer.kind, consumer.payload, consumer.id);
    const kind = this._nestedConsumerKind(consumer);
    const childKind = this._t(`kind.${this._draft?.kind || 'sensor'}`);
    const roomId = consumer.payload.subject?.scope === 'room'
      ? consumer.payload.subject.room_id : null;
    const key = roomId !== null ? 'nested_heading_room' : 'nested_heading';
    return html`<h2>${this._t(key, {consumer: kind,
      label: label || this._t('new_object', {kind: this._t(`kind.${consumer.kind}`)}),
      room: roomId ? this._roomName(roomId) : this._t('no_room'), kind: childKind})}</h2>
      ${this._draft?.suggestion?.key ? html`<p><strong>${this._suggestionTitle(this._draft.suggestion)}</strong></p>
        <p>${this._suggestionSummary(this._draft.suggestion)}</p>` : ''}`;
  }

  _nestedBackLabel() {
    const consumer = this._nestedFlow()?.headingConsumer || this._nestedFlow()?.consumer;
    return consumer?.kind === 'reaction' ? this._t('back_to_automation')
      : this._t('back_to_consumer', {consumer: this._t(`kind.${consumer.kind}`)
        .toLocaleLowerCase(this.hass?.locale?.language || 'en')});
  }

  _nestedSaveLabel() {
    return (this._nestedFlow()?.headingConsumer || this._nestedFlow()?.consumer)?.kind === 'reaction'
      ? this._t('add_to_consumer') : this._t('add');
  }

  _renderReactionFields() {
    const payload = this._draft.payload;
    const {visible, advanced} = reactionPresentationFields(payload);
    const hasWhen = Boolean(this._draft.descriptor?.optional_direct_axes?.length);
    const otherAdvanced = hasWhen ? advanced.filter(([, , path]) =>
      path !== '/canonical_descriptor_configuration/canonical_envelope') : advanced;
    const hasError = advanced.some(([, , path]) => this._errors.some(error =>
      (error.field_path === path || error.field_path?.startsWith(`${path}/`)) &&
      (this._draft.saveAttempted || (this._draft.touchedPaths || []).some(touched =>
        touched === path || touched.startsWith(`${path}/`)))));
    return html`${hasWhen ? this._renderWhen() : ''}
      ${visible.map(([key, value, path]) => this._renderField(key, value, path))}
      <ha-expansion-panel ?open=${hasError}><summary>${this._t('advanced')}</summary>
        ${otherAdvanced.map(([key, value, path]) => this._renderField(key, value, path))}
      </ha-expansion-panel>`;
  }

  _renderInfo() {
    if (this._infoError) return html`<p role="alert">${this._t('info_load_error')}
      <ha-button @click=${() => this._loadInfo()}>${this._t('retry')}</ha-button></p>`;
    const info = this._info;
    if (!info) return html`<p>${this._t('info_loading')}</p>`;
    const language = this.hass?.locale?.language || 'en';
    const instant = value => value ? new Intl.DateTimeFormat(language,
      {dateStyle: 'medium', timeStyle: 'medium'}).format(new Date(value)) : null;
    const rows = [
      ['core_version', info.core_version], ['build_fingerprint', info.build_fingerprint],
      ['source_revision', info.source_revision], ['home_assistant_version', info.home_assistant_version],
      ['python_version', info.python_version], ['served_panel_bundle', info.panel_bundle_id],
      ['loaded_panel_bundle', panelBundleId],
      ['panel_bundle_match', info.panel_bundle_id === panelBundleId],
      ['process_start', instant(info.process_start)],
      ['uptime_seconds', info.uptime_seconds == null ? null
        : new Intl.NumberFormat(language, {maximumFractionDigits: 0}).format(info.uptime_seconds)],
      ['restart_required', info.restart_required],
      ['last_system_commit', info.last_system_commit?.manifest_id],
      ['last_system_instant', instant(info.last_system_commit?.instant)],
      ['invalidated_dependents', info.last_system_commit?.invalidated_dependents],
      ['active_generation', info.active_generation?.manifest_id],
      ['active_generation_instant', instant(info.active_generation?.instant)],
      ['active_generation_actor', info.active_generation?.actor_role],
    ];
    const display = value => value === true ? this._t('yes')
      : value === false ? this._t('no') : value == null ? this._t('info_unknown') : String(value);
    return html`<ha-card class="object-list"><dl>${rows.map(([key, value]) => html`
      <dt>${this._t(`info_${key}`)}</dt><dd><code>${display(value)}</code></dd>`)}</dl>
      <h3>${this._t('info_persisted_schemas')}</h3>
      <ul>${Object.entries(info.persisted_schemas || {}).map(([key, value]) => html`
        <li><code>${key}: ${value}</code></li>`)}</ul>
      <h3>${this._t('info_code_upgrade_versions')}</h3>
      ${Object.entries(info.code_upgrade_versions || {}).map(([group, versions]) => html`
        <h3>${this._t(`info_${group}`)}</h3><ul>${Object.entries(versions).map(([key, value]) => html`
          <li><code>${key}: ${value}</code></li>`)}</ul>`)}
      ${Object.entries(info.errors || {}).map(([part]) => html`
        <p role="alert">${this._t(`info_error_${part}`)}</p>`)}
    </ha-card>`;
  }

  _renderDiagnosticsDownload() {
    return html`<ha-card class="object-list">
      <label>${this._t('diagnostics_window')}
        <ha-select .value=${this._diagnosticsWindow}
          @change=${event => { this._diagnosticsWindow = event.target.value; }}>
          <option value="24h">${this._t('diagnostics_24h')}</option>
          <option value="7d">${this._t('diagnostics_7d')}</option>
        </ha-select></label>
      <ha-button ?disabled=${this._diagnosticsBusy}
        @click=${() => this._downloadDiagnostics()}>${this._t('diagnostics_download')}</ha-button>
      ${this._diagnosticsError ? html`<p role="alert">${this._t('diagnostics_error')}
        <ha-button @click=${() => this._downloadDiagnostics()}>${this._t('retry')}</ha-button></p>` : ''}
    </ha-card>`;
  }

  _renderHealth() {
    if (this._healthError) return html`<p role="alert">${this._t('health_load_error')}
      <ha-button @click=${() => this._loadHealth(true)}>${this._t('retry')}</ha-button></p>`;
    if (!this._health) return html`<p>${this._t('health_loading')}</p>`;
    return html`<ha-card class="object-list"><h3>${this._t('system_health')}</h3>
      <p>${this._t(`health_chip_${this._health.state}`) || this._health.state}</p>
      ${this._healthSentences().map(sentence => html`<p>${sentence}</p>`)}</ha-card>`;
  }

  _renderAdmin(section) {
    const kinds = formKinds[section];
    const firstStartPeople = this._isFirstStartPeopleStep();
    const firstStartGoals = section === 'automations' && this._setupActive &&
      this._setupStep === 'goals';
    const firstStartTopology = section === 'house' && this._setupActive &&
      this._setupStep === 'topology';
    const firstStartDevices = section === 'devices' && this._setupActive &&
      this._setupStep === 'devices';
    if (!kinds) return html`<div class="empty"><p>${this._t('section_later')}</p></div>`;
    if (this._dataError) return html`<div role="alert">${this._t('load_error')}
      <ha-button @click=${() => this._loadObjects()}>${this._t('retry')}</ha-button></div>`;
    const visibleKinds = section === 'automations' ? kinds.filter(kind =>
      kind === 'reaction' || kind === 'guard_profile')
      : firstStartPeople ? [...kinds, 'recipient'] : kinds;
    const configured = visibleKinds.flatMap(kind => (kind === 'reaction' ? []
      : this._items[kind] || []).map(item => ({kind, item})));
    const hasConfigured = configured.length > 0 || (section === 'automations' &&
      (this._overview?.automations || []).length > 0);
    const addChoices = visibleKinds.filter(kind => kind !== 'room').flatMap(kind => kind === 'reaction'
      ? []
      : kind === 'actuator_defaults' ? [] : [{kind}]);
    const primaryKind = firstStartTopology ? 'opening' : addChoices[0]?.kind;
    const addButton = ({kind, descriptor}, primary) => html`<ha-button
      class=${primary ? 'primary' : ''}
      ?disabled=${this._loadingData || this._baseGeneration === undefined}
      @click=${() => this._startDraft(kind, descriptor)}>${this._t('add_object',
        {kind: descriptor ? this._t(descriptor.label_key) : this._t(`kind.${kind}`)})}</ha-button>`;
    const rooms = new Map();
    for (const entry of configured) {
      const location = entry.item.definition?.where || entry.item.definition?.subject;
      const roomId = entry.kind === 'opening' ? entry.item.definition?.room_id
        : location?.scope === 'room' ? location.room_id : null;
      if (!rooms.has(roomId)) rooms.set(roomId, []);
      rooms.get(roomId).push(entry);
    }
    const roomIds = [...rooms.keys()].sort((a, b) => a === null ? 1 : b === null ? -1
      : this._roomName(a).localeCompare(this._roomName(b)));
    return html`${configured.length ? html`<ha-card class="object-list">
      ${roomIds.map(roomId => html`<div class="room-group"><h3>${roomId === null
        ? this._t('no_room') : this._roomName(roomId)}</h3>
        ${rooms.get(roomId).map(({kind, item}) => html`<ha-button class="item"
          @click=${() => this._navigate(section, kind, item.object_id)}>
          ${this._objectName(kind, item.definition, item.object_id)}</ha-button>`)}</div>`)}</ha-card>`
      : hasConfigured ? '' : html`<div class="empty"><p>${this._t('nothing_configured')}</p>
        ${section === 'automations' && !firstStartGoals ? html`<ha-button class="primary"
          @click=${() => this._newGoal()}>${this._t('new_goal')}</ha-button>`
          : addChoices.length ? addButton(addChoices.find(choice =>
            choice.kind === primaryKind) || addChoices[0], true) : ''}</div>`}
      ${this._renderSuggestions(section)}${section === 'automations' ? html`
        ${firstStartGoals ? this._renderGoals() : ''}
        ${hasConfigured && !firstStartGoals ? html`<ha-button class="primary" @click=${() => this._newGoal()}
          >${this._t('new_goal')}</ha-button>` : ''}` : ''}
      ${addChoices.filter(choice => hasConfigured || section === 'automations' ||
        choice.kind !== primaryKind).length ? html`<ha-card class="object-list">
        <h3>${this._t('add')}</h3>${addChoices.filter(choice => hasConfigured ||
          section === 'automations' || choice.kind !== primaryKind).map(choice =>
          addButton(choice, firstStartTopology ? choice.kind === 'opening'
            : hasConfigured && choice.kind === addChoices[0]?.kind))}</ha-card>` : ''}
      ${firstStartDevices ? html`<ha-button @click=${() => this._continueDevices()
        }>${this._t('continue_devices')}</ha-button>` : ''}
      ${section === 'automations' ? this._renderGoalPrompt() : ''}`;
  }

  _renderGoals() {
    const rooms = this._activeGoalRooms().filter(room =>
      this._goalsByRoom?.[room.id]?.goals?.length > 0);
    return html`<ha-card class="object-list"><h3>${this._t('add_goal_for_room')}</h3>
      ${this._goalsError ? html`<div role="alert">${this._t('goals.load_error')}
        <ha-button @click=${() => this._loadGoals()}>${this._t('retry')}</ha-button></div>`
        : rooms.length ? rooms.map(room => html`<div><h4>${this._roomName(room.id)}</h4>
        ${(this._goalsByRoom?.[room.id]?.goals || []).map((goal, index) => html`<ha-button
          class=${index === 0 ? 'primary' : ''}
          @click=${() => this._chooseGoal(room.id, goal)}>${this._t(goal.label_key)}</ha-button>`)}
      </div>`) : html`<p>${this._t('goals.none_offered')}</p>`}
      ${this._setupActive && this._setupStep === 'goals'
        ? html`<ha-button @click=${() => this._skipGoals()}>${this._t('skip_goals')}</ha-button>` : ''}
    </ha-card>`;
  }

  _renderGoalStep() {
    const rooms = this._activeGoalRooms().filter(room =>
      this._goalsByRoom?.[room.id]?.goals?.length > 0);
    const zones = candidateObjects('zone', this._items, this._edits);
    const places = [...rooms.map(room => ({scope: 'room', room_id: room.id,
      zone_id: null, room_ids: null})),
    {scope: 'casa', room_id: null, zone_id: null, room_ids: null},
    ...zones.map(zone => ({scope: 'zone', room_id: null, zone_id: zone.id,
      room_ids: null}))];
    const activeAddressRoom = (this._items?.room || []).find(room =>
      room.object_id === this._address.room && room.active !== false &&
      room.definition?.active !== false);
    const place = this._goalPlace || this._draft?.payload.subject ||
      (activeAddressRoom ? {scope: 'room', room_id: activeAddressRoom.object_id,
        zone_id: null, room_ids: null} : null);
    const goals = place?.scope === 'room'
      ? this._goalsByRoom?.[place.room_id]?.goals || [] : [];
    const offered = new Set(goals.map(goal => `${goal.reaction_descriptor_id}\0${goal.version}`));
    const others = this._descriptors.filter(descriptor =>
      !offered.has(`${descriptor.reaction_descriptor_id}\0${descriptor.version}`));
    return html`<section class="goal-choice"><h3>${this._t('goal_choose_place')}</h3>
      ${this._goalsError ? html`<p role="alert">${this._t('goals.load_error')}
        <ha-button @click=${() => this._loadGoals()}>${this._t('retry')}</ha-button></p>` : ''}
      ${!this._goalsError && !rooms.length ? html`<p>${this._t('goals.none_offered')}</p>` : ''}
      ${places.map(item => html`<ha-button aria-current=${this._goalPlaceKey(item) ===
        this._goalPlaceKey(place) ? 'true' : 'false'}
        @click=${() => this._selectGoalPlace(item)}>${this._goalPlaceName(item)}</ha-button>`)}
      ${place ? html`<h3>${this._t('goal_choose_goal')}</h3>
        ${goals.map(goal => {
          const goalKey = `${place.room_id}\0${goal.reaction_descriptor_id}\0${goal.version}\0${goal.preset_id ?? ''}`;
          return html`<ha-button aria-current=${this._openGoalDraft?.goalKey === goalKey
            ? 'true' : 'false'} @click=${() => this._selectGoalChoice({goal,
            roomId: place.room_id, place})}><span>${this._t(goal.label_key)}</span>
            ${goal.needs?.length ? html`<span class="goal-needs">${this._t('goal_needs_devices', {
              devices: goal.needs.map(need => this._offeredGoalNeedName(goal, need)).join(', ')})}
            </span>` : ''}</ha-button>`;
        })}
        <h3>${this._t('goal_other_automations')}</h3>
        ${others.map(descriptor => html`<ha-button
          @click=${() => this._selectGoalChoice({descriptor, place})}
          >${this._t(descriptor.label_key)}</ha-button>`)}
      ` : ''}
      ${this._goalKeptEdits?.length ? html`<p role="status">${this._t('goal_kept_edits',
        {names: this._goalKeptEdits.join(', ')})}</p>` : ''}</section>`;
  }

  _offeredGoalNeedName(goal, need) {
    if (need.kind !== 'channel') return this._t('kind.sensor');
    const descriptor = this._descriptors.find(item =>
      item.reaction_descriptor_id === goal.reaction_descriptor_id &&
      item.version === goal.version);
    const kinds = new Set(Object.values(descriptor?.member_channel_pairs || {})
      .flat().filter(pair => need.actuation_adapter_ids?.includes(pair.actuation_adapter_id))
      .map(pair => this._t(`choice.channel_kind.${pair.channel_kind}`) || pair.channel_kind));
    return kinds.size ? new Intl.ListFormat(this.hass?.locale?.language || 'en',
      {type: 'disjunction'}).format([...kinds]) : this._t('kind.actuator');
  }

  _renderGoalPrompt() {
    if (!this._goalPrompt) return '';
    return html`<section role="dialog" aria-modal="true"><p>${this._t(
      this._goalPrompt.kind === 'reopen' ? 'goal_open_prompt'
        : this._goalPrompt.kind === 'reopen_group' ? 'goal_reopen_group_prompt'
          : 'goal_switch_prompt')}</p>
      ${['reopen', 'reopen_group'].includes(this._goalPrompt.kind) ? html`<ha-button class="primary"
        @click=${() => this._reopenGoal()}>${this._t('goal_reopen')}</ha-button>` : ''}
      <ha-button @click=${() => this._confirmGoalPrompt()}>${this._t('goal_discard')}</ha-button>
      <ha-button @click=${() => { this._goalPrompt = null; }}>${this._t('goal_cancel')}</ha-button>
    </section>`;
  }

  _goalConditionsDone(draft = this._draft) {
    if (!draft?.guardCapabilities) return false;
    const bindings = draft.conditionsProfile?.bindings || [];
    return draft.guardCapabilities.required.every(item => bindings.some(binding =>
      binding.capability?.capability_id === item.capability.capability_id)) &&
      bindings.every(binding => binding.capability?.capability_id === 'opening_security' ||
        (binding.canonical_binding?.fact_type && binding.canonical_binding?.where?.scope &&
        (!this._conditionRequirement(binding) ||
          this._conditionProducer(binding, this._conditionRequirement(binding))))) &&
      this._whenAxes(draft).every(axis => this._whenChoices(draft)[axis.slot_id] == null ||
        this._whenProducer(axis, draft));
  }

  _goalConditionsChanged(draft = this._draft) {
    const profile = draft?.conditionsProfile;
    if (!profile) return false;
    const prior = candidateObjects('guard_profile', this._items, this._edits)
      .find(item => item.id === profile.guard_profile_id)?.definition;
    return JSON.stringify(prior) !== JSON.stringify(profile);
  }

  _toggleGoalCondition(capabilityId, checked) {
    if (!this._draft.guardCapabilities || this._draft.guardCapabilities.required.some(item =>
      item.capability.capability_id === capabilityId)) return;
    const profile = structuredClone(this._draft.conditionsProfile);
    if (checked) {
      const variant = this._conditionVariants().find(item => item.variant === capabilityId);
      if (variant && !profile.bindings.some(binding =>
        binding.capability.capability_id === capabilityId))
        profile.bindings.push({...structuredClone(variant.default),
          ...(capabilityId === 'opening_security'
            ? {canonical_binding: openingSecurityBinding(this._items, this._edits)} : {})});
    } else profile.bindings = profile.bindings.filter(binding =>
      binding.capability.capability_id !== capabilityId);
    profile.bindings.sort((a, b) => a.capability.capability_id.localeCompare(b.capability.capability_id));
    this._setConditionProfile(profile);
  }

  async _stageGoalConditions() {
    if (!this._goalConditionsDone()) return;
    const profile = this._draft.conditionsProfile;
    const active = (this._items.guard_profile || []).find(item => item.object_id === profile.guard_profile_id);
    const pending = this._edits.find(edit => edit.object_kind === 'guard_profile' &&
      edit.object_id === profile.guard_profile_id);
    const changed = this._goalConditionsChanged();
    if (changed || pending?.operation === 'add') {
      const edit = pending?.operation === 'add' || !active
        ? makeEdit('guard_profile', profile.guard_profile_id, profile)
        : savedEdit(active, 'replace', profile);
      let edits = putEdit(this._edits, edit);
      const stagedEditKeys = new Set([...(this._draft.stagedEditKeys || []),
        this._goalEditKey(edit)]);
      if (changed && (this._draft.guardUsers || []).length) {
        try {
          const users = await Promise.all(this._draft.guardUsers.map(object_id =>
            this.hass.callWS({type: 'heima/v3/objects/get', object_kind: 'reaction', object_id})));
          if (users.some(result => result.composed_generation_id !== this._baseGeneration ||
            !result.object)) throw new Error('Stale Reaction');
          for (const result of users) {
            const adoption = savedEdit(result.object, 'replace', result.object.definition);
            edits = putEdit(edits, adoption);
            stagedEditKeys.add(this._goalEditKey(adoption));
          }
        } catch { this._validationUnavailable = true; return; }
      }
      try {
        const response = await this.hass.callWS({type: 'heima/v3/change_set/validate_edit',
          edit, change_set: changeSet(this._baseGeneration, edits)});
        const profileErrors = response.errors.filter(error => error.object_kind === 'guard_profile' &&
          error.object_id === profile.guard_profile_id);
        if (profileErrors.length) { this._errors = profileErrors; return; }
      } catch { this._validationUnavailable = true; return; }
      this._edits = edits;
      this._draft = {...this._draft, stagedEditKeys: [...stagedEditKeys]};
      this._recordChangeGroup(this._draft.changeGroupId, edits.filter(edit =>
        stagedEditKeys.has(this._goalEditKey(edit))), {draft: structuredClone(this._draft)});
      this._openGoalDraft = this._draft;
    }
    this._goalStep += 1;
  }

  _conditionRequirement(binding) {
    const fields = this._conditionVariants().find(item =>
      item.variant === binding.capability?.capability_id)?.item_fields || [];
    const find = (items, parent) => items.map(field => {
      if (field.requirement) return field.requirement;
      const name = field.field_path?.slice(1);
      const value = name ? parent?.[name] : parent;
      const children = field.widget === 'variant'
        ? schemaVariantFor(field, value)?.item_fields : field.item_fields;
      return find(children || [], value);
    }).find(Boolean);
    return find(fields, binding);
  }

  _requirementProducers(requirement) {
    return ['sensor', 'fusion_rule'].flatMap(kind => candidateObjects(kind, this._items, this._edits)
      .filter(item => pendingProducerMatches(kind, item.definition, requirement))
      .map(item => ({...item, kind})));
  }

  _selectRequirementProducer(path, producer) {
    const condition = path.startsWith('/bindings/') && this._draft?.goalLabel;
    const current = condition ? this._draft.conditionsProfile : this._draft.payload;
    const factType = producer && (producer.kind === 'sensor'
      ? producer.definition.fact_type : producer.definition.produces);
    let payload = setPayloadField(current, path, factType || null);
    payload = setPayloadField(payload, path.replace(/\/fact_type$/, '/where'),
      producer ? structuredClone(producer.definition.where) : null);
    if (condition) this._setConditionProfile(payload);
    else this._setDraftPayload(path, payload);
  }

  _conditionProducer(binding, requirement = null) {
    const factType = binding.canonical_binding?.fact_type;
    const where = binding.canonical_binding?.where;
    if (!factType || !where) return null;
    if (requirement) return this._requirementProducers(requirement).find(item =>
      (item.kind === 'sensor' ? item.definition.fact_type : item.definition.produces) === factType &&
      this._goalPlaceKey(item.definition.where) === this._goalPlaceKey(where)) || null;
    for (const kind of ['sensor', 'fusion_rule']) {
      const producer = candidateObjects(kind, this._items, this._edits).find(item =>
        (kind === 'sensor' ? item.definition?.fact_type : item.definition?.produces) === factType &&
        this._goalPlaceKey(item.definition?.where) === this._goalPlaceKey(where));
      if (producer) return {...producer, kind};
    }
    return null;
  }

  _whenAxes(draft = this._draft) {
    return (draft?.descriptor?.optional_direct_axes || []).filter(axis =>
      axis.legal_subject_scopes.includes(draft.payload.subject?.scope));
  }

  _whenChoices(draft = this._draft) {
    const envelope = draft?.payload.canonical_descriptor_configuration?.canonical_envelope;
    return Object.fromEntries((envelope?.axes || []).map((axis, index) =>
      [axis.slot_id, envelope.supported_cells[0].axis_values[index].value]));
  }

  _whenPlace(axis, draft = this._draft) {
    return axis.slot_id === 'privacy' ? draft.payload.subject :
      {scope: 'casa', room_id: null, zone_id: null, room_ids: null};
  }

  _whenProducer(axis, draft = this._draft) {
    const producer = this._conditionProducer({canonical_binding: {
      fact_type: axis.producer_requirement.fact_type,
      where: this._whenPlace(axis, draft)}});
    if (producer?.kind !== 'sensor') return producer;
    return producer.definition?.interpretation?.kind === 'mapping_interpretation' &&
      Object.values(producer.definition.interpretation.mapping || {}).every(value =>
        typeof value === 'boolean') ? producer : null;
  }

  _setVariantAxis(slot) {
    const draft = this._draft;
    const sourceChoices = this._whenChoices({payload: draft.variantSource.definition});
    const choices = {...sourceChoices};
    if (sourceChoices[slot] != null) choices[slot] = !sourceChoices[slot];
    const payload = structuredClone(draft.payload);
    payload.canonical_descriptor_configuration.canonical_envelope = scenarioEnvelope(
      draft.descriptor, choices);
    payload.display_name = slot && choices[slot] != null ? scenarioName(
      payload.group_label, draft.descriptor, choices, key => this._t(key)) : null;
    this._draft = {...draft, variantAxis: slot, variantReplaceSource: true, payload};
    this._validateDraft();
  }

  _setWhen(slot, raw) {
    if (this._draft.variantSource && this._draft.variantAxis !== slot) return;
    if (this._draft.variantSource && this._whenChoices({payload:
      this._draft.variantSource.definition})[slot] != null) return;
    const choices = {...this._whenChoices(), [slot]: raw === '' ? null : raw === 'true'};
    const envelope = scenarioEnvelope(this._draft.descriptor, choices);
    let payload = setPayloadField(this._draft.payload,
      '/canonical_descriptor_configuration/canonical_envelope', envelope);
    if (this._draft.variantSource && !(this._draft.touchedPaths || []).includes('/display_name')) {
      payload.display_name = choices[slot] != null ? scenarioName(
        payload.group_label, this._draft.descriptor, choices, key => this._t(key)) : null;
    }
    this._setDraftPayload('/canonical_envelope', payload);
  }

  _renderWhen() {
    const choices = this._whenChoices();
    return html`<fieldset><legend>${this._t('when.label')}</legend>
      ${this._draft.variantSource ? html`<label>${this._t('when.variant_axis')}
        <ha-select .value=${this._draft.variantAxis || ''}
          @change=${event => this._setVariantAxis(event.target.value)}>
          <option value="">${this._t('when.choose_axis')}</option>
          ${this._whenAxes().map(axis => html`<option value=${axis.slot_id}
            ?selected=${this._draft.variantAxis === axis.slot_id}>
            ${this._t(`when.axis.${axis.slot_id}`)}</option>`)}
        </ha-select></label>` : ''}
      ${this._whenAxes().map(axis => {
        const producer = choices[axis.slot_id] == null ? null : this._whenProducer(axis);
        return html`<label>${this._t(`when.axis.${axis.slot_id}`)}
          <ha-select .value=${choices[axis.slot_id] == null ? '' : String(choices[axis.slot_id])}
            ?disabled=${this._draft.variantSource &&
              (this._draft.variantAxis !== axis.slot_id ||
                this._whenChoices({payload: this._draft.variantSource.definition})[axis.slot_id] != null)}
            @change=${event => this._setWhen(axis.slot_id, event.target.value)}>
            <option value="">${this._t('when.always')}</option>
            ${axis.buckets.map(bucket => html`<option value=${String(bucket.value)}
              ?selected=${choices[axis.slot_id] === bucket.value}>${this._t(bucket.label_key)}</option>`)}
          </ha-select></label>
          ${choices[axis.slot_id] != null ? producer
            ? html`<p>${this._objectName(producer.kind, producer.definition, producer.id)}</p>`
            : html`<p>${this._t('when.producer_needed',
              {fact: axis.producer_requirement.fact_type})}</p><ha-button
              @click=${() => this._startProducerFlow('/canonical_envelope',
                axis.producer_requirement)}>${this._t('create_from_ha_entity')}</ha-button>` : ''}`;
      })}
      ${this._renderErrors('/canonical_envelope')}
      ${(this._preview?.warnings || this._lastPreviewWarnings || []).filter(warning =>
        warning.object_kind === 'reaction' &&
        warning.object_id === this._draft?.payload.reaction_id &&
        warning.field_path === '/canonical_envelope').map(warning => html`<p class="banner">
          ${this._t('reaction_overlap_warning', {
            name: this._warningReactionName(warning.object_id),
            other: this._warningReactionName(warning.params.reference_id)})}</p>`)}
    </fieldset>`;
  }

  _renderGoalConditions() {
    const required = this._draft.guardCapabilities?.required || [];
    const requiredIds = new Set(required.map(item => item.capability.capability_id));
    const bindings = this._draft.conditionsProfile?.bindings || [];
    const variants = this._conditionVariants();
    return html`<section class="goal-conditions"><h3>${this._t('goal_step_conditions')}</h3>
      <p>${this._t('goal_conditions_intro')}</p>
      ${variants.map(variant => {
        const id = variant.variant;
        const index = bindings.findIndex(binding => binding.capability.capability_id === id);
        const binding = bindings[index];
        const locked = requiredIds.has(id);
        const producer = binding && this._conditionProducer(binding, this._conditionRequirement(binding));
        return html`<div class="condition"><label><ha-checkbox .checked=${index >= 0}
          ?disabled=${locked || !this._draft.guardCapabilities}
          @change=${event => this._toggleGoalCondition(id, event.target.checked)}
          ></ha-checkbox>${this._t(`choice.capability.${id}`) || id}
          ${locked ? ` · ${this._t('goal_required_by_goal')}` : ''}</label>
          ${binding ? html`${this._renderSchemaFields((variant.item_fields || []).filter(field =>
            field.field_path !== '/capability'), binding,
            `/bindings/${index}`, false, 'binding')}
            ${this._errors.filter(error => error.object_kind === 'guard_profile' &&
              error.field_path?.startsWith(`/bindings/${index}`)).map(error =>
              html`<p role="alert">${this._errorText(error)}</p>`)}
            ${producer ? html`<p>${this._objectName(producer.kind, producer.definition, producer.id)}
              ${producer.kind === 'fusion_rule' ? html` · ${this._t('goal_producer_threshold')}: ${
                producer.definition.strategy?.configuration?.entry_threshold ?? ''} / ${
                producer.definition.strategy?.configuration?.exit_threshold ?? ''}` : ''}
              <ha-button @click=${() => this._navigate('devices', producer.kind, producer.id)}
                >${this._t('open_related')}</ha-button></p>` : ''}` : ''}</div>`;
      })}
      ${this._renderWhen()}
      ${(this._draft.guardUsers || []).length
        ? html`<p>${this._t('goal_conditions_shared',
        {names: this._draft.guardUsers.map(id => this._objectName('reaction',
          (this._items.reaction || []).find(item => item.object_id === id)?.definition, id))
          .join(', ')})}</p>` : ''}
      ${this._errors.filter(error => error.object_kind === 'guard_profile' &&
        !error.field_path?.startsWith('/bindings/')).map(error =>
        html`<p role="alert">${this._errorText(error)} ${error.field_path || ''}</p>`)}
      <ha-button class="primary" ?disabled=${!this._goalConditionsDone()}
        @click=${() => this._stageGoalConditions()}
        >${this._t('goal_step_next')}</ha-button>
      <ha-button @click=${() => { this._goalStep -= 1; }}>${this._t('goal_back')}</ha-button>
    </section>`;
  }

  _renderGoalReview() {
    const tokens = this._goalStepTokens();
    const payload = this._draft.payload;
    const {advanced} = reactionPresentationFields(payload);
    return html`<section class="goal-review"><h3>${this._t('goal_step_review')}</h3>
      ${tokens.slice(0, -1).map((token, index) => html`<div class="row">
        <span>${this._goalStepLabel(token, index)}: ${this._goalStepSummary(token, index)}</span>
        <ha-button @click=${() => { this._goalStep = index; }}
          >${this._t('change')}</ha-button></div>`)}
      <label>${this._t('field.display_name')}<ha-input .value=${payload.display_name || ''}
        @input=${event => this._setField('/display_name', event.target.value)}></ha-input>
        ${this._renderErrors('/display_name')}</label>
      ${this._draft.groupCreate ? html`<label>${this._t('group.label')}<ha-input
        .value=${payload.group_label || ''}
        @input=${event => this._setField('/group_label', event.target.value)}></ha-input></label>
        ${(payload.canonical_descriptor_configuration.bundle || []).map((member, index) => html`<label>
          ${this._t('group.member_name', {id: this._goalActuatorName(member.actuator_id)})}
          <ha-input .value=${this._draft.memberNames?.[index] ??
            `${payload.group_label || ''} · ${this._goalActuatorName(member.actuator_id)}`}
            @input=${event => { const memberNames = [...this._draft.memberNames];
              memberNames[index] = event.target.value;
              this._draft = {...this._draft, memberNames}; }}></ha-input></label>`)}` : ''}
      <ha-expansion-panel><summary>${this._t('advanced')}</summary>
        ${advanced.filter(([, , path]) => path !== '/group_label')
          .map(([key, value, path]) => this._renderField(key, value, path))}
      </ha-expansion-panel>
      <p>${this._t('goal_trial_notice')}</p>
      ${this._validationUnavailable ? html`<p role="alert">${this._t('validation_unavailable')}</p>` : ''}
      ${topErrors(this._errors, payload, this._errorOwner()).map(error => this._renderError(error, true))}
      <ha-button class="primary" @click=${() => this._stageDraft()}
        >${this._t('stage_add')}</ha-button>
      <ha-button @click=${() => { this._goalStep -= 1; }}>${this._t('goal_back')}</ha-button>
    </section>`;
  }

  _goalStepLabel(token, index, draft = this._draft) {
    if (token === 'goal') return this._t('goal_step_goal');
    if (token === 'settings') return this._t('goal_step_settings');
    if (token === 'conditions') return this._t('goal_step_conditions');
    if (token === 'review') return this._t('goal_step_review');
    return this._goalNeedLabel(this._goalStepNeeds(draft)[index - 1], draft);
  }

  _goalStepSummary(token, index) {
    if (token === 'goal') return `${this._draft.goalLabel} · ${this._goalPlaceName(
      this._draft.payload.subject)}`;
    if (token === 'settings') return this._draft.goalLabel;
    if (token === 'conditions') return (this._draft.goal?.required_guard_bindings || [])
      .map(binding => this._t(`choice.capability.${binding.capability.capability_id}`) ||
        binding.capability.capability_id).join(', ');
    const need = this._goalStepNeeds()[index - 1];
    if (need.kind === 'channel') return this._goalStepMembers(need)
      .filter(member => member.actuator_id).map(member => this._goalActuatorName(member.actuator_id))
      .join(', ');
    return this._t('kind.sensor');
  }

  _renderGoalPage() {
    const root = this._draft?.goalLabel ? this._draft
      : this._nestedStack?.[0]?.consumer?.goalLabel ? this._nestedStack[0].consumer
        : this._producerFlow?.consumer?.goalLabel ? this._producerFlow.consumer
          : this._openGoalDraft;
    const tokens = root ? this._goalStepTokens(root) : ['goal'];
    const step = Math.min(this._goalStep || 0, tokens.length - 1);
    const nested = (this._nestedStack || []).length > 0 ||
      Boolean(this._producerFlow?.step === 'input');
    return html`<div class="goal-flow"><header class="goal-bar">
      <ha-button @click=${() => this._navigate('automations')}>${this._t('automations')}</ha-button>
      <h2>${root?.goalLabel ? `${root.goalLabel} · ${this._goalPlaceName(root.payload.subject)}`
        : this._t('new_goal')}</h2>
      <ha-button @click=${() => this._navigate('automations')}>${this._t('goal_exit')}</ha-button>
      </header><div class="goal-layout"><nav aria-label=${this._t('goal_steps')}>
      <p>${this._t('goal_step_counter', {step: step + 1, total: tokens.length})}</p>
      ${tokens.map((token, index) => html`<div><ha-button
        aria-current=${index === step ? 'step' : 'false'}
        ?disabled=${nested}
        @click=${() => { this._goalStep = index; }}>${this._goalStepLabel(token, index, root)}
        ${index > 0 && index < tokens.length - 2 && !root?.otherAutomation &&
          this._goalStepDone(this._goalStepNeeds(root)[index - 1], root)
            ? this._t('goal_step_done') : ''}
        ${token === 'conditions' && this._goalConditionsDone(root) ? this._t('goal_step_done') : ''}
        </ha-button>${nested && index === step ? this._nestedStack.map(level => html`
          <div class="nested-step">${this._t(`kind.${level.kind ||
            (level.step === 'fusion' ? 'fusion_rule' : 'sensor')}`)}</div>`) : ''}</div>`)}
      </nav><div class="goal-step-body">
      ${this._draft?.goalLabel && this._draftNeedsLoading ? this._renderGoalNeedCards()
        : nested ? html`<nav class="page-trail"><span>${this._t('goal_step_goal')}</span>
        <span>${this._t('goal_trail_separator')}</span><span>${this._goalStepLabel(tokens[step], step, root)}</span>
        ${this._nestedStack.map(level => html`<span>${this._t('goal_trail_separator')}</span><span>${this._t(`kind.${level.kind ||
          (level.step === 'fusion' ? 'fusion_rule' : 'sensor')}`)}</span>`)}</nav>
        ${this._deviceFlow && this._draft === root
          ? html`<h3>${this._t(`kind.${this._deviceFlow.kind}`)}</h3>${this._renderDeviceOffers()}`
          : this._renderFormPage()}`
        : !root || step === 0 ? this._renderGoalStep()
          : root.otherAutomation && step === 1 ? html`<h3>${this._t('goal_step_settings')}</h3>
            ${this._renderReactionFields()}
            <ha-button class="primary" @click=${() => { this._goalStep += 1; }}
              >${this._t('goal_step_next')}</ha-button>
            <ha-button @click=${() => { this._goalStep = 0; }}>${this._t('goal_back')}</ha-button>`
            : step <= this._goalStepNeeds().length ? this._renderGoalNeedCards()
              : tokens[step] === 'conditions' ? this._renderGoalConditions()
                : this._renderGoalReview()}
      ${this._renderGoalPrompt()}</div></div></div>`;
  }

  _hasPage(isAdmin) {
    return !!((this._groupPageKey && this._address.section === 'automations') ||
      (isAdmin && this._address.section !== 'system' &&
      (this._address.id || this._draft || this._producerFlow ||
      this._deviceFlow || this._groupPageKey || this._address.type === 'goal')));
  }

  _renderObjectSettings() {
    const current = this._selected;
    const definition = unwrap(current.definition);
    this._readonlyPage = true;
    let fields;
    if (this._formSchemas[current.object_kind]) {
      fields = this._renderSchemaFields(this._formSchemas[current.object_kind].fields.filter(field =>
        field.field_path !== `/${current.object_kind}_id`), definition);
    } else if (current.object_kind === 'reaction') {
      const {visible, advanced} = reactionPresentationFields(definition);
      const show = entries => entries.filter(([key]) => !['reaction_id',
        'reaction_descriptor_id', 'reaction_descriptor_version'].includes(key))
        .map(([key, value, path]) => this._renderField(key, value, path));
      fields = html`${show(visible.filter(([, , path]) =>
        path !== '/canonical_descriptor_configuration/trigger'))}
        <ha-expansion-panel><summary>${this._t('advanced')}</summary>
          ${show([...advanced, ...visible.filter(([, , path]) =>
            path === '/canonical_descriptor_configuration/trigger')])}</ha-expansion-panel>`;
    } else {
      fields = this._renderFields(Object.fromEntries(Object.entries(definition).filter(([key]) =>
        key !== `${current.object_kind}_id`)));
    }
    this._readonlyPage = false;
    return fields;
  }

  _openGroup(entry) {
    if (this._address.section !== 'automations' || this._address.type) this._navigate('automations');
    this._groupPageKey = entry.key;
    this._openGroupKey = null;
  }

  _renderObjectPage() {
    const current = this._selected;
    const kind = current.object_kind;
    const definition = current.definition;
    const roomId = (definition.where || definition.subject)?.room_id;
    const group = kind === 'reaction' && definition.group_label
      ? reactionGroupEntries(this._overview?.automations || []).find(entry => entry.key !== null &&
        entry.members.some(member => member.reaction_id === current.object_id)) : null;
    return html`<nav class="page-trail"><ha-button @click=${() => this._navigate(this._address.section)}
      >${this._t(this._address.section)}</ha-button>
      ${roomId ? html`<span>${this._roomName(roomId)}</span>` : ''}</nav>
      <h2>${this._objectName(kind, definition, current.object_id)}</h2>
      ${group ? html`<p><ha-button @click=${() => this._openGroup(group)}
        >${this._t('group.member_of', {group: group.label})}</ha-button></p>` : ''}
      <div class="actions"><ha-button class="primary" @click=${() => this._editSelected()}
        >${this._t('edit_object_button')}</ha-button>
        ${kind === 'reaction' && current.authored !== false &&
          this._descriptors?.find(item => item.reaction_descriptor_id ===
            definition.reaction_descriptor_id && item.version ===
            definition.reaction_descriptor_version)?.optional_direct_axes?.length
          ? html`<ha-button @click=${() => this._startVariant(current)}
            >${this._t('add_variant')}</ha-button>` : ''}
        ${current.authored === false ? '' : html`<ha-button @click=${() => this._stageRemove()}
          >${this._t('remove_object_button')}</ha-button>`}</div>
      <h3>${this._t('settings')}</h3>${this._renderObjectSettings()}
      ${Array.isArray(current.used_by) ? html`<section class="used-by"><h3>${this._t('used_by')}</h3>
        ${current.used_by.length ? html`<ul>${current.used_by.map(id => html`<li><ha-button
          @click=${() => this._navigate('automations', 'reaction', id)}>${this._objectName('reaction',
            this._items.reaction?.find(item => item.object_id === id)?.definition,
            this._t('kind.reaction'))}</ha-button></li>`)}</ul>`
          : html`<p>${this._t('used_by_none')}</p>`}
        <p>${this._t(kind === 'actuator' ? 'actuator_removal_consequence'
          : 'guard_profile_removal_consequence')}</p></section>` : ''}
      ${kind === 'reaction' ? html`
        <label>${this._t('field.display_name')}
          <ha-input .value=${this._renameName} @input=${event => {
            this._renameName = event.target.value;
            this._errors = [];
          }}></ha-input>
          ${this._renderErrors('/display_name')}</label>
        <label>${this._t('group.label')}
          <ha-input .value=${this._renameGroup} @input=${event => {
            this._renameGroup = event.target.value;
            this._errors = [];
          }}></ha-input>
          ${this._renderErrors('/group_label')}</label>
        <ha-button @click=${() => this._stageReactionRename()}>${this._t('stage_rename')}</ha-button>` : ''}
      ${this._validationUnavailable ? html`<p role="alert">${this._t('validation_unavailable')}</p>` : ''}
      ${topErrors(this._errors, {}, this._errorOwner()).map(error => this._renderError(error))}`;
  }

  _renderPage() {
    if (this._address.type === 'goal' && this._setupActive &&
      this._setupStep === 'goals' && !this._draft) return this._renderGoals();
    if (this._address.type === 'goal') return this._renderGoalPage();
    if (this._draft || this._producerFlow || this._deviceFlow) return this._renderFormPage();
    if (this._groupPageKey) return this._renderGroupPage();
    return this._renderFormPage();
  }

  _renderFormPage() {
    if (this._producerFlow?.step === 'input') return html`
      ${this._nestedHeading()}
      <h3>${this._t('producer_choose_input')}</h3>
      ${this._producerInputs().map(item => html`<ha-button class="item"
        @click=${() => this._startFusionProducer({fact_type: item.definition.fact_type,
          where: item.definition.where, unit: item.definition.unit})}
        >${item.definition.fact_type}</ha-button>`)}
      <label>${this._t('create_from_ha_entity')}<ha-select
        @change=${event => { if (event.target.value) this._createProducerSensor(event.target.value); }}>
        <option value=""></option>
        ${this._producerEntityChoices().map(row => html`<option value=${row.entity_id}
          >${row.name || row.entity_id}</option>`)}</ha-select></label>
      <label><ha-checkbox aria-label=${this._t('producer_show_all')}
        .checked=${this._producerFlow.showAll}
        @change=${event => this._replaceNested({...this._producerFlow,
          showAll: event.target.checked})}></ha-checkbox>${this._t('producer_show_all')}</label>
      <ha-button @click=${() => this._cancelProducerFlow()}>${this._nestedBackLabel()}</ha-button>`;
    if (this._draft?.sensorBatch) return this._renderSensorBatch();
    if (this._draft) return html`${this._nestedHeading() || html`<h2>${this._draft.goalLabel
      ? `${this._draft.goalLabel} · ${this._roomName(this._draft.payload.subject.room_id)}`
      : this._draft.current ? this._t('edit_object',
      {kind: this._t(`kind.${this._draft.kind}`)}) : this._t('new_object',
      {kind: this._t(`kind.${this._draft.kind}`)})}</h2>`}
      ${this._addedToConsumer ? html`<p role="status">${this._addedToConsumer}</p>` : ''}
      ${this._draft.kind === 'reaction' && this._draft.descriptor &&
        this._draft.goalLabel !== this._t(this._draft.descriptor.label_key)
        ? html`<p>${this._t(this._draft.descriptor.label_key)}</p>` : ''}
      ${this._renderGoalNeedCards()}
      ${!this._draft.goalLabel || (!this._draftNeedsLoading &&
        this._goalStep >= this._goalStepNeeds().length) ? html`
      ${!this._draft.goalLabel && this._groupChoice().show ? this._groupChoice().forced
        ? html`<p>${this._t('group.automatic_notice', {count:
          this._draft.payload.canonical_descriptor_configuration.bundle.filter(member => member.actuator_id).length,
          member: this._memberKindLabel(this._draft.payload.canonical_descriptor_configuration.bundle[0])})}</p>`
        : html`<label>${this._t('group.choice')}<ha-select
          .value=${this._draft.groupCreate ? 'each' : 'together'}
          @change=${event => this._setGroupMode(event.target.value === 'each')}>
          <option value="together">${this._t('group.together')}</option>
          <option value="each">${this._t('group.each')}</option>
        </ha-select></label>` : ''}
      ${this._draft.templateChoice !== null && this._draft.templateChoice !== undefined ? html`
        <label>${this._t('purpose_template')}<ha-select .value=${this._draft.templateChoice}
          @change=${event => this._chooseTemplate(event.target.value)}>
          <option value="">${this._t('empty_form')}</option>
          ${(this._draft.schema.templates || []).map(template => html`<option value=${template.template_id}
            ?selected=${template.template_id === this._draft.templateChoice}>
            ${this._t(`template.${template.template_id}`)}</option>`)}</ha-select></label>
        ${this._draft.templateChoice ? (() => {
          const picker = this._draft.schema.templates.find(template =>
            template.template_id === this._draft.templateChoice)?.picker || {};
          return html`<label>${this._t('field.entity_id')}<ha-entity-picker
            aria-label=${this._t('field.entity_id')} .hass=${this.hass}
            .value=${this._draft.templateEntityId || ''}
            .includeDomains=${picker.domains?.length ? picker.domains : undefined}
            .includeDeviceClasses=${picker.device_classes?.length ? picker.device_classes : undefined}
            @value-changed=${event => this._prefillTemplateEntity(event.detail?.value ?? null)}
            ></ha-entity-picker>${this._renderErrors(this._draft.kind === 'sensor'
              ? '/binding/entity_id' : '/entity_id')}${this._draft.templateError
              ? html`<span role="alert">${this._draft.templateError}</span>` : ''}</label>`;
        })() : ''}` : ''}
      ${this._draft.question ? html`<p>${this._t(this._draft.question)}</p><label>
        ${this._t('suggestion_answer')}<ha-select .value=${this._draft.questionAnswer || ''}
          required @change=${event => this._answerSuggestionQuestion(event.target.value)}>
          <option value=""></option><option value="yes">${this._t('yes')}</option>
          <option value="no">${this._t('no')}</option></ha-select></label>` : ''}
      ${this._draft.suggestionBatch ? html`<p>${this._t('suggestion_batch_count',
        {count: this._draft.suggestionBatch.length})}</p>` : ''}
      ${(this._draft.requiredDecisions || []).filter(path => this._decisionNeedsConfirmation(path))
        .map(path => html`<label class="suggestion-decision">
        <ha-checkbox aria-label=${this._t('confirm_decision',
          {field: this._t(`field.${path.split('/').filter(Boolean).at(-1)}`)})}
          .checked=${(this._draft.confirmedDecisions || []).includes(path)}
          required @change=${event => this._confirmSuggestionDecision(path, event.target.checked)}></ha-checkbox>
        ${this._t('confirm_decision', {field: this._t(`field.${path.split('/').filter(Boolean).at(-1)}`)})}
        ${this._renderErrors(path)}</label>`)}
      ${this._draft.kind === 'guard_profile' || this._draft.groupCreate ? html`
        <label>${this._t(this._draft.groupCreate ? 'group.base_id' : 'object_id')}<ha-input
          .value=${this._draft.groupCreate ? this._draft.groupBaseId : this._draft.id}
          ?readonly=${!!this._draft.current} @input=${this._setId}></ha-input>
          ${this._draft.groupCreate ? this._renderErrors('/reaction_id') : ''}</label>` : ''}
      ${this._draft.kind === 'guard_profile' && this._draft.current ? html`
        <section class="guard-profile-impact"><h3>${this._t('guard_profile_used_by')}</h3>
          ${(this._draft.current.used_by || []).length
            ? html`<ul>${this._draft.current.used_by.map(id => html`<li>${id}</li>`)}</ul>`
            : html`<p>${this._t('guard_profile_unused')}</p>`}
          <p>${this._t('guard_profile_adoption_consequence')}</p></section>` : ''}
      ${this._validationUnavailable ? html`<p role="alert">${this._t('validation_unavailable')}</p>` : ''}
      ${(overlaps => overlaps.length ? html`<p>${this._t('actuator_group_overlap', {
        actuators: overlaps.join(', ')})}</p>` : '')(
        this._draft.kind === 'actuator' ? this._actuatorGroupOverlaps() : [])}
      ${topErrors(this._errors, this._draft.payload, this._errorOwner(),
        this._draft.schema?.fields).map(error => this._renderError(error, true))}
      ${this._draft.schema ? this._renderSchemaFields(this._draft.schema.fields, this._draft.payload)
        : this._draft.kind === 'reaction' ? this._renderReactionFields() : this._renderFields(this._draft.payload)}
      ${this._draft.variantSource && this._draft.variantAxis &&
        this._whenChoices({payload: this._draft.variantSource.definition})[
          this._draft.variantAxis] == null
        ? html`<label><ha-checkbox .checked=${this._draft.variantReplaceSource}
          @change=${event => { this._draft = {...this._draft,
            variantReplaceSource: event.target.checked}; }}></ha-checkbox>
          ${this._t('variant_replace_source')}</label>` : ''}
      ${this._draft.groupCreate ? this._draft.payload.canonical_descriptor_configuration.bundle.map(
        (member, index) => html`<label>${this._t('group.member_name', {id: member.actuator_id})}
          <ha-input .value=${this._draft.memberNames[index] ?? `${this._draft.payload.group_label || ''} · ${referenceLabel(
            {reference: 'actuator'}, member.actuator_id, '', this._items, this._edits,
            () => member.actuator_id, this.hass?.locale?.language || 'en',
            (kind, definition) => this._objectName(kind, definition, member.actuator_id))}`}
            @input=${event => { const memberNames = [...this._draft.memberNames];
              memberNames[index] = event.target.value;
              this._draft = {...this._draft, memberNames}; }}></ha-input></label>`) : ''}
      ${this._draft.kind === 'guard_profile' && !this._draft.payload.bindings.some(binding =>
        binding.capability.capability_id === 'ambient_dark') ? html`<ha-button @click=${() => {
          this._draft = {...this._draft, payload: addAmbientDark(this._draft.payload)};
          this._validateDraft();
        }}>${this._t('add_ambient_dark')}</ha-button>` : ''}
      ${this._draft.kind === 'guard_profile' && !this._draft.payload.bindings.some(binding =>
        binding.capability.capability_id === 'occupancy') ? html`<ha-button @click=${() => {
          this._draft = {...this._draft, payload: addOccupancy(this._draft.payload)};
          this._validateDraft();
        }}>${this._t('add_occupancy')}</ha-button>` : ''}
      <ha-button class="primary" ?disabled=${this._draft.templateLoading ||
        Boolean(this._draft.templateChoice && !this._draft.suggestion)}
        @click=${() => this._stageDraft()}>${this._nestedFlow()
          ? this._nestedSaveLabel() : this._t(this._draft.current ? 'stage_replace' : 'stage_add')}</ha-button>
      <ha-button @click=${() => this._cancelDraft()}>${this._nestedFlow()
        ? this._nestedBackLabel() : this._t('cancel')}</ha-button>` : ''}`;
    if (this._address.id && !this._selected) return html`<h2>${this._t('inspector')}</h2>
      <p class="hint">${this._t(this._loadingData ? 'loading' : 'unavailable_item')}</p>`;
    if (this._selected) return this._renderObjectPage();
    return '';
  }

  _renderAutomationCard(item, isAdmin) {
    return html`<ha-card class="auto">
      <div class="hd"><span class="pill ${modeTone(item.mode)}">${this._t(`mode.${item.mode}`)}</span>
        <strong>${item.display_name}</strong></div>
      <div>${this._t(`why.${item.mode}`)}</div>
      <div class="actions">
      ${isAdmin ? html`<ha-button @click=${() => this._navigate('automations', 'reaction', item.reaction_id)}>
        ${this._t('open_related')}</ha-button>` : ''}
      ${this._canOfferAction('promote', item) ? html`<ha-button
        @click=${() => this._prepareAction('promote', item)}>${this._t('promote')}</ha-button>` : ''}
      ${this._canOfferAction('disable', item) ? html`<ha-button
        @click=${() => this._prepareAction('disable', item)}>${this._t('disable')}</ha-button>` : ''}
      ${this._canOfferAction('revoke', item) ? html`<ha-button
        @click=${() => this._prepareAction('revoke', item)}>${this._t('revoke_consent')}</ha-button>` : ''}
      </div></ha-card>`;
  }

  _renderGroupFields(entry, saved) {
    const fields = groupCommonFields(saved, this._edits);
    if (!fields) return '';
    const descriptor = (this._descriptors || []).find(item =>
      item.reaction_descriptor_id === saved[0].definition.reaction_descriptor_id &&
      item.version === saved[0].definition.reaction_descriptor_version);
    return html`<section class="group-fields"><ha-button @click=${() => {
      this._openGroupKey = this._openGroupKey === entry.key ? null : entry.key;
    }}>${this._t(this._openGroupKey === entry.key ? 'group.close_form' : 'group.edit_common')}</ha-button>
      ${this._openGroupKey === entry.key ? html`<div>${fields.map(field => {
        const name = field.path.split('/').at(-1);
        return html`<div>${field.different ? html`<span>${this._t('group.different_values')}</span>` : ''}
          ${field.editableMemberIds.length
            ? this._renderField(name, field.value, field.path, descriptor, field.different)
            : html`<label>${this._t(`field.${name}`)}<ha-input readonly
              .value=${field.different ? '' : field.value ?? ''}></ha-input></label>`}
          ${field.readonlyMemberIds.length ? html`<p>${this._t('group.read_only_for',
            {members: field.readonlyMemberIds.join(', ')})}</p>` : ''}</div>`;
      })}</div>` : ''}</section>`;
  }

  _renderGroupPage() {
    const entry = reactionGroupEntries(this._overview?.automations || [])
      .find(group => group.key === this._groupPageKey);
    if (!entry) return html`<p class="hint">${this._t('unavailable_item')}</p>`;
    const saved = entry.members.map(member => (this._items?.reaction || []).find(item =>
      item.object_id === member.reaction_id));
    const isAdmin = (this._session?.roles || []).includes('administrator');
    return html`<nav class="page-trail"><ha-button @click=${() => { this._groupPageKey = null; }}
      >${this._t('automations')}</ha-button></nav><h2>${entry.label}</h2>
      <div class="cards">${entry.members.map(item => html`${this._renderAutomationCard(item, isAdmin)}
        ${isAdmin ? html`<ha-button @click=${() => this._stageRemove(saved.find(member =>
          member?.object_id === item.reaction_id) || null)}>${this._t('group.remove_member')}</ha-button>` : ''}`)}</div>
      <div class="actions">
        ${entry.members.some(item => this._canOfferAction('promote', item)) ? html`<ha-button
          @click=${() => this._prepareGroupAction('promote', entry.members)}
          >${this._t('group.promote_all')}</ha-button>` : ''}
        ${entry.members.some(item => this._canOfferAction('disable', item)) ? html`<ha-button
          @click=${() => this._prepareGroupAction('disable', entry.members)}
          >${this._t('group.disable_all')}</ha-button>` : ''}
        ${entry.members.some(item => this._canOfferAction('revoke', item)) ? html`<ha-button
          @click=${() => this._prepareGroupAction('revoke', entry.members)}
          >${this._t('group.revoke_all')}</ha-button>` : ''}
      </div>
      ${isAdmin && saved.every(Boolean) ? html`${this._renderGroupFields(entry, saved)}
        ${saved[0]?.authored !== false && saved.every(item => item.definition.reaction_descriptor_id ===
          saved[0].definition.reaction_descriptor_id &&
          item.definition.reaction_descriptor_version === saved[0].definition.reaction_descriptor_version) &&
          this._descriptors?.find(item => item.reaction_descriptor_id ===
            saved[0].definition.reaction_descriptor_id && item.version ===
            saved[0].definition.reaction_descriptor_version)?.optional_direct_axes?.length
          ? html`<ha-button @click=${() => this._startVariant(saved[0])}
            >${this._t('add_variant')}</ha-button>` : ''}
        ${addMemberDraft(saved) ? html`<ha-button @click=${() => this._startGroupMember(entry)}
          >${this._t('group.add_member')}</ha-button>` : ''}
        <label>${this._t('group.rename')}<ha-input
          .value=${this._groupLabels[entry.key] ?? entry.label}
          @input=${event => { this._groupLabels = {...this._groupLabels,
            [entry.key]: event.target.value}; }}></ha-input></label>
        <ha-button @click=${() => this._stageGroupRename(entry)}>${this._t('stage_rename')}</ha-button>` : ''}
      ${this._errors.filter(error => entry.members.some(member =>
        member.reaction_id === error.object_id)).map(error => html`<p role="alert">
          ${this._errorObject(error)} ${this._errorText(error)}</p>`)}`;
  }

  _renderAutomations(roles) {
    const isAdmin = roles.includes('administrator');
    const items = this._overview?.automations || [];
    if (!items.length && isAdmin && this._address.section === 'automations') return '';
    const entries = reactionGroupEntries(items);
    const byRoom = new Map();
    for (const entry of entries) {
      const saved = (this._items?.reaction || []).find(item =>
        item.object_id === entry.members[0].reaction_id);
      const subject = saved?.definition?.subject;
      const roomId = subject?.scope === 'room' ? subject.room_id : null;
      if (!byRoom.has(roomId)) byRoom.set(roomId, []);
      byRoom.get(roomId).push(entry);
    }
    const roomIds = [...byRoom.keys()].sort((a, b) => a === null ? 1 : b === null ? -1
      : this._roomName(a).localeCompare(this._roomName(b)));
    return html`<ha-card class="object-list"><h3>${this._t('automations')}</h3>
      ${items.length ? html`${roomIds.map(roomId => html`<div class="cards">
        ${isAdmin && this._address.section === 'automations' ? html`<h4>${roomId === null
          ? this._t('no_room') : this._roomName(roomId)}</h4>` : ''}
        ${byRoom.get(roomId).map(entry => entry.key === null
        ? this._renderAutomationCard(entry.members[0], isAdmin)
        : html`<ha-card class="auto"><ha-button @click=${() => this._openGroup(entry)}
          ><strong>${entry.label}</strong> · ${this._t('group.member_count',
            {count: entry.members.length})}</ha-button></ha-card>`)}</div>`)}`
        : html`<p class="hint">${this._t('no_automations')}</p>`}
    </ha-card>`;
  }

  _renderOverviewHolds() {
    const items = (this._overview?.pending_items || []).filter(item =>
      item.kind === 'reconciliation_hold');
    if (!items.length) return '';
    return html`<ha-card class="object-list"><h3>${this._t('hold.pending_title')}</h3>
      <div class="cards">${items.map(item => html`<ha-card class="auto">
        <strong>${item.effective_name}</strong>
        <div>${this._t(item.held_addition ? 'hold.pending_addition' : 'hold.pending_removal')}</div>
        <div class="actions"><ha-button @click=${async () => {
          await this._stageRemove(item);
          if (this._edits.some(edit => edit.object_kind === 'reconciliation_hold' &&
            edit.object_id === item.object_id && edit.operation === 'remove')) {
            this._navigate('changes');
          }
        }}>${this._t('hold.apply_change')}</ha-button></div>
      </ha-card>`)}</div></ha-card>`;
  }

  _renderAuthority() {
    const authority = this._overview?.consent_authority;
    if (!authority) return '';
    const selected = this._authoritySelection || authority.person_ids;
    const people = (this._items.person || []).filter(item => {
      const fields = item.definition || {};
      return fields.household_role === 'resident' && !!fields.ha_user_id;
    });
    const removed = new Set(authority.person_ids.filter(id => !selected.includes(id)));
    const affected = authority.current_grants.filter(grant => removed.has(grant.granted_by_person_id));
    const changed = selected.length !== authority.person_ids.length ||
      selected.some(id => !authority.person_ids.includes(id));
    return html`<ha-card class="object-list"><h3>${this._t('consent_authority')}</h3>
      <p class="hint">${this._t('authority_help')}</p>
      ${people.map(person => html`<label><ha-checkbox aria-label=${person.object_id}
        .checked=${selected.includes(person.object_id)}
        @change=${event => this._setAuthorityPerson(person.object_id, event.target.checked)}></ha-checkbox>
        ${person.object_id}</label>`)}
      ${affected.map(grant => html`<label>${this._t('grant_disposition', {id: grant.reaction_id})}
        <ha-select .value=${this._dispositionChoices[`${grant.reaction_id}\0${grant.granted_by}`] || ''}
          @change=${event => this._setDisposition(grant, event.target.value)}>
          <option value="">${this._t('choose_disposition')}</option>
          <option value="retain_current_consent">${this._t('retain_current_consent')}</option>
          <option value="revoke_current_consent">${this._t('revoke_current_consent')}</option>
        </ha-select></label>`)}
      <ha-button ?disabled=${!changed || requiredDispositions(authority, selected,
        this._dispositionChoices) === null}
        @click=${() => this._prepareAction('stage_authority')}>
        ${this._t('stage_authority')}</ha-button>
    </ha-card>`;
  }

  _renderTodo() {
    const items = this._todo?.items || [];
    return html`<ha-card class="object-list">${items.length ? html`<div class="cards">${items.map(item => html`
      <ha-card class="auto"><div class="hd"><span class="pill held">${this._t(
        'mode.authorized_awaiting_household_consent')}</span><strong>${item.display_name}</strong></div>
        <div>${this._t('why.authorized_awaiting_household_consent')}</div>
        <div class="actions"><ha-button class="primary" @click=${() => this._prepareAction('grant', item)}>
          ${this._t('grant_consent')}</ha-button></div>
      </ha-card>`)}</div>` : html`<p class="hint">${this._t('no_consent_requests')}</p>`}</ha-card>`;
  }

  _renderActionDialog() {
    const pending = this._pendingAction;
    if (!pending) return '';
    return html`<div class="dialog-backdrop"><section class="action-dialog" role="dialog"
      aria-modal="true" aria-label=${this._t('confirm_action')}>
      <h2>${this._t(`action.${pending.action}`)}</h2>
      ${pending.members ? html`<ul>${pending.members.map(member => html`<li>
        <strong>${member.display_name}</strong>:
        ${pending.commands.some(entry => entry.member.reaction_id === member.reaction_id)
          ? this._t(`consequence.${pending.action}`, {name: member.display_name})
          : html`<span>${this._t('group.not_applicable')}</span>`}
        ${pending.results?.some(result => result.reaction_id === member.reaction_id) ? html`<span role="status">${this._t('group.action_result',
          {result: pending.results.find(result => result.reaction_id === member.reaction_id)?.outcome,
            code: pending.results.find(result => result.reaction_id === member.reaction_id)?.code || ''})}</span>` : ''}
      </li>`)}</ul>` : html`<p>${this._t(`consequence.${pending.action}`,
        {name: pending.item?.display_name || ''})}</p>`}
      ${this._actionError ? html`<p role="alert">${this._t('action_rejected',
        {code: this._actionError})}</p>` : ''}
      <div class="actions"><ha-button ?disabled=${this._busyAction} @click=${() => { this._pendingAction = null; }}>
        ${this._t('cancel')}</ha-button>
      ${pending.results ? '' : html`<ha-button class="primary" ?disabled=${this._busyAction}
        @click=${() => this._confirmAction()}>${this._t('confirm_action')}</ha-button>`}</div>
    </section></div>`;
  }

  _renderAvatar() {
    const avatar = this._overview?.avatar;
    if (!avatar) return '';
    const images = avatarImages(avatar);
    return html`<picture class="avatar">
      <source srcset=${images.animated} media="(prefers-reduced-motion: no-preference)">
      <img src=${images.still} width="96" height="96" alt=${avatarAlt(avatar, this._t.bind(this))}></picture>`;
  }

  render() {
    const state = panelState(this._session, this._reachable);
    const roles = this._session?.roles || [];
    const isAdmin = roles.includes('administrator');
    const isResident = roles.includes('resident');
    const section = isAdmin ? this._address.section
      : (isResident && ['overview', 'todo', 'automations'].includes(this._address.section) &&
        this._address.type !== 'goal'
        ? this._address.section : 'overview');
    const health = healthEntityState(this.hass);
    const banner = state === 'unreachable' ? null
      : healthBanner(health, roles, panelBundleId, this._session?.panel_bundle_id);
    if (state === 'unreachable') return html`
      <main class="center" role="alert"><h1>${this._t('unreachable')}</h1>
        <ha-button @click=${() => this._loadSession()}>${this._t('retry')}</ha-button></main>`;
    const automations = this._overview?.automations || [];
    const active = automations.filter(item => item.mode === 'automatic').length;
    const todoCount = this._todo?.items?.length || 0;
    return html`<div class="app">
      <header>${this._renderAvatar()}<h1>${this._t('panel_title')}</h1>
        <div class="chips">
        ${['ok', 'degraded', 'error'].includes(health) ? html`<span class="chip ${health}"><span class="dot"></span>${this._t('status')}: ${this._t(`health_chip_${health}`)}</span>` : ''}
        ${isAdmin && automations.length ? html`<span class="chip todo"><span class="dot"></span>${this._t('chip_automations',
          {active, stopped: automations.length - active})}</span>` : ''}
        ${isResident && todoCount ? html`<span class="chip todo"><span class="dot"></span>${this._t('chip_todo',
          {count: todoCount})}</span>` : ''}</div></header>
      ${isAdmin || isResident ? html`<nav role="tablist" aria-label=${this._t('panel_title')}>
        ${(isAdmin ? sections : ['overview', 'todo', 'automations']).concat(isAdmin && isResident ? ['todo'] : []).map(item => html`<button
          role="tab" class="tab" aria-selected=${section === item ? 'true' : 'false'}
          @click=${() => this._navigate(item, item === 'system' ? 'info' : undefined)}>${this._t(item)}</button>`)}</nav>` : ''}
      ${banner ? html`<div class="banner" role="status">${this._t(banner)}
        ${isAdmin && (banner === 'health_degraded' || banner === 'health_error_admin') ? html`
          ${this._healthSentences().map(sentence => html`<p>${sentence}</p>`)}
          <a href="/heima/system/health" @click=${event => {
            event.preventDefault(); this._navigate('system', 'health');
          }}>${this._t('system_health')}</a>` : ''}
        ${banner === 'panel_outdated' ? html`<ha-button @click=${() => window.location.reload()}>
          ${this._t('reload_page')}</ha-button>` : ''}</div>` : ''}
      ${isAdmin ? this._renderChangesLink() : ''}
      <div class="layout"><main>
        <h2>${this._t(section)}</h2>
        ${this._actionError && !this._pendingAction ? html`<p role="alert">${this._t('action_rejected',
          {code: this._actionError})}</p>` : ''}
        ${isAdmin && this._setupActive && setupSection(this._setupStep) === section
          ? html`<div class="banner" role="status">${this._t('setup_current',
            {step: this._t(`setup_step.${this._setupStep}`),
              order: setupSections.indexOf(this._setupStep) + 1})}</div>` : ''}
        ${section !== 'system' && this._readError ? html`<p role="alert">${this._t('load_error')}
          <ha-button @click=${() => this._loadPanelReads()}>${this._t('retry')}</ha-button></p>` : ''}
        ${isAdmin && section === 'changes' ? this._renderChangeSetPage()
          : this._hasPage(isAdmin) ? html`<ha-card class="form-card">${this._renderPage()}</ha-card>`
          : isAdmin && section === 'system' ? html`
          <nav><ha-button @click=${() => this._navigate('system', 'health')}>${this._t('system_health')}</ha-button>
            <ha-button @click=${() => this._navigate('system', 'info')}>${this._t('system_info')}</ha-button></nav>
          ${this._address.type === 'health' ? this._renderHealth() : this._renderInfo()}
          ${this._renderDiagnosticsDownload()}`
          : !isAdmin && state === 'unconfigured' ? html`<div class="empty"><p>${this._t('unconfigured_public')}</p></div>`
          : section === 'overview' ? html`
            ${isAdmin && this._setupStep ? html`<div class="empty"><p>${this._t('setup_intro')}</p>
              <p>${setupSections.map(step => this._t(`setup_step.${step}`)).join(' → ')}</p>
              <ha-button @click=${() => this._startSetup()}>${this._t('continue_setup')}</ha-button></div>` : ''}
            ${this._renderAutomations(roles)}
            ${isAdmin ? this._renderOverviewHolds() : ''}`
            : section === 'todo' ? this._renderTodo()
              : section === 'automations' ? html`${this._renderAutomations(roles)}
                ${isAdmin ? this._renderAdmin(section) : ''}`
                : section === 'people' ? html`${this._renderAdmin(section)}${this._renderAuthority()}`
                  : this._renderAdmin(section)}
      </main></div>
      ${this._renderActionDialog()}
      ${this._toast ? html`<div class="toast" role="status">${this._toast}</div>` : ''}</div>`;
  }

  // Mockup tokens of D-I6-5 mapped onto HA theme variables; map-only tokens wait for the map.
  static styles = css`
    :host { display:block; min-height:100%; color:var(--primary-text-color); background:var(--primary-background-color); font-family:var(--paper-font-body1_-_font-family, inherit); font-size:15px; line-height:1.45; }
    .app { max-width:1280px; margin:0 auto; padding:18px 16px 28px; display:flex; flex-direction:column; gap:14px; }
    header { display:flex; flex-wrap:wrap; align-items:center; gap:12px 18px; }
    h1 { font-size:1.9rem; font-weight:600; letter-spacing:.02em; text-transform:uppercase; margin:0; }
    h2 { font-size:1.35rem; font-weight:600; margin:0 0 12px; }
    h3 { font-size:.8rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--secondary-text-color); margin:0 0 8px; }
    code { font-family:var(--code-font-family, ui-monospace, monospace); font-size:.78rem; color:var(--secondary-text-color); overflow-wrap:anywhere; }
    .avatar img { display:block; width:96px; height:96px; border-radius:16px; object-fit:cover; }
    @media (max-width: 600px) { .avatar img { width:72px; height:72px; } }
    .chips { display:flex; flex-wrap:wrap; gap:8px; }
    .chip { display:inline-flex; align-items:center; gap:6px; padding:3px 10px; border-radius:999px; background:var(--card-background-color); border:1px solid var(--divider-color); font-size:.85rem; }
    .chip .dot { width:8px; height:8px; border-radius:50%; background:var(--success-color); }
    .chip.degraded .dot { background:var(--warning-color); } .chip.error .dot { background:var(--error-color); }
    .chip.todo .dot { background:var(--primary-color); }
    nav { display:flex; flex-wrap:wrap; gap:4px; border-bottom:1px solid var(--divider-color); }
    ha-button { margin:2px; }
    .change-summary { width:100%; text-align:left; }
    .goal-steps { margin-bottom:12px; } .goal-steps nav { margin-bottom:12px; }
    .goal-bar { display:flex; align-items:center; gap:12px; justify-content:space-between;
      border-bottom:1px solid var(--divider-color); margin-bottom:16px; }
    .goal-bar h2 { margin:0; }
    .goal-layout { display:grid; grid-template-columns:minmax(180px, 240px) minmax(0, 1fr);
      gap:24px; }
    .goal-layout > nav { display:flex; flex-direction:column; align-items:stretch;
      border:0; border-right:1px solid var(--divider-color); padding-right:12px; }
    .goal-layout > nav ha-button { display:block; text-align:left; }
    .goal-step-body { min-width:0; }
    .goal-choice ha-button { display:block; }
    .goal-choice ha-button[aria-current="true"] {
      background:var(--primary-color); color:var(--text-primary-color, var(--primary-text-color));
    }
    .goal-choice .goal-needs { display:block; }
    .nested-step { padding:4px 12px 4px 24px; color:var(--secondary-text-color); }
    @media (max-width: 700px) { .goal-layout { grid-template-columns:1fr; }
      .goal-layout > nav { border-right:0; border-bottom:1px solid var(--divider-color); } }
    ha-button:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
    nav .tab { border:0; border-radius:0; background:none; color:var(--secondary-text-color); font-size:.95rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; padding:8px 14px; border-bottom:3px solid transparent; margin-bottom:-1px; }
    nav .tab[aria-selected="true"] { color:var(--primary-text-color); border-bottom-color:var(--primary-color); }
    .layout { display:block; }
    main { min-width:0; }
    .empty, .object-list, .change-set, .suggestions { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; padding:16px; }
    .form-card { display:block; padding:16px; }
    .object-list { margin-bottom:14px; } .object-list ha-button { margin:0 6px 6px 0; }
    .suggestions { margin-bottom:14px; } .suggestion-group { border-top:1px solid var(--divider-color); padding:10px 0; }
    .suggestion { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin:8px 0; }
    .suggestion strong { margin-right:auto; } .suggestion p { width:100%; margin:0; }
    .suggestion-toggle { margin:0 0 8px; } .suggestion-decision { display:flex; align-items:center; gap:6px; }
    .hint, .empty p { color:var(--secondary-text-color); font-size:.87rem; margin:0 0 8px; }
    .banner { padding:10px 12px; border-left:3px solid var(--warning-color); border-radius:0 8px 8px 0; background:var(--card-background-color); }
    p[role=alert], div[role=alert] { padding:6px 10px; border-left:3px solid var(--error-color); border-radius:0 8px 8px 0; background:var(--card-background-color); font-size:.9rem; }
    .ok-item { padding:6px 10px; border-left:3px solid var(--success-color); border-radius:0 8px 8px 0; font-size:.9rem; margin:0; }
    .center { display:grid; place-content:center; text-align:center; min-height:60vh; gap:14px; }
    .cards { display:flex; flex-direction:column; gap:8px; }
    .auto { display:flex; flex-direction:column; gap:4px; padding:10px 12px; border:1px solid var(--divider-color); border-radius:10px; background:var(--primary-background-color); }
    .auto .hd { display:flex; align-items:center; gap:8px; }
    .auto .actions:empty { display:none; }
    .actions { display:flex; flex-wrap:wrap; gap:8px; justify-content:flex-end; margin-top:4px; }
    .pill { font-size:.7rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; padding:2px 7px; border-radius:999px; white-space:nowrap; border:1px solid transparent; }
    .pill.on { color:var(--primary-color); background:color-mix(in srgb, var(--primary-color) 16%, transparent); }
    .pill.held { color:var(--warning-color); border-color:var(--warning-color); }
    .pill.bad { color:var(--error-color); border-color:var(--error-color); }
    .pill.off { color:var(--secondary-text-color); background:var(--secondary-background-color); border-color:var(--divider-color); }
    .rows { list-style:none; margin:8px 0; padding:0; }
    .row { display:flex; flex-wrap:wrap; align-items:center; gap:6px 10px; padding:6px 0; border-bottom:1px solid var(--divider-color); }
    .row:last-child { border-bottom:0; } .row .nm { margin-right:auto; min-width:0; }
    label { display:block; margin:10px 0; font-size:.9rem; }
    ha-input, ha-select { display:block; width:100%; margin-top:4px; }
    ha-checkbox, ha-switch { margin-right:8px; }
    ha-expansion-panel > summary { display:none; }
    fieldset { border:1px solid var(--divider-color); border-radius:8px; margin:12px 0; min-width:0; }
    legend { font-size:.9rem; } .array-item { border-bottom:1px solid var(--divider-color); padding-bottom:8px; }
    .field-error { display:block; color:var(--error-color); font-size:.8rem; margin-top:3px; }
    .dialog-backdrop { position:fixed; inset:0; z-index:10; background:var(--mdc-dialog-scrim-color, rgba(0,0,0,.45)); display:grid; place-items:center; padding:16px; }
    .action-dialog { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:14px; padding:18px; width:min(420px,100%); box-sizing:border-box; display:flex; flex-direction:column; gap:14px; box-shadow:0 18px 50px rgba(0,0,0,.25); }
    .action-dialog h2, .action-dialog p { margin:0; }
    .toast { position:fixed; left:50%; bottom:18px; transform:translateX(-50%); z-index:11; max-width:calc(100% - 32px); padding:8px 14px; border-radius:8px; background:var(--primary-text-color); color:var(--card-background-color); font-size:.85rem; }
    .change-set .actions, .change-set > ha-button { margin-top:8px; }
    .change-group, .change-conflict { border-bottom:1px solid var(--divider-color); padding:8px 0; }
    .change-group h3, .change-conflict h3 { margin:.4em 0; }
    .change-fields { width:100%; padding-left:22px; color:var(--secondary-text-color); }
    @media(max-width:600px) { .change-summary { position:fixed; z-index:8; left:0; bottom:0;
      width:100%; margin:0; padding:12px 16px; border-radius:0; box-shadow:0 -2px 10px rgba(0,0,0,.18); }
      .app { padding-bottom:70px; } }
    .preview { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:12px; }
    .preview section { padding:10px; border:1px solid var(--divider-color); border-radius:8px; overflow-wrap:anywhere; }
    .preview ul { padding-left:20px; }
    @media(max-width:899px) { .preview { grid-template-columns:1fr; } }
  `;
}
customElements.define('heima-v3-panel', HeimaV3Panel);
