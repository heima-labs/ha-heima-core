# I7 home installation procedure

Status: draft for developer review. Running it requires explicit developer authorization
(`DEVELOPMENT_PLAN.md` §I7, `DEVELOPMENT_POLICY.md` "Deploy and live tests").

Decision basis: direct replacement of V2, no V2 data migrated (P-17, Layer 3 §2). The kitchen
V2 reactions `room_smart_lighting_assist` (low-lux entry on) and `room_vacancy_lighting_off`
(120 s on `light.cucina` and `light.cucina_finestra_cucina`) are recreated from the panel: one
entry bundle with an `ambient_dark` binding and two single-member vacancy-off Reactions
(Layer 5 §7.0.4). V3 Persons bind only existing HA users and Persons.

Values in `<angle brackets>` are home-specific. Fill them in before step 1.

## 0. Preconditions

| Item | Value |
|---|---|
| V3 commit to install | `c0e9e1cb` (or a later accepted commit) on `feat/v3-implementation` |
| Home host / HA config path | `<REMOTE_HOST>` / `<REMOTE_PROD_BASE>` (from the V2 `scripts/.env`) |
| HA container name | `<HA_CONTAINER>` |
| Home HA version | `<x>`; the lab runs 2026.6.3 (Python 3.14). Do not install on an older HA. |
| Kitchen motion entity(ies) | `<binary_sensor.…>` |
| Kitchen lux entity (unit `lx`) | `sensor.sensore_cucina_illuminance` |
| V2 lux threshold (dark / bright) | `<on_lx>` / `<off_lx>` |
| Kitchen lights | `light.cucina`, `light.cucina_finestra_cucina` |
| HA Persons and users of residents | `<person.…>` / `<user id>` per resident |

- [ ] `bash scripts/v3_gates.sh` passes at the commit to install.
- [ ] `git status --short custom_components/heima` is empty (rsync copies the working tree).
- [ ] The home HA can reach PyPI: the manifest requires `rfc8785==0.1.4`.
- [ ] Record the V2 kitchen configuration (entities, lux threshold, vacancy delay, any other
      active V2 reaction) from the V2 options flow or diagnostics. After step 2 it is gone.
- [ ] List dashboards, automations and scripts that reference V2 `heima` entities; they will
      become `unavailable`.

Known limits during I7 (not defects):

- `actuator.correction` is not recorded (D-I5-2); corrections in the I7 week are lost.
- Layer 3 collects history and episodes only; no proposals.
- The core Sun Sensors are not wired on the live path (AD evidence, S6): `ambient_dark` must use
  the `lx` Sensor.
- No `async_unload_entry` (CF): removing or reloading the entry needs an HA restart.

## 1. Backup (rollback point)

- [ ] HA: Settings → System → Backups → create a **full** backup. Download it off the host.
- [ ] Copy the V2 package: `rsync -a <REMOTE_HOST>:<REMOTE_PROD_BASE>/custom_components/heima/ ~/heima-v2-backup-<date>/`.

## 2. Remove V2

- [ ] Settings → Devices & services → Heima → Delete the config entry.
- [ ] Stop HA (clean stop): `ssh <REMOTE_HOST> docker stop <HA_CONTAINER>`.
- [ ] Confirm that no `heima_v3.sqlite3*` file exists in the config directory (fresh V3 database).
      Leave the V2 `.storage` files in place; V3 does not read them and they help a rollback.

## 3. Deploy V3

Both V2 and V3 use the domain `heima`; the V3 package replaces the V2 folder. From the V3
implementation worktree root, with the V2 script and its `.env`:

```bash
PROD_DEPLOY_SCRIPTS="" SCRIPT_DEPLOY_SHARED_LIBS="" \
  bash ../ha-heima-component/scripts/deploy_heima.sh --target prod --dry-run
```

- [ ] Check the dry-run list: only `custom_components/heima/` content, V2-only files deleted.
- [ ] Run the same command without `--dry-run`.
- [ ] Start HA: `ssh <REMOTE_HOST> docker start <HA_CONTAINER>`.
- [ ] Log: `rfc8785` installed, no `custom_components.heima` errors; `heima_v3.sqlite3` created.
- [ ] Settings → Devices & services → Add integration → **Heima V3** (one empty entry).
- [ ] The `/heima` panel opens; the health sensor is `ok` or `degraded` (no composition yet).

