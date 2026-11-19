// Build a kitchen first-start change set exactly as the admin panel does:
// form starters plus setPayloadField per typed field. Used by test_panel_payload_contract.py.
import {newPayload, setPayloadField as set, addAmbientDark, makeEdit, changeSet, putEdit}
  from '../../../frontend/src/forms.js';
import {readFileSync} from 'node:fs';
const [descriptor] = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const casa = process.argv[3]; // 'motion' (casa PIR) | 'person' (core person evidence)
const fill = (p, fields) => Object.entries(fields).reduce((acc, [path, v]) => set(acc, path, v), p);
let edits = [];
const add = (kind, id, p) => { edits = putEdit(edits, makeEdit(kind, id, p)); };

add('room', 'cucina', fill(newPayload('room'), {'/room_id': 'cucina', '/display_name': 'Cucina', '/floor': '0'}));

const motion = (id, entity, scope, group) => {
  let p = fill(newPayload('sensor'), {'/sensor_id': id, '/binding/entity_id': entity,
    '/fact_type': `occupancy.evidence.motion.${id}`, '/correlation_group': group});
  if (scope === 'casa') p = set(p, '/where/scope', 'casa'); else p = set(p, '/where/room_id', 'cucina');
  return p;
};
add('sensor', 'pir_cucina', motion('pir_cucina', 'binary_sensor.cucina_motion', 'room', 'cucina-pir'));
if (casa === 'motion') add('sensor', 'pir_ingresso', motion('pir_ingresso', 'binary_sensor.ingresso_motion', 'casa', 'ingresso-pir'));

add('sensor', 'lux_cucina', fill(newPayload('sensor', null, 'numeric'), {'/sensor_id': 'lux_cucina',
  '/binding/entity_id': 'sensor.sensore_cucina_illuminance', '/where/room_id': 'cucina',
  '/fact_type': 'room_signal.illuminance', '/expected_device_class': 'illuminance',
  '/expected_state_class': 'measurement'}));

for (const [id, entity] of [['luce_cucina', 'light.cucina'], ['luce_finestra_cucina', 'light.cucina_finestra_cucina']]) {
  add('actuator', id, fill(newPayload('actuator'), {'/actuator_id': id, '/entity_id': entity, '/where/room_id': 'cucina'}));
}

let dark = fill(newPayload('fusion_rule', null, 'hysteresis'), {'/fusion_id': 'cucina_dark',
  '/inputs/0/fact_type': 'room_signal.illuminance', '/inputs/0/where/room_id': 'cucina',
  '/inputs/1/where/room_id': 'cucina', '/where/room_id': 'cucina',
  '/strategy/configuration/entry_threshold': '20', '/strategy/configuration/exit_threshold': '40'});
dark = set(dark, '/produces', 'room_signal.dark'); dark = set(dark, '/inputs/1/fact_type', 'room_signal.dark');
add('fusion_rule', 'cucina_dark', dark);

add('person', 'resident', fill(newPayload('person'), {'/ha_person_id': 'resident', '/ha_user_id': 'resident-user'}));

let entry = fill(newPayload('guard_profile'), {'/guard_profile_id': 'cucina_ingresso', '/subject/room_id': 'cucina'});
entry = addAmbientDark(entry);
entry = set(entry, '/bindings/0/canonical_binding/fact_type', 'room_signal.dark');
add('guard_profile', 'cucina_ingresso', entry);
add('guard_profile', 'cucina_vacanza', fill(newPayload('guard_profile'), {'/guard_profile_id': 'cucina_vacanza', '/subject/room_id': 'cucina'}));

const reaction = (id, name, fields) => fill(newPayload('reaction', descriptor), {'/reaction_id': id,
  '/display_name': name, '/subject/room_id': 'cucina', ...fields});
let on = reaction('cucina_ingresso_on', 'Cucina ingresso', {
  '/canonical_descriptor_configuration/bundle/0/actuator_id': 'luce_cucina',
  '/canonical_descriptor_configuration/guard_profile_id': 'cucina_ingresso'});
on.canonical_descriptor_configuration.bundle.push({...structuredClone(on.canonical_descriptor_configuration.bundle[0]), actuator_id: 'luce_finestra_cucina'});
add('reaction', 'cucina_ingresso_on', on);
for (const [id, actuator] of [['luce_cucina_vacanza_off', 'luce_cucina'], ['luce_finestra_vacanza_off', 'luce_finestra_cucina']]) {
  let off = reaction(id, `Vacanza ${actuator}`, {
    '/canonical_descriptor_configuration/bundle/0/actuator_id': actuator,
    '/canonical_descriptor_configuration/bundle/0/parameters/power': 'false',
    '/canonical_descriptor_configuration/guard_profile_id': 'cucina_vacanza',
    '/canonical_descriptor_configuration/timing_path_id': 'room_vacancy_return_delay'});
  off = fill(off, {'/canonical_descriptor_configuration/minimum_delay_seconds': '120',
    '/canonical_descriptor_configuration/seed_delay_seconds': '120',
    '/canonical_descriptor_configuration/maximum_delay_seconds': '120'});
  add('reaction', id, off);
}
console.log(JSON.stringify(changeSet(null, edits)));
