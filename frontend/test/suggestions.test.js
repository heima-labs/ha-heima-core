import test from 'node:test';
import assert from 'node:assert/strict';
import {actuatorBatchEdits, sensorBatchEdits, rederiveSuggestionId, requiredDecision, suggestionGroups, suggestionStaged,
  suggestionSection, suggestionPayload} from '../src/suggestions.js';
import {setPayloadField} from '../src/forms.js';
import {rebaseEdits} from '../src/change-set.js';

function actuator(sourceId, actuatorId, adapter, question = null) {
  return {key: {source: 'actuator_entity', source_id: sourceId}, object_kind: 'actuator',
    definition: {actuator_id: actuatorId, entity_id: sourceId, where: {room_id: 'living'},
      channels: [{channel_kind: 'light', actuation_adapter_id: adapter}], hold_duration: null},
    required_decisions: ['/where', ...(question ? ['/channels'] : [])], question,
    grouping_key: `living:${adapter}`, suggested_location: {room_id: 'living'}, room_id: 'living'};
}

test('ONB-2b CA4-229/S10/S11: shared Room derives distinct environmental and evidence ids', () => {
  const where = {scope: 'room', room_id: 'studio'};
  const environmental = ['temperature', 'relative_humidity'].map(slot => ({
    object_kind: 'sensor', template_id: `layer2.environmental.${slot}`,
    definition: {sensor_id: null, fact_type: null, where, binding: {entity_id: `sensor.${slot}`}},
  }));
  const motion = ['one', 'two'].map(id => ({object_kind: 'sensor',
    template_id: 'layer2.occupancy_evidence', definition: {
      sensor_id: null, fact_type: `occupancy.evidence.motion.placeholder`,
      correlation_group: 'sensor:placeholder', where, binding: {entity_id: `binary_sensor.${id}`}},
  }));
  const sections = [{kind: 'environmental', where, rows: environmental.map(suggestion => ({
    suggestion, payload: suggestion.definition}))},
  {kind: 'evidence', where, rows: motion.map(suggestion => ({suggestion,
    payload: {...suggestion.definition, physical_evidence_admission: 'immediate',
      physical_evidence_vacancy: 'required'}}))}];
  const templates = environmental.map(suggestion => ({template_id: suggestion.template_id,
    slot: suggestion.template_id.split('.').at(-1)}));
  const edits = sensorBatchEdits(sections, new Set(), templates);
  assert.deepEqual(edits.map(edit => edit.object_id), ['studio_temperature',
    'studio_relative_humidity', 'studio_motion', 'studio_motion_2']);
  assert.ok(edits.every(edit => edit.operation === 'add' && edit.payload.where.room_id === 'studio'));
  assert.equal(edits[3].payload.correlation_group, 'sensor:studio_motion_2');
  sections[0].where = {scope: 'room', room_id: 'cucina'};
  assert.deepEqual(sensorBatchEdits(sections, new Set(), templates).slice(0, 2).map(edit => edit.object_id),
    ['cucina_temperature', 'cucina_relative_humidity']);
});

test('CA4-197/S11: bulk actuators keep each suggested id and share Room, row and hold once', () => {
  const suggestions = ['light.one', 'light.two', 'light.three'].map((entity, index) =>
    actuator(entity, `living_light${index ? `_${index + 1}` : ''}`, 'ha_light_v1'));
  const groups = suggestionGroups(suggestions, 'devices');
  assert.equal(groups.length, 1);
  const where = {scope: 'room', room_id: 'living', zone_id: null, room_ids: null};
  const hold = {seconds: 900};
  const edits = actuatorBatchEdits(suggestions, {where, hold_duration: hold,
    channels: suggestions[0].definition.channels});
  assert.deepEqual(edits.map(edit => edit.object_id),
    ['living_light', 'living_light_2', 'living_light_3']);
  assert.ok(edits.every(edit => edit.operation === 'add' && edit.payload.where.room_id === 'living' &&
    edit.payload.hold_duration.seconds === 900));
});

test('CA4-197/S12: distinct actuator rows share their Room but retain grouping keys', () => {
  const light = actuator('light.ceiling', 'living_light', 'ha_light_v1');
  const switchItem = actuator('switch.lamp', 'living_light_2', 'ha_switch_v1', 'Does this switch control a light?');
  assert.equal(suggestionGroups([light, switchItem], 'devices').length, 1);
  assert.notEqual(light.grouping_key, switchItem.grouping_key);
});

test('CA4-197/S11: changed batch Room allocates ids around active and staged Actuators', () => {
  const suggestions = ['light.one', 'light.two', 'light.three'].map((entity, index) =>
    actuator(entity, `living_light${index ? `_${index + 1}` : ''}`, 'ha_light_v1'));
  const shared = {where: {scope: 'room', room_id: 'kitchen', zone_id: null, room_ids: null},
    hold_duration: null, channels: suggestions[0].definition.channels};
  assert.deepEqual(actuatorBatchEdits(suggestions, shared).map(edit => edit.object_id),
    ['kitchen_light', 'kitchen_light_2', 'kitchen_light_3']);
  assert.deepEqual(actuatorBatchEdits(suggestions, shared,
    new Set(['kitchen_light', 'kitchen_light_3'])).map(edit => edit.object_id),
  ['kitchen_light_2', 'kitchen_light_4', 'kitchen_light_5']);
});