## 4. Configure from the panel (I6e flow)

Same flow as `testing/I6E_PANEL_CHECKLIST.md`: stage, preview, then **Applica modifiche**.
A browser reload or an HA restart loses staged edits, never applied ones. Values follow the
accepted lab definitions (I6e checklist, `tests/v3/live_ha/ad_ambient_dark_acceptance.py`).
"empty" means leave the field blank (null). If a form is rejected with a message at the top,
set `logger: logs: custom_components.heima: debug` and read the line
`Staging rejected <layer> <kind> <id> at <field>: <code> (<reason>)` in the HA log.

Open choice before 4.2: the casa occupancy source (all three Reactions require
`occupancy@casa=present`, L5 §3.2): (a) casa-scope physical Sensors outside the kitchen,
(b) only the core Person evidence with a positive confirmation dwell, (c) both.

### 4.1 House

| Field | `cucina` |
|---|---|
| Room ID | `cucina` |
| Name | `Cucina` |
| Floor / Enclosure | `<n>` / `interior` |
| HA area ID | `<area id>` or empty |

Preview and apply.

### 4.2 Devices

**Fact type rule for motion Sensors (Layer 2 §2.4).** An occupancy evidence fact type has
exactly four parts: `occupancy.evidence.<kind>.<Sensor ID>`.

- The last part must be **identical to the Sensor ID** of the same form. It identifies the
  reading, so two Sensors can never write the same evidence fact.
- `<kind>` is a free word for the kind of reading: `motion`, `mmwave`, `contact`, …
- The Sensor ID must not contain dots.

So `occupancy.evidence.motion.presenza_cucina` is valid **only** with Sensor ID
`presenza_cucina`. With Sensor ID `pir_cucina` it is rejected under **Tipo di fatto**
(`invalid_value`; debug log: "Physical evidence namespace must end in the stable Sensor id").
Choose the Sensor ID first, then copy it into the fact type.

Kitchen motion Sensor (button **Sensore**), one per physical kitchen detector:

| Field | Value |
|---|---|
| Sensor ID | `presenza_cucina` (any id without dots; it must match the fact type suffix) |
| HA reading | state read, `<binary_sensor.…>` of the kitchen detector, source `state` |
| Location | Room, `cucina` |
| Fact type | `occupancy.evidence.motion.presenza_cucina` |
| Interpretation | mapping `on=true`, `off=false`, no default |
| Device ID, opening, unit, unit contract, max age, numeric bounds, device/state class | empty |
| Reliability | `1` |
| Physical evidence admission | `immediate` |
| Recovery observation | `observed` |
| Correlation group | `cucina-pir` (same group only for entities of the same physical device) |

Casa motion Sensor, only for choice (a) or (c). It answers "is anyone in the house", so it
must be a **different physical detector and HA entity** from the kitchen one: one HA entity has
one owner Sensor (Layer 2, readable signal path), and a Room Sensor cannot feed the casa
Fusion. Use a detector in a passage room (entrance, hallway, living room):

