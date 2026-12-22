import test from 'node:test';
import assert from 'node:assert/strict';
import {formKinds, newPayload, ownerLayer, makeEdit, objectIdFor, putEdit,
  changeSet, fieldErrors, topErrors, foreignError, renderedPointers, setPayloadField, commonGeneration,
  reactionRenameEdit, savedPayload, savedEdit, unwrap, formVariants, addAmbientDark, addOccupancy,
  HYSTERESIS, PHYSICAL_EVIDENCE, wirePayload, isReadonlyField, payloadFromSchema,
  defaultListItem, schemaVariantFor, canonicalChoice, referenceChoices, referenceLabel, pendingProducerMatches,
  locationLabel, memberChannelChoices, memberChannelOffers, firstMemberChannel,
  generatedProducerOffers, memberPickerTemplates, memberPickerTemplateFor,
  bindGoalNeedChannel} from '../src/forms.js';

const channelDescriptor = {member_channel_pairs: {light_state: [
  {channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'},
  {channel_kind: 'light', actuation_adapter_id: 'ha_switch_v1'}],
  activate_extraction: []}};
const member = {actuator_id: '', controlled_channel: '', action_intent: 'light_state'};
const room = id => ({scope: 'room', room_id: id});
const actuator = (id, place, channels = [{channel_kind: 'light',
  actuation_adapter_id: 'ha_light_v1', controlled_channel: 'on_off'}]) =>
  ({object_id: id, definition: {where: room(place), display_name: `Lamp ${id}`, channels}});

test('CA4-231/S2: Room member offers only same-Room translated channels', () => {
  const items = {actuator: [actuator('lamp_cucina', 'cucina'), actuator('lamp_studio', 'studio')]};
  assert.deepEqual(memberChannelChoices(member, room('cucina'), channelDescriptor, items)
    .map(item => item.actuator_id), ['lamp_cucina']);
});

test('CA4-231/S3: pending Actuator add is a channel choice', () => {
  const edits = [{object_kind: 'actuator', object_id: 'new', operation: 'add',
    payload: actuator('new', 'cucina').definition}];
  assert.equal(memberChannelChoices(member, room('cucina'), channelDescriptor, {}, edits)[0].actuator_id,
    'new');
});

test('CA4-231/S4: pending remove and replace use the candidate definition', () => {
  const items = {actuator: [actuator('lamp_cucina', 'cucina')]};
  assert.deepEqual(memberChannelChoices(member, room('cucina'), channelDescriptor, items,
    [{object_kind: 'actuator', object_id: 'lamp_cucina', operation: 'remove'}]), []);
  assert.deepEqual(memberChannelChoices(member, room('cucina'), channelDescriptor, items,
    [{object_kind: 'actuator', object_id: 'lamp_cucina', operation: 'replace',
      payload: actuator('lamp_cucina', 'studio').definition}]), []);
});

test('CA4-231/S5: zero-channel switch offers its question template only', () => {
  const items = {actuator: [actuator('switch', 'cucina', [])]};
  const templates = [{template_id: 'layer2.channel.ha_switch_v1', question: 'switch.question'}];
  assert.deepEqual(memberChannelChoices(member, room('cucina'), channelDescriptor, items), []);
  assert.deepEqual(memberChannelOffers(member, room('cucina'), channelDescriptor, [], templates,
    items).templates, templates);
});

test('ONB-2a-fix: show all uses every paired picker while buttons require a question', () => {
  const templates = [
    {template_id: 'layer2.channel.ha_light_v1', picker: {domains: ['light']}},
    {template_id: 'layer2.channel.ha_switch_v1', question: 'switch.question',
      picker: {domains: ['switch']}},
  ];
  assert.deepEqual(memberChannelOffers(member, room('cucina'), channelDescriptor, [], templates)
    .templates.map(item => item.template_id), ['layer2.channel.ha_switch_v1']);
  assert.deepEqual(memberPickerTemplates(member, channelDescriptor, templates)
    .map(item => item.template_id), templates.map(item => item.template_id));
  assert.equal(memberPickerTemplateFor(member, channelDescriptor, templates,
    'light.lamp')?.template_id, 'layer2.channel.ha_light_v1');
  assert.equal(memberPickerTemplateFor(member, channelDescriptor, templates,
    'switch.relay')?.template_id, 'layer2.channel.ha_switch_v1');
});

test('CA4-231/S6: empty intent pair list offers no channel', () => {
  const intent = {...member, action_intent: 'activate_extraction'};
  assert.deepEqual(memberChannelChoices(intent, room('cucina'), channelDescriptor,
    {actuator: [actuator('lamp', 'cucina')]}), []);
});

test('CA4-231/S7: stored out-of-filter member remains selected', () => {
  const saved = {...member, actuator_id: 'lamp_studio', controlled_channel: 'on_off'};
  assert.equal(memberChannelChoices(saved, room('cucina'), channelDescriptor,
    {actuator: [actuator('lamp_studio', 'studio')]}).at(-1).actuator_id, 'lamp_studio');
});

test('CA4-229/S4: Room offers two Actuator suggestions and chooses a new light channel', () => {
  const suggestions = ['one', 'two'].map(id => ({key: {source: 'actuator_entity', source_id: id},
    object_kind: 'actuator', room_id: 'cucina', template_id: 'layer2.channel.ha_light_v1',
    definition: {actuator_id: id, entity_id: `light.${id}`}}));
  const offers = memberChannelOffers(member, room('cucina'), channelDescriptor, suggestions, [], {});
  assert.equal(offers.suggestions.length, 2);
  assert.deepEqual(firstMemberChannel({actuator_id: 'new', channels: [{channel_kind: 'light',
    actuation_adapter_id: 'ha_light_v1', controlled_channel: 'on_off'}]},
  channelDescriptor.member_channel_pairs.light_state),
  {actuator_id: 'new', controlled_channel: 'on_off'});
});

test('CA4-229/S8: zero-channel new Actuator leaves member unchanged', () => {
  assert.equal(firstMemberChannel({actuator_id: 'switch', channels: []},
    channelDescriptor.member_channel_pairs.light_state), null);
});

test('CA4-229/S3: generated-producer offers use need keys and stop when met', () => {
  const suggestion = {key: {source: 'discovery_entity', source_id: 'motion.one'}};
  const template = {template_id: 'layer2.occupancy_evidence'};
  const need = {met: false, suggestion_keys: [suggestion.key, {source: 'missing', source_id: 'x'}],
    template_ids: [template.template_id]};
  assert.deepEqual(generatedProducerOffers(need, [suggestion], [template]),
    {suggestions: [suggestion], templates: [template]});
  assert.deepEqual(generatedProducerOffers({...need, met: true}, [suggestion], [template]),
    {suggestions: [], templates: []});
});

test('CA4-231 labels and Zone and casa subjects follow channel scope', () => {
  const channels = [{channel_kind: 'light', actuation_adapter_id: 'ha_light_v1',
    controlled_channel: 'left'}, {channel_kind: 'light', actuation_adapter_id: 'ha_light_v1',
    controlled_channel: 'right'}];
  const items = {actuator: [actuator('one', 'cucina'), actuator('two', 'studio', channels)],
    zone: [{object_id: 'home', definition: {room_ids: ['studio']}}]};
  assert.equal(memberChannelChoices(member, room('cucina'), channelDescriptor, items)[0].label,
    'Lamp one');
  assert.deepEqual(memberChannelChoices(member, {scope: 'zone', zone_id: 'home'},
    channelDescriptor, items).map(item => item.label), ['Lamp two · left', 'Lamp two · right']);
  assert.equal(memberChannelChoices(member, {scope: 'casa'}, channelDescriptor, items).length, 3);
});

test('CA4-244/S12: selected out-of-filter member retains its channel label', () => {
  const channels = ['left', 'right'].map(controlled_channel => ({channel_kind: 'light',
    actuation_adapter_id: 'ha_light_v1', controlled_channel}));
  const selected = {...member, actuator_id: 'two', controlled_channel: 'right'};
  const choices = memberChannelChoices(selected, room('cucina'), channelDescriptor,
    {actuator: [actuator('two', 'studio', channels)]});
  assert.deepEqual(choices.map(choice => choice.label), ['Lamp two · right']);
});

test('CA4-216/S3-S5: reference choices include staged producers and named objects', () => {
  const items = {room: [{object_id: 'living', definition: {display_name: 'Living room'}}]};
  const edits = [
    {operation: 'add', object_kind: 'room', object_id: 'study', payload: {display_name: 'Study'}},
    {operation: 'add', object_kind: 'sensor', payload: {fact_type: 'light.level',
      where: {scope: 'room', room_id: 'living'}}},
    {operation: 'add', object_kind: 'fusion_rule', payload: {produces: 'occupancy.physical',
      where: {scope: 'room', room_id: 'study'}}},
  ];
  const translate = key => key;
  const rooms = {reference: 'room', choices: ['outside', 'living']};
  assert.deepEqual(referenceChoices(rooms, 'study', items, edits).choices,
    ['outside', 'living', 'study']);
  assert.equal(referenceChoices(rooms, 'study', items, edits).values, null);
  assert.equal(referenceLabel(rooms, 'living', 'other_side', items, edits, translate, 'en'), 'Living room');
  assert.equal(referenceLabel(rooms, 'study', 'room_id', items, edits, translate, 'en'), 'Study');
  assert.equal(referenceLabel(rooms, 'outside', 'other_side', items, edits, translate, 'en'),
    'choice.other_side.outside');
  const types = referenceChoices({reference: 'state_producer', choices: []}, '', items, edits);
  assert.deepEqual(types.choices, ['light.level', 'occupancy.physical']);
  const ref = {fact_type: 'light.level', where: {scope: 'room', room_id: 'living'},
    previous_cycle: true};
  const refs = referenceChoices({reference: 'state_producer', choices: [], choice_values: []},
    ref, items, edits);
  assert.ok(Array.isArray(refs.values));
  assert.equal(refs.choices.length, 3);
  assert.equal(refs.selected, canonicalChoice(ref));
  assert.equal(referenceLabel({reference: 'state_producer', choice_values: []}, refs.selected,
    'inputs', items, edits, translate, 'en'),
  'light.level · Living room · choice.previous_cycle.true');
  assert.equal(locationLabel({scope: 'rooms', room_ids: ['living', 'study']},
    (kind, id) => id === 'living' ? 'Living room' : 'Study', translate, 'en'),
  'Living room and Study');
});

test('CA4-209/S4: ambient dark pending choices require below hysteresis at a legal Location', () => {
  const requirement = {fact_type: null, value_contract: {kind: 'boolean'},
    location_kinds: ['room', 'zone', 'casa'], fusion: {strategy_id: HYSTERESIS,
      parameters: {direction: 'below'}, input_slots: ['illuminance']}};
  const field = {reference: 'state_producer', choices: [], requirement};
  const where = {scope: 'room', room_id: 'kitchen'};
  const edits = [
    {operation: 'add', object_kind: 'sensor', payload: {fact_type: 'kitchen.lux', where}},
    {operation: 'add', object_kind: 'fusion_rule', payload: {produces: 'kitchen.dark', where,
      strategy: {kind: 'formula_strategy', formula_id: HYSTERESIS,
        configuration: {direction: 'below', source_unit: 'lx'}}}},
    {operation: 'add', object_kind: 'fusion_rule', payload: {produces: 'kitchen.bright', where,
      strategy: {kind: 'formula_strategy', formula_id: HYSTERESIS,
        configuration: {direction: 'above'}}}},
    {operation: 'add', object_kind: 'fusion_rule', payload: {produces: 'outside.dark',
      where: {scope: 'rooms', room_ids: ['kitchen']}, strategy: {kind: 'formula_strategy',
        formula_id: HYSTERESIS, configuration: {direction: 'below'}}}},
  ];
  assert.deepEqual(referenceChoices(field, '', {}, edits).choices, ['kitchen.dark']);
});

test('ONB-2b CA4-230/S7: pending producer removal and replacement change offered claims', () => {
  const oldWhere = {scope: 'room', room_id: 'studio'};
  const newWhere = {scope: 'room', room_id: 'cucina'};
  const items = {sensor: [{object_id: 'temperature', definition: {fact_type: 'room.temperature', where: oldWhere}}]};
  const field = {reference: 'state_producer', choices: ['room.temperature'],
    choice_values: [{'/fact_type': 'room.temperature', '/where': oldWhere,
      '/previous_cycle': false}]};
  assert.deepEqual(referenceChoices(field, null, items, [
    {operation: 'remove', object_kind: 'sensor', object_id: 'temperature'},
  ]).choices, []);
  const replaced = referenceChoices(field, null, items, [
    {operation: 'replace', object_kind: 'sensor', object_id: 'temperature',
      payload: {fact_type: 'room.temperature', where: newWhere}},
  ]);
  assert.equal(replaced.choices.length, 1);
  assert.deepEqual(replaced.values[0]['/where'], newWhere);
});
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};