test('CA4-211/S1-S2: one suggestion key appears in its Room and registered device groups', () => {
  const light = {...actuator('light.one', 'living_light', 'ha_light_v1'), device_id: 'shelly'};
  const sensor = {key: {source: 'discovery_entity', source_id: 'sensor.lux:state'},
    object_kind: 'sensor', device_id: 'shelly', suggested_location: {room_id: 'living'}, room_id: 'living',
    definition: {sensor_id: 'living_illuminance', device_id: 'shelly'}};
  const groups = suggestionGroups([light, sensor], 'devices', new Set(['shelly']));
  assert.deepEqual(groups.filter(group => group.items.includes(light)).map(group => group.key),
    ['room:living', 'device:shelly']);
  assert.deepEqual(groups.filter(group => group.items.includes(sensor)).map(group => group.key).sort(),
    ['device:shelly', 'room:living']);
  assert.equal(groups.find(group => group.key === 'device:shelly').items.length, 2);
  const moved = {...light.definition, actuator_id: 'kitchen_light', where: {room_id: 'kitchen'}};
  assert.equal(suggestionStaged(light, [{object_kind: 'actuator', object_id: 'kitchen_light',
    payload: moved}]), true);
});

test('changed single suggestion Room re-derives untouched id and Sensor fact type', () => {
  const light = actuator('light.one', 'living_light', 'ha_light_v1');
  const moved = {...light.definition, where: {room_id: 'kitchen'}};
  assert.equal(rederiveSuggestionId(light, moved, new Set(['kitchen_light'])).actuator_id,
    'kitchen_light_2');
  assert.equal(rederiveSuggestionId(light, {...moved, actuator_id: 'custom'}, new Set(), true).actuator_id,
    'custom');
  assert.equal(rederiveSuggestionId(light, {...moved, where: {room_id: 'living'}}, new Set()).actuator_id,
    'living_light');
  const occupancy = {object_kind: 'sensor', template_id: 'layer2.occupancy_evidence',
    definition: {sensor_id: 'living_motion', fact_type: 'occupancy.evidence.motion.living_motion',
      correlation_group: 'sensor:living_motion', where: {room_id: 'living'}}};
  assert.deepEqual(rederiveSuggestionId(occupancy, {...occupancy.definition,
    where: {room_id: 'kitchen'}}, new Set(['kitchen_motion'])),
  {...occupancy.definition, sensor_id: 'kitchen_motion_2',
    fact_type: 'occupancy.evidence.motion.kitchen_motion_2',
    correlation_group: 'sensor:kitchen_motion_2', where: {room_id: 'kitchen'}});
  const sensor = {object_kind: 'sensor', template_id: 'layer2.environmental.illuminance',
    definition: {sensor_id: null, fact_type: null, where: null}};
  assert.deepEqual(rederiveSuggestionId(sensor,
    {sensor_id: null, fact_type: null, where: {scope: 'room', room_id: 'kitchen'}}, new Set(),
    false, false, undefined, 'illuminance'),
  {sensor_id: 'kitchen_illuminance', fact_type: 'room_signal.illuminance.kitchen_illuminance',
    where: {scope: 'room', room_id: 'kitchen'}});
});

test('CA4-248/S2: attribute template slot derives casa ids', () => {
  const suggestion = {object_kind: 'sensor', template_id: 'layer2.attribute.weather.wind_speed',
    definition: {sensor_id: null, fact_type: null, where: null}};
  const result = rederiveSuggestionId(suggestion,
    {...suggestion.definition, where: {scope: 'casa', room_id: null}},
    new Set(), false, false, undefined, 'wind');
  assert.equal(result.sensor_id, 'outdoor_wind');
  assert.equal(result.fact_type, 'external.wind.outdoor_wind');
});

test('area Rooms form one selectable group, while Zones and People stay in their sections', () => {
  const rooms = ['kitchen', 'bedroom'].map(id => ({key: {source: 'ha_area', source_id: id},
    object_kind: 'room', definition: {room_id: id, floor: null, enclosure: null}}));
  const zone = {key: {source: 'ha_label', source_id: 'upstairs'}, object_kind: 'zone'};
  const person = {key: {source: 'person_user', source_id: 'p1'}, object_kind: 'person'};
  assert.deepEqual(suggestionGroups([...rooms, zone, person], 'house').map(group => group.key),
    ['rooms:areas', 'single:ha_label:upstairs']);
  assert.equal(suggestionGroups([person], 'people').length, 1);
  assert.equal(suggestionSection(person), 'people');
  assert.equal(suggestionSection(zone), 'house');
  const copy = suggestionPayload(rooms[0]);
  copy.floor = 2;
  assert.equal(rooms[0].definition.floor, null);
});

test('required source decisions mark both the field and its nested inputs', () => {
  assert.equal(requiredDecision(['/where', '/channels'], '/where/room_id'), true);
  assert.equal(requiredDecision(['/where', '/channels'], '/channels/0/channel_kind'), true);
  assert.equal(requiredDecision(['/where', '/channels'], '/hold_duration'), false);
});

test('a suggested hold duration enters the typed Window wire shape', () => {
  const payload = {hold_duration: null};
  assert.deepEqual(setPayloadField(payload, '/hold_duration', '900').hold_duration, {seconds: 900});
  assert.equal(setPayloadField(payload, '/hold_duration', '').hold_duration, null);
});

test('CA4-197/S16: a second admin sees a collision when rebase finds the accepted Actuator', () => {
  const [edit] = actuatorBatchEdits([actuator('light.one', 'living_light', 'ha_light_v1')],
    {where: {scope: 'room', room_id: 'living', zone_id: null, room_ids: null},
      hold_duration: null, channels: [{channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}]});
  const result = rebaseEdits([edit], {actuator: [{object_id: 'living_light', fingerprint: 'first-admin'}]});
  assert.equal(result.conflicts.length, 1);
  assert.equal(result.conflicts[0].edit.object_id, 'living_light');
});
