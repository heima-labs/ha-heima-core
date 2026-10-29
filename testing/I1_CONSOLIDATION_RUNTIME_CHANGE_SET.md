# I1 change-set staging relocation — 2026-10-29

The former HA-adapter `first_start_change_set.py` and `first_start_preview.py`
now live as one runtime path: `change_set_staging.py` decodes a change set and
stages its Layer-2 candidate; `change_set_preview.py` stages the complete
five-layer preview. The first-install null base remains the only supported
case, and add remains the only edit operation. The path can be extended in
place when a later phase consumes replace, remove or a non-null base.

The HA adapter now contributes `snapshot_registry_ha`: area names and the
referenced Sensor/Actuator state metadata. Validate, preview, apply and restart
all use this snapshot helper. The runtime modules import no HA objects. Preview
field diffs and the exact change-set digest are derived in the runtime path;
the websocket adapters still own authentication, command responses and the
durable apply call.

Behavioral verification: the 20 focused I1 tests passed unchanged in their
asserted outcomes; the full V3 suite passed, 4,498 tests with seed 3145. Ruff
check/format and mypy on 278 V3 sources passed. The isolated HA V3 lab
restarted successfully with the stored I1 manifest; its existing ingress probe
markers passed and no startup error was logged. Websocket commands were not
rerun in this refactor slice because the dedicated lab tokens had been revoked.
Mutmut is exempt under C-05: this moves the same staging behavior and adds no
new decision, safety or authority rule. Test-only-reachable modules: 115 → 115.