const descriptor = {
  reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
  label_key: 'reaction_descriptor.routine.actuation_bundle.label',
  permitted_direct_envelope: {axes: [], supported_cells: [{axis_values: [], support: null,
    calibrated: null}]}, legal_action_intents: ['light_state'],
  delay_timer_paths: {room_vacancy_return_delay: ['elapsed_if_requalified']},
};

test('all approved lab kinds have complete form starters and correct owners', () => {
  const kinds = [...new Set(Object.values(formKinds).flat())];
  assert.deepEqual(kinds, ['room', 'zone', 'opening', 'sensor', 'actuator', 'fusion_rule', 'actuator_defaults', 'person',
    'reaction', 'guard_profile', 'recipient']);
  for (const kind of kinds) {
    const payload = newPayload(kind, descriptor);
    if (kind === 'room') assert.equal(payload, null);
    // Opening forms start only from the backend schema (NAV-5); there is no local starter.
    if (kind === 'opening' || kind === 'room') assert.equal(payload, null);
    else assert.ok(payload && typeof payload === 'object', kind);
    assert.equal(ownerLayer(kind), kind === 'recipient' ? 'layer6'
      : ['guard_profile', 'reaction'].includes(kind) ? 'layer5' : 'layer2');
  }
  assert.equal(newPayload('reaction'), null);
  assert.deepEqual(setPayloadField(newPayload('zone'), '/room_ids/0', 'living').room_ids, ['living']);
  assert.deepEqual(newPayload('sensor').where,
    {scope: 'room', room_id: '', zone_id: null, room_ids: null});
});