| Field | Value |
|---|---|
| Sensor ID | `presenza_ingresso` (name it after the detector's place) |
| HA reading | state read, `<binary_sensor.…>` of that detector, source `state` |
| Location | **Casa** (no Room) |
| Fact type | `occupancy.evidence.motion.presenza_ingresso` |
| Interpretation, reliability, admission, recovery | as the kitchen Sensor |
| Correlation group | `ingresso-pir` (its own physical device) |

Several casa detectors: one Sensor each, each with its own Sensor ID and matching fact type.

Lux Sensor (button **Sensor numerico (lux)**):

| Field | Value |
|---|---|
| Sensor ID | `lux_cucina` |
| HA reading | state read, `sensor.sensore_cucina_illuminance`, source `state` |
| Location | Room, `cucina` |
| Fact type | `room_signal.illuminance` |
| Interpretation | numeric |
| Unit / unit contract | `lx` / `lx`, `lx`, `ha_state_metadata`, conversion empty (prefilled) |
| Expected device class / state class | `illuminance` / `measurement` |
| Reliability | `1` |
| Physical evidence admission, correlation group | empty |
| Recovery observation | `none` |

Actuators (button **Luce**), one per light:

| Field | `luce_cucina` | `luce_finestra_cucina` |
|---|---|---|
| HA entity | `light.cucina` | `light.cucina_finestra_cucina` |
| Location | Room, `cucina` | Room, `cucina` |
| Channel | `on_off`, light, `light_state_v1`, `ha_light_v1`, hold scope `channel` | same |
| Hold duration | `1800` s (default) | same |
| Power recovery policy | `never` | same |
| Other optional fields | empty | empty |

#### Fusion rules

Field names in bold are the panel captions.

**Fusion `cucina_physical` — "is someone in the kitchen?"** (button **Regola Fusion**)

| Field | Value | Meaning |
|---|---|---|
| ID Fusion | `cucina_physical` | |
| Ingressi → 1st | **Tipo di fatto** `occupancy.evidence.motion.presenza_cucina`, **Posizione** Room `cucina`, **Leggi il ciclo precedente** off | the kitchen PIR |
| Strategia → Formula | `physical_evidence.weighted_evidence` (prefilled) | |
| Associazioni → 1st | **Indice ingresso** `0`, **Ruolo** `primary`, **Peso vero** `1`, **Peso falso** `1`, **Necessario per falso** on | the PIR alone decides |
| Soglia vero / Soglia falso | `1` / `1` | |
| Tipo di fatto in uscita | `occupancy.physical` | |
| Posizione (output) | Room `cucina` | |
| Stabilità | **Tipo** `Stabilità`; **Ritardo verso vero** empty; **Ritardo verso falso** `1`; **Tolleranza indisponibilità** empty | occupied at once; empty after 1 s of PIR off |

With a second kitchen detector: add it to **Ingressi** (index `1`) and one more
**Associazione** with **Indice ingresso** `1` and the same values. Both must read off before
the kitchen is empty.

**Fusion `casa_physical` — "is someone in the house?"** (button **Regola Fusion**). The
inputs depend on the open choice in §4:

| Field | (a) casa motion Sensor `presenza_ingresso` | (b) residents' phones (one input per resident) |
|---|---|---|
| Ingressi | `occupancy.evidence.motion.presenza_ingresso`, Posizione **casa** | `occupancy.evidence.person.<ha_person_id>`, Posizione **casa** |
| Associazione per input | **Ruolo** `primary`, **Peso vero** `1`, **Peso falso** `1`, **Necessario per falso** on | **Ruolo** `supporting`, **Peso vero** `1`, **Peso falso** `1`, **Necessario per falso** on |
| Soglia vero / Soglia falso | `1` / `1` | `1` / number of residents |
| Tipo di fatto in uscita / Posizione | `occupancy.physical` / **casa** | same |
| Stabilità | **Ritardo verso vero** empty, **Ritardo verso falso** `<s>` | **Ritardo verso vero** `120` (required: phone evidence is `corroborating`, Layer 2 §2.4), **Ritardo verso falso** `<s>` |

For (c) put both kinds of inputs in the same Fusion with the bindings above; the motion input
makes casa `present` at once, the phones keep it `present` when nobody moves. The person
inputs are core-derived from §4.3: create the People first (§4.3), then this Fusion.
Not yet exercised in the lab: if the panel rejects a person input, read the debug log line.

**Fusion `cucina_dark` — "is the kitchen dark?"** (button **condizione a soglia (buio)**;
the inputs and formula are prefilled)

| Field | Value | Meaning |
|---|---|---|
| ID Fusion | `cucina_dark` | |
| Ingressi → 1st | `room_signal.illuminance`, Room `cucina`, **Leggi il ciclo precedente** off | the lux reading |
| Ingressi → 2nd | `room_signal.dark`, Room `cucina`, **Leggi il ciclo precedente** on | its own previous result |
| Formula | `numeric.hysteresis_condition.v1` | |
| Unità sorgente | `lx` | |
| Direzione | `below` | dark = lux low |
| Soglia di entrata | `<on_lx>` | becomes dark when lux ≤ this |
| Soglia di uscita | `<off_lx>`, greater than entry | stops being dark when lux ≥ this (lab: 20 / 40) |
| Tipo di fatto in uscita / Posizione | `room_signal.dark` / Room `cucina` | |
| Stabilità | empty | |

Preview all and apply.

### 4.3 People

For choice (b)/(c), do this before the `casa_physical` Fusion.
One Person per resident: HA Person ID `<person.…>`, HA user ID `<id>`, role `resident`.
Preview and apply.

### 4.4 Automations

Guard profiles:

| Field | `cucina_ingresso` | `cucina_vacanza` |
|---|---|---|
| Subject | Room `cucina` | Room `cucina` |
| `occupancy` binding | version `1`, fact type `occupancy`, scope `casa` | same |
| `ambient_dark` binding | version `1`, fact type `room_signal.dark`, room `cucina` | none |

Reactions (button **Aggiungi Gruppo di attuazioni di routine**; descriptor and version are
prefilled):

| Field | `cucina_ingresso_on` | `luce_cucina_vacanza_off` | `luce_finestra_vacanza_off` |
|---|---|---|---|
| Name | `Cucina ingresso` | `Cucina vacanza luce` | `Cucina vacanza finestra` |
| Subject | Room `cucina` | Room `cucina` | Room `cucina` |
| Trigger | `state_transition`, `occupancy`, `absent→present` | `present→absent` | `present→absent` |
| Actions | power on: `<lights V2 turned on>` | `luce_cucina` / `on_off`, power off | `luce_finestra_cucina` / `on_off`, power off |
| Guard profile | `cucina_ingresso` | `cucina_vacanza` | `cucina_vacanza` |
| Timing path | no delay | room vacancy return delay | room vacancy return delay |
| Min / initial / max delay | — | `120` / `120` / `120` s | `120` / `120` / `120` s |

Preview and apply.

### 4.5 Authority

Add the residents to consent authority, promote the three Reactions, sign in as a resident
and grant consent. All three must reach `automatic`.

- [ ] Claude reads the committed composition with `objects/list` / `objects/get` and compares
      every saved definition with this section (as in I6e §5). Record the generation and the
      verdict.

## 5. Smoke check (same day)

- [ ] Entering the kitchen in the dark turns on the expected lights once; in daylight, no action
      and a decision with `action_guard_active` / `["ambient_dark"]`.
- [ ] Leaving turns each light off only after room dwell plus 120 s; returning first cancels it.
- [ ] Changing a light by hand after a Heima command opens the channel hold; Heima does not
      overwrite it until the hold expires.
- [ ] One clean HA restart: no error; the open process interruption closes on the first cycle.

## 6. Acceptance week

Acceptance (`DEVELOPMENT_PLAN.md` §I7): one week without runtime errors; the kitchen behaves
as in V2 or better; facts and provenance verified with the audit script.

- Daily: HA log for `custom_components.heima` errors and health-sensor state; note any behavior
  that differs from V2.
- Audit copy (backup API, read-only source), at least mid-week and at the end:

  ```bash
  ssh <REMOTE_HOST> docker exec <HA_CONTAINER> python -c "import sqlite3; s=sqlite3.connect('file:/config/heima_v3.sqlite3?mode=ro',uri=True); d=sqlite3.connect('/config/heima_v3_audit_copy.sqlite3'); s.backup(d); d.close(); s.close()"
  scp <REMOTE_HOST>:<REMOTE_PROD_BASE>/heima_v3_audit_copy.sqlite3 /tmp/
  ssh <REMOTE_HOST> rm <REMOTE_PROD_BASE>/heima_v3_audit_copy.sqlite3
  PYTHONPATH=. .venv-v3/bin/python scripts/v3_audit_offline.py \
    --db /tmp/heima_v3_audit_copy.sqlite3 --from <install UTC> --to <now UTC> > audit_home.json
  ```

  Expected: `database_integrity: ok`, `anomalies` empty, `rejected_rows` 0, every chain
  `decision_link: matched`, one closed process interruption per restart. Bring the JSON to
  Claude for review.

## 7. Rollback

- [ ] Stop HA. Move `heima_v3.sqlite3*` aside (keep it for analysis).
- [ ] Restore the V2 package: `rsync -a --delete ~/heima-v2-backup-<date>/ <REMOTE_HOST>:<REMOTE_PROD_BASE>/custom_components/heima/`.
- [ ] Start HA and restore the V2 config entry from the full backup (Settings → System →
      Backups → restore), or restore the full backup directly.
