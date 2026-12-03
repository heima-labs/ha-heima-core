# ONB-1 mutation review

Decision logic: `goal_device_needs` and `core_translation_pairs`. The selected
mutmut run generated 282 mutants: 227 killed, 55 survived against the first
focused tests. After adding boundary tests, individual `MUTANT_UNDER_TEST`
checks killed 43 of those 55. Two survivors mutated a fallback for an obsolete
Reaction edit shape; that fallback was removed. Ten original mutants remain
equivalent under the current contracts:

- Seven change only `typing.cast` type arguments (runtime no-op):
  `derive_goal_device_needs` 28, 64, 71, 90, 101, 117, 125.
- `_channel_need` 20 weakens a source check while retaining the Actuator
  purpose-template match. Only `actuator_entity` suggestions carry that template.
- `_channel_need` 37 changes a `None` device-id branch into `devices.get(None)`;
  no snapshot device has id `None`.
- `_channel_need` 43 changes an absent HA-area branch into
  `rooms_by_area.get(None)`; only non-null HA area ids enter that mapping.

The focused tests exercise the wrong-Room and wrong-pair cases, eligible and
hidden switch templates, device-area fallback and entity-area precedence,
occupancy evidence and suggestion keys, descriptor order, pending Reaction
filtering, and vanished entities. No mutant changes a typed staging error.