test('schema defaults recursively seed payload and list items', () => {
  const fields = [
    {field_path: '/location', widget: 'object', default: null, item_fields: [
      {field_path: '/scope', widget: 'choice', default: 'room'},
      {field_path: '/room_id', widget: 'text', default: null, required_decision: true},
    ]},
    {field_path: '/channels', widget: 'list', default: [], item_fields: [
      {field_path: '/channel', widget: 'choice', default: 'light'},
      {field_path: '/enabled', widget: 'boolean', default: false},
    ]},
    {field_path: '/mapping', widget: 'map', default: null},
    {field_path: '/display_name', widget: 'text', default: null},
    {field_path: '/bounds', widget: 'list', length: 2, default: [], item_fields: [
      {field_path: '', widget: 'number', default: null},
    ]},
  ];
  const payload = payloadFromSchema({object_kind: 'sample', fields});
  assert.deepEqual(payload, {location: {scope: 'room', room_id: ''}, channels: [], mapping: {}, display_name: null,
    bounds: [null, null]});
  assert.deepEqual(defaultListItem(fields[1].item_fields), {channel: 'light', enabled: false});
});

test('schema variants match object discriminators and scalar JSON types', () => {
  const field = {variants: [
    {variant: 'null', match: {}, widget: 'text'},
    {variant: 'mapping_interpretation', match: {kind: 'mapping_interpretation'}, widget: 'object'},
    {variant: 'number', match: {}, widget: 'number'},
  ]};
  assert.equal(schemaVariantFor(field, null).variant, 'null');
  assert.equal(schemaVariantFor(field, {kind: 'mapping_interpretation'}).variant, 'mapping_interpretation');
  assert.equal(schemaVariantFor(field, 3).variant, 'number');
  assert.equal(schemaVariantFor(field, 'unknown'), null);
  assert.deepEqual(setPayloadField({values: {'a/b~c': 1}}, '/values/a~1b~0c', 2),
    {values: {'a/b~c': 2}});
});

test('CA4-209/S16: guard binding variants match nested capability pointers', () => {
  const field = {variants: [
    {variant: 'ambient_dark', match: {'/capability/capability_id': 'ambient_dark'}, widget: 'object'},
    {variant: 'occupancy', match: {'/capability/capability_id': 'occupancy'}, widget: 'object'},
  ]};
  const guard = newPayload('guard_profile');
  assert.equal(schemaVariantFor(field, guard.bindings[0]).variant, 'occupancy');
  assert.equal(schemaVariantFor(field, addAmbientDark(guard).bindings[0]).variant, 'ambient_dark');
});

test('every form starter field has a label in both locales', () => {
  const keys = new Set();
  const walk = value => {
    if (Array.isArray(value)) value.forEach(walk);
    else if (value && typeof value === 'object') {
      for (const [key, item] of Object.entries(value)) { keys.add(key); walk(item); }
    }
  };
  for (const kind of Object.values(formKinds).flat()) {
    for (const variant of [null, ...(formVariants[kind] || [])]) {
      const payload = newPayload(kind, descriptor, variant);
      walk(payload);
      if (kind === 'guard_profile') walk(addAmbientDark(payload));
    }
  }
  for (const key of keys) {
    assert.ok(en[`field.${key}`], `en field.${key}`);
    assert.ok(it[`field.${key}`], `it field.${key}`);
  }
});

test('Reaction form uses the backend descriptor without sharing its envelope', () => {
  const payload = newPayload('reaction', descriptor);
  assert.equal(payload.display_name, null);
  assert.equal(setPayloadField(payload, '/display_name', 'Lab entry lights').display_name,
    'Lab entry lights');
  assert.equal(payload.reaction_descriptor_id, descriptor.reaction_descriptor_id);
  assert.ok(en[descriptor.label_key] && it[descriptor.label_key]);
  assert.equal(payload.reaction_descriptor_version, descriptor.version);
  assert.equal(payload.canonical_descriptor_configuration.bundle[0].action_intent, descriptor.legal_action_intents[0]);
  assert.deepEqual(payload.canonical_descriptor_configuration.canonical_envelope, descriptor.permitted_direct_envelope);
  payload.canonical_descriptor_configuration.canonical_envelope.supported_cells[0].support = 1;
  assert.equal(descriptor.permitted_direct_envelope.supported_cells[0].support, null);
  payload.subject.room_id = 'living';
  assert.equal(payload.canonical_descriptor_configuration.trigger.where.room_id, '');
  assert.equal(setPayloadField(payload, '/subject/room_id', 'kitchen').canonical_descriptor_configuration.trigger.where.room_id,
    'kitchen');
});

test('session edit replaces the same object and sorts by owner, kind and id', () => {
  const room = {room_id: 'living', ha_area_id: 'living', display_name: null, floor: 0,
    enclosure: 'interior'};
  assert.equal(objectIdFor('room', room), 'living');
  assert.equal(objectIdFor('reaction', {reaction_id: 'lights'}), 'lights');
  const first = makeEdit('room', 'living', room);
  const reaction = makeEdit('reaction', 'lights', newPayload('reaction', descriptor));
  const revised = makeEdit('room', 'living', {...room, display_name: 'Living room'});
  const edits = putEdit(putEdit(putEdit([], reaction), first), revised);
  assert.deepEqual(edits, [revised, reaction]);
  assert.deepEqual(changeSet(null, edits), {base_composed_generation_id: null, edits});
  assert.equal(revised.operation, 'add');
});

test('saved Reaction rename uses its exact definition fingerprint and only name metadata', () => {
  const current = {object_id: 'lab_entry_on', fingerprint: 'current-fingerprint',
    definition: {display_name: null, group_label: 'Kitchen', configuration_generation_id: 'generation-1'}};
  const edit = reactionRenameEdit(current, 'Lab entry lights');
  assert.deepEqual(edit, {owner_layer: 'layer5', object_kind: 'reaction',
    object_id: 'lab_entry_on', operation: 'rename',
    expected_fingerprint: 'current-fingerprint', payload: {display_name: 'Lab entry lights', group_label: 'Kitchen'}});
  assert.equal(edit.payload.configuration_generation_id, undefined);
  assert.deepEqual(reactionRenameEdit(current, '').payload, {display_name: null, group_label: 'Kitchen'});
});

test('Layer-2 saved definitions round trip exact direct dataclass JSON', () => {
  const definition = {sensor_id: 'motion', binding: {kind: 'state_read_binding',
    entity_id: 'binary_sensor.motion', source: 'state'}, where: {scope: 'casa',
    room_id: null, zone_id: null, room_ids: null}, fact_type: 'occupancy.motion',
    interpretation: {kind: 'mapping_interpretation', mapping: {off: false, on: true},
      default: {kind: 'no_default'}}, device_id: null, related_opening_id: null,
    unit: null, unit_contract: null, max_source_age: null, numeric_bounds: null,
    expected_device_class: null, expected_state_class: null, reliability: 1,
    physical_evidence_admission: 'immediate', physical_evidence_vacancy: 'required',
    recovery_observation: 'observed',
    correlation_group: 'pir', display_name: null};
  assert.deepEqual(savedPayload('sensor', definition), definition);
  const wrapped = {$type: 'staged', $fields: {room_ids: {$set: ['a', 'b']}}};
  assert.deepEqual(savedPayload('room', wrapped), {room_ids: ['a', 'b']});
  assert.deepEqual(newPayload('actuator').hold_duration, {seconds: 1800});
  assert.deepEqual(newPayload('fusion_rule').strategy, {kind: 'formula_strategy', formula_id: PHYSICAL_EVIDENCE,
    configuration: {bindings: [{input_index: 0, role: 'primary', true_weight: 1, false_weight: 1,
      required_for_false: true}], true_threshold: 1, false_threshold: 1}});
  assert.equal(newPayload('fusion_rule').inputs[0].previous_cycle, false);
});

test('saved Layer-5 objects use only editable configuration', () => {
  const guard = newPayload('guard_profile');
  guard.guard_profile_id = 'guard';
  assert.deepEqual(savedPayload('guard_profile', guard), guard);
  const config = newPayload('reaction', descriptor);
  config.reaction_id = 'reaction';
  config.display_name = 'Old';
  config.canonical_descriptor_configuration.timing_path_id = 'room_vacancy_return_delay';
  config.canonical_descriptor_configuration.minimum_delay_seconds = 60;
  config.canonical_descriptor_configuration.seed_delay_seconds = 60;
  assert.deepEqual(savedPayload('reaction', config), config);
});

test('unwrapped saved definition retains fields omitted by the edit form', () => {
  const definition = {$fields: {
    binding: {$fields: {source: 'weather', entity_id: 'sensor.weather'}},
    inputs: [{$fields: {previous_cycle: false, value: null}}],
    empty: [], optional: null,
  }};
  assert.deepEqual(unwrap(definition), {
    binding: {source: 'weather', entity_id: 'sensor.weather'},
    inputs: [{previous_cycle: false, value: null}], empty: [], optional: null,
  });
});

test('object queries establish one change-set base, including first start', () => {
  assert.equal(commonGeneration([{composed_generation_id: null},
    {composed_generation_id: null}]), null);
  assert.equal(commonGeneration([{composed_generation_id: 'g1'},
    {composed_generation_id: 'g1'}]), 'g1');
  assert.throws(() => commonGeneration([{composed_generation_id: 'g1'},
    {composed_generation_id: 'g2'}]));
  assert.throws(() => commonGeneration([]));
});

test('typed staging errors attach only to their exact payload pointer', () => {
  const own = {kind: 'reaction', id: 'evening'};
  const errors = [
    {field_path: null, code: 'conflict'},
    {field_path: '/bundle/0/actuator_id', code: 'unknown_reference'},
  ].map(error => ({object_kind: 'reaction', object_id: 'evening', ...error}));
  assert.deepEqual(fieldErrors(errors, null, own), [errors[0]]);
  assert.deepEqual(fieldErrors(errors, '/bundle/0/actuator_id', own), [errors[1]]);
  assert.deepEqual(fieldErrors(errors, '/bundle', own), []);
});

test('Casa location is encoded with a null Room and remains reversible', () => {
  const sensor = newPayload('sensor');
  sensor.where.room_id = 'living';
  const casa = setPayloadField(sensor, '/where/scope', 'casa');
  assert.deepEqual(casa.where, {scope: 'casa', room_id: null, zone_id: null, room_ids: null});
  assert.equal(sensor.where.room_id, 'living');
  assert.deepEqual(setPayloadField(casa, '/where/scope', 'room').where,
    {scope: 'room', room_id: '', zone_id: null, room_ids: null});
});

test('Actuator Window seconds stay numeric after clearing and re-entering', () => {
  const actuator = newPayload('actuator');
  const cleared = setPayloadField(actuator, '/hold_duration/seconds', '');
  assert.equal(cleared.hold_duration.seconds, null);
  const reentered = setPayloadField(cleared, '/hold_duration/seconds', '75');
  assert.equal(reentered.hold_duration.seconds, 75);
  assert.equal(typeof reentered.hold_duration.seconds, 'number');
});

test('cleared numeric fields regain numbers across formula and ordinary forms', () => {
  const cases = [
    [newPayload('fusion_rule', null, 'hysteresis'), '/strategy/configuration/entry_threshold', 180],
    [newPayload('fusion_rule', null, 'hysteresis'), '/strategy/configuration/exit_threshold', 180],
    [newPayload('sensor'), '/reliability', 0.8],
  ];
  for (const [payload, path, expected] of cases) {
    const cleared = setPayloadField(payload, path, '');
    const entered = setPayloadField(cleared, path, String(expected));
    const value = path.slice(1).split('/').reduce((item, part) => item[part], entered);
    assert.equal(value, expected, path);
    assert.equal(typeof value, 'number', path);
  }
});

test('delayed Reaction exposes its required fields only when a descriptor timing path is selected', () => {
  const reaction = newPayload('reaction', descriptor);
  const base = '/canonical_descriptor_configuration';
  const delayed = setPayloadField(reaction, `${base}/timing_path_id`, 'room_vacancy_return_delay');
  assert.deepEqual([delayed.canonical_descriptor_configuration.minimum_delay_seconds,
    delayed.canonical_descriptor_configuration.seed_delay_seconds], [null, null]);
  assert.deepEqual([delayed.canonical_descriptor_configuration.trigger.from_value,
    delayed.canonical_descriptor_configuration.trigger.to_value], ['present', 'absent']);
  const configured = setPayloadField(delayed, `${base}/minimum_delay_seconds`, '60');
  assert.equal(configured.canonical_descriptor_configuration.minimum_delay_seconds, 60);
  assert.equal(reaction.canonical_descriptor_configuration.minimum_delay_seconds, undefined);
  const immediate = setPayloadField(configured, `${base}/timing_path_id`, '');
  assert.equal(immediate.canonical_descriptor_configuration.timing_path_id, null);
  assert.equal(immediate.canonical_descriptor_configuration.minimum_delay_seconds, undefined);
  assert.equal(immediate.canonical_descriptor_configuration.seed_delay_seconds, undefined);
});

test('errors without a rendered field go to the form top instead of being dropped', () => {
  const payload = newPayload('reaction', descriptor);
  const own = {kind: 'reaction', id: 'evening'};
  const errors = [
    {field_path: null, code: 'duplicate'},
    {field_path: '/canonical_descriptor_configuration/bundle/0/actuator_id', code: 'unknown_reference'},
    {field_path: '/canonical_descriptor_configuration/bundle/0', code: 'invalid_value'},
    {field_path: '/canonical_descriptor_configuration/minimum_delay_seconds', code: 'required'},
    {field_path: '/canonical_descriptor_configuration/canonical_envelope/axes', code: 'invalid_value'},
    {field_path: '/canonical_descriptor_configuration/canonical_envelope', code: 'invalid_value'},
  ].map(error => ({object_kind: 'reaction', object_id: 'evening', ...error}));
  assert.deepEqual(topErrors(errors, payload, own), [errors[0], errors[3], errors[4]]);
});

test('an error of another object goes to the form top, never beside a field (Layer 8 §6.3)', () => {
  const own = {kind: 'sensor', id: 'lab_motion'};
  const fusion = {object_kind: 'fusion_rule', object_id: 'lab_room_physical',
    field_path: '/inputs/0/fact_type', code: 'unknown_reference', params: {reference_kind: 'state_producer'}};
  const sameIdOtherKind = {...fusion, object_kind: 'room', object_id: 'lab_motion', field_path: '/sensor_id'};
  const mine = {...fusion, object_kind: 'sensor', object_id: 'lab_motion', field_path: '/sensor_id'};
  const payload = {sensor_id: 'lab_motion', inputs: [{fact_type: 'x'}]};
  assert.equal(foreignError(fusion, own), true);
  assert.equal(foreignError(sameIdOtherKind, own), true);
  assert.equal(foreignError(mine, own), false);
  assert.deepEqual(fieldErrors([fusion, sameIdOtherKind, mine], '/sensor_id', own), [mine]);
  assert.deepEqual(fieldErrors([fusion], '/inputs/0/fact_type', own), []);
  assert.deepEqual(topErrors([fusion, sameIdOtherKind, mine], payload, own), [fusion, sameIdOtherKind]);
  assert.deepEqual(topErrors([fusion], {}, own), [fusion]);
});

test('rendered pointers cover nested objects and array items, not the opaque envelope', () => {
  const pointers = renderedPointers(newPayload('fusion_rule'));
  for (const path of ['/fusion_id', '/inputs', '/inputs/0', '/inputs/0/where/room_id',
    '/strategy/kind', '/stability']) {
    assert.ok(pointers.has(path), path);
  }
  assert.ok(!renderedPointers(newPayload('reaction', descriptor)).has('/canonical_envelope/axes'));
  assert.ok(pointers.has('/produces'));
});

test('Layer-2 unions switch between spec tagged dataclass JSON variants', () => {
  const sensor = newPayload('sensor');
  const numeric = setPayloadField(sensor, '/interpretation/kind', 'numeric_interpretation');
  assert.deepEqual(numeric.interpretation, {kind: 'numeric_interpretation'});
  const binding = setPayloadField(sensor, '/binding/kind', 'attribute_read_binding');
  assert.deepEqual(binding.binding, {kind: 'attribute_read_binding', entity_id: '', attribute: '', source: 'attribute'});
  const fusion = newPayload('fusion_rule');
  const formula = setPayloadField(fusion, '/strategy/kind', 'formula_strategy');
  assert.equal(formula.strategy.kind, 'formula_strategy');
  assert.deepEqual(setPayloadField(fusion, '/stability/kind', 'window').stability,
    {kind: 'window', seconds: 1});
  assert.deepEqual(setPayloadField(sensor, '/interpretation/default', 'boolean_default').interpretation.default,
    false);
  assert.deepEqual(setPayloadField(sensor, '/interpretation/default', 'string_default').interpretation.default,
    '');
  assert.deepEqual(setPayloadField(sensor, '/interpretation/default', 'no_default').interpretation.default,
    {kind: 'no_default'});
  assert.equal(setPayloadField(setPayloadField(sensor, '/interpretation/default', 'boolean_default'),
    '/interpretation/default', 'true').interpretation.default, true);
  assert.equal(setPayloadField(setPayloadField(sensor, '/interpretation/default', 'string_default'),
    '/interpretation/default', 'unknown').interpretation.default, 'unknown');
  const numericStarter = newPayload('sensor', null, 'numeric');
  assert.deepEqual(numericStarter.interpretation, {kind: 'numeric_interpretation'});
  assert.equal(numericStarter.unit_contract.canonical_unit, 'lx');
  assert.equal(numericStarter.physical_evidence_admission, null);
  assert.equal(numericStarter.recovery_observation, 'none');
  assert.equal(numericStarter.correlation_group, null);
  const hysteresisStarter = newPayload('fusion_rule', null, 'hysteresis');
  assert.equal(hysteresisStarter.strategy.formula_id, HYSTERESIS);
  assert.deepEqual(hysteresisStarter.inputs, [
    {fact_type: '', where: {scope: 'room', room_id: '', zone_id: null, room_ids: null}, previous_cycle: false},
    {fact_type: 'occupancy.physical', where: {scope: 'room', room_id: '', zone_id: null, room_ids: null}, previous_cycle: true},
  ]);
  const guard = newPayload('guard_profile');
  guard.subject.room_id = 'kitchen';
  const added = addAmbientDark(guard);
  assert.deepEqual(added.bindings.map(binding => binding.capability.capability_id), ['ambient_dark', 'occupancy']);
  assert.deepEqual(added.bindings[0].canonical_binding.where, {scope: 'room', room_id: 'kitchen', zone_id: null, room_ids: null});
  assert.equal(guard.bindings.length, 1);
  assert.equal(addAmbientDark(added), added);
  const withoutOccupancy = structuredClone(guard);
  withoutOccupancy.bindings = [];
  const restored = addOccupancy(withoutOccupancy);
  assert.deepEqual(restored.bindings, guard.bindings);
  assert.equal(addOccupancy(restored), restored);
  assert.deepEqual(savedPayload('guard_profile', added).bindings, added.bindings);
});

test('clearing evidence policy text restores null', () => {
  const motion = newPayload('sensor');
  assert.equal(motion.physical_evidence_admission, 'immediate');
  assert.equal(motion.physical_evidence_vacancy, 'required');
  const grouped = setPayloadField(motion, '/correlation_group', 'cucina-pir');
  assert.equal(grouped.correlation_group, 'cucina-pir');
  assert.equal(setPayloadField(grouped, '/correlation_group', '').correlation_group, null);
  assert.equal(setPayloadField(motion, '/physical_evidence_admission', '')
    .physical_evidence_admission, null);
  assert.equal(setPayloadField(motion, '/physical_evidence_admission', 'corroborating')
    .physical_evidence_admission, 'corroborating');
  assert.equal(setPayloadField(motion, '/physical_evidence_vacancy', 'sufficient')
    .physical_evidence_vacancy, 'sufficient');
});

test('stability delays are sent as typed windows', () => {
  let fusion = setPayloadField(newPayload('fusion_rule'), '/stability/kind', 'stability');
  fusion = setPayloadField(fusion, '/stability/to_false', '1');
  assert.equal(fusion.stability.to_false, 1);
  const edit = makeEdit('fusion_rule', 'cucina_physical', fusion);
  assert.deepEqual(edit.payload.stability,
    {kind: 'stability', to_true: null, to_false: {seconds: 1}, unavailable_grace: null});
  assert.equal(fusion.stability.to_false, 1);
  const saved = {object_kind: 'fusion_rule', object_id: 'cucina_physical', fingerprint: 'f'};
  const kept = {...fusion, stability: {...fusion.stability, to_true: {seconds: 2}}};
  assert.deepEqual(savedEdit(saved, 'replace', kept).payload.stability.to_true, {seconds: 2});
  const window = setPayloadField(newPayload('fusion_rule'), '/stability/kind', 'window');
  assert.deepEqual(wirePayload('fusion_rule', window), window);
  assert.equal(savedEdit(saved, 'remove').payload, null);
});

test('only top-level identity fields are read-only', () => {
  for (const field of ['/guard_profile_id', '/reaction_id', '/reaction_descriptor_id',
    '/reaction_descriptor_version']) {
    assert.equal(isReadonlyField(field), false);
    assert.equal(isReadonlyField(field, 'reaction'), true);
  }
  assert.equal(isReadonlyField('/canonical_descriptor_configuration/guard_profile_id'), false);
  assert.equal(isReadonlyField('/display_name', 'reaction'), true);
  assert.equal(isReadonlyField('/display_name', 'sensor'), false);
  assert.equal(isReadonlyField('/display_name'), false);
  assert.equal(isReadonlyField('/stability', 'fusion_rule', ['/stability']), false);
  assert.equal(isReadonlyField('/stability/to_false/seconds', 'fusion_rule', ['/stability']), false);
  assert.equal(isReadonlyField('/strategy', 'fusion_rule', ['/stability']), true);
  assert.equal(isReadonlyField('/stability_extra', 'fusion_rule', ['/stability']), true);
  assert.equal(isReadonlyField('/display_name', 'sensor', null), false);
});

test('CA4-229: two goal light cards bind distinct members', () => {
  const descriptor = {...channelDescriptor, legal_action_intents: ['light_state']};
  const initial = {canonical_descriptor_configuration: {bundle: [
    {action_intent: 'light_state', actuator_id: '', controlled_channel: '', parameters: {}},
  ]}};
  const first = bindGoalNeedChannel(initial, descriptor,
    {...actuator('light_one', 'kitchen').definition, actuator_id: 'light_one'});
  const second = bindGoalNeedChannel(first, descriptor,
    {...actuator('light_two', 'kitchen').definition, actuator_id: 'light_two'});
  assert.deepEqual(second.canonical_descriptor_configuration.bundle.map(item => item.actuator_id),
    ['light_one', 'light_two']);
  assert.equal(first.canonical_descriptor_configuration.bundle[0].actuator_id, 'light_one');
});

test('CA4-209: pending producer match uses only the requirement fields', () => {
  const requirement = {fact_type: null, value_contract: {kind: 'numeric', canonical_unit: 'K'},
    location_kinds: ['room'], fusion: {strategy_id: 'numeric.difference.v1', parameters: {},
      input_slots: ['temperature']}};
  const where = {scope: 'room', room_id: 'living'};
  const difference = {produces: 'living.delta', where,
    strategy: {kind: 'formula_strategy', formula_id: 'numeric.difference.v1', configuration: {}}};
  assert.ok(pendingProducerMatches('fusion_rule', difference, requirement));
  assert.ok(!pendingProducerMatches('fusion_rule', {...difference,
    strategy: {...difference.strategy, formula_id: HYSTERESIS}}, requirement));
  assert.ok(!pendingProducerMatches('sensor', {fact_type: 'living.delta', where}, requirement));
});
