# Heima v3 - Layer 8: Administration and Resident Surface

**Status:** Defined V3 administration contract, approved 2026-10-13. Not implemented.
**Open corrections:** none.

**Layer:** 8 of 8. Presents and edits what Layers 0–7 define: Layer 0's composed configuration
generation, configuration history, response ingress, committed-state observers and diagnostics;
Layer 1's places and topology; Layer 2's registries; Layer 3's learning definitions and findings;
Layer 4's semantic resolver definitions; Layer 5's Reactions, proposals, governance commands and
decision records; Layer 6's recipients, notification history and request answers; Layer 7's
extension catalog, instances and runtime state (CA4-131). It implements the
Layer-8 decisions L8-C1 to L8-C9 first recorded in `docs/v3_backlog.md` ("Layer 8 specification
decisions"); this spec now owns them. Upstream contracts introduced for it: CA4-78 (configuration
history), CA4-79 (decision record), CA4-80 (derived observer subscriptions), CA4-82 (owner changes
handed to Layer 8), CA4-83 (`Room` registry), CA4-84 (opening names), CA4-85 (Reaction names).

## 1. Purpose

Layer 8 is how people see and govern Heima. It must make the house's state, Heima's decisions and
their reasons clear to residents, and make every configuration, review and authority decision
complete, safe and explainable for administrators — through one surface, in the user's language,
without ever becoming a second source of truth.

## 2. Scope and boundaries

Layer 8 owns:

- the single Heima panel and its role-based content (§3, §4);
- the session change set, its preview and its application (§6);
- the history timeline and restore (§7);
- the "Why?" explanation views (§8);
- the house map and its presentation data (§9);
- the HA entities Heima publishes (§10);
- the guided first start (§11);
- the translation resources and glossary of user-facing text (§12).

Layer 8 does not own any configuration meaning, validation, authority rule, decision or fact. It
sends typed commands to the owning layer and renders typed results; it never writes another
layer's store, never evaluates a guard or a policy itself, and never runs in an evaluation cycle.

## 3. Core principles

- **One surface, one source of truth.** Every Heima configuration, review and diagnostic lives in
  one panel; the HA config flow only creates the integration (L8-C1). The panel shows what the
  owning layers hold; it keeps no parallel copy that could diverge.
- **Authority is enforced in the backend.** The UI hides what a role cannot use; every command is
  checked server-side against the authenticated HA user (§4). The one exception is device control
  from the house map, which is an ordinary HA service call under HA's own permissions (§9.8).
- **Every object shows its state and its reason.** Status is never shown without the "why" (§8).
- **Configuration changes are previewed and atomic.** No intermediate state invalidates a
  dependent (§6).
- **Nothing hard-coded for one language.** All user-facing text comes from translation resources
  (§12).
- **Never in the hot path.** Panel reads use the in-memory current index, committed-state
  observers or slow-path history queries; commands are slow-path operations. Nothing the panel does
  delays an evaluation cycle.

## 4. Roles and access

```python
PanelRole = Literal["administrator", "resident"]

@dataclass(frozen=True)
class PanelPrincipal:
    ha_user_id: str
    actor: UserActor                  # household_role and ha_admin (Layer 0 §5)
    roles: frozenset[PanelRole]
    person_id: str | None             # ha_person_id of the Layer-2 Person linked to this user
    recipient_id: str | None          # Layer 6 recipient of that Person
    consent_authority: bool           # that Person is in HouseholdConsentAuthority (Layer 5 §7.1.1)
```

The principal is resolved by the backend for every request from the HA-authenticated user, never
from client data:

- `administrator` — the HA user is an HA administrator;
- `resident` — the HA user is the stored `ha_user_id` of a Layer-2 `Person` classified `resident`
  (Layer 2 §2.8).

The two roles follow the two independent actor axes. One person may hold both roles; an
administrator may be a non-resident (an installer or property manager in a B2B deployment), and a
resident may not be an administrator. A guest, or a device account with no `Person` (a guest-room
tablet), that is not an HA administrator has no role; one that is an HA administrator holds only
`administrator` (Layer 0 §5), never `resident`. Being a Layer-6 recipient grants no role. The house map is open to every authenticated HA user, with or
without a role (CA4-113): HA already shows every entity state to every user, so the map reveals
little beyond the automations' short reasons. An HA user with neither role sees the Overview with
the map only, in public text (§4.1), without links to explanations, items to do or other sections.
The panel is registered once in the HA sidebar and visible to non-administrator users; content and
commands depend on the roles. Every command declares the roles it accepts, and
the backend rejects any other caller before reaching the owning layer. Layer 5 and Layer 0 still
apply their own checks (for example consent authority, ingress verification).

### 4.1 Text registers and resident data (CA4-125)

The backend chooses one text register per viewer from the roles, never from client data:

| Register | Viewer | Rules |
|---|---|---|
| administrator | `administrator` | codes, identifiers and links |
| resident | `resident` | plain language without codes or identifiers |
| public | a guest or device account that is not an HA administrator, any user with no role, the map card | plain language without a person's identity, a resident's presence or times, or security posture (alarm, locks, presence simulation) |

An automation whose reason concerns security shows in public text only as "automation active", with
no reason. A viewer with both roles gets the administrator register.

**Resident data and non-resident administrators.** An administrator who is not a resident (an
installer or property manager, B2B) sees configuration, diagnostics and system health, but not the
household's personal data: household presence (map header and panel), the text of notifications
addressed to residents (history shows kind, audience and phase only) and residents' names (history
shows roles). An administrator who is also a resident sees everything. Like every restriction in
Heima this is presentational: Home Assistant itself gives administrators access to `person.*` and
history; Heima only does not surface them.

## 5. Navigation (L8-C3)

Sections are organized by the user's question, not by layer.

| Section | Role | Question | Content |
|---|---|---|---|
| Overview | both | What is happening and what must I do? | House map (§9), automations active or blocked with reason, items to do |
| House | admin | How is the house made? | Rooms (`enclosure`), openings (`other_side`), topology, zones and zone roles (Layer 1/2) |
| Devices | admin | What does Heima see and command? | Sensors with interpretations, Actuators, fusion rules and formulas (Layer 2) |
| Understanding | admin | How does Heima understand the situation? | Semantic resolver definitions: occupancy, presence, activity (Layer 4) |
| People | admin | Who lives here? | Persons: HA persons classified `resident` or `guest` and their HA user link (Layer 2 §2.8); consent authority (Layer 5 §7.1.1); calendar sources and keywords for guest stays and planned absences, default guest rooms (Layer 2 §2.9) |
| Automations | admin | What does Heima do, and why? | Reactions (state, decisions, history) and guard profiles, by Room; artifact adoption (Layer 5); proposals are reviewed only in the Overview's items to do, which Automations links with their count (CA4-245) |
| Learning | admin | What is it learning? | Learning definitions and family enablement, artifacts, findings, lifecycle stages (shadow, proposal eligibility, rollback, disable), live-signal promotion and adoption, Layer-2 serving adoption (Layer 3, CA4-222) |
| Extensions | admin | What does each extension add, and is it working? | Registered extensions; their instances (parameters, input slots, claims, analyzer bindings); runtime state, cost, produced facts and their consumers; missing requirements (Layer 7, §5.4) |
| Notifications | admin | Who receives what? | Recipients, house endpoints (device accounts such as the guest-room tablet), family options, each recipient's preferences, notification history, the warning when every recipient of an audience and family is `off` (Layer 6) |
| System | admin | Is Heima healthy? | Health, diagnostics, holds (read-only), recovery, history (§7), build and runtime info (§14.2) |
| To do | resident | What do I need to answer? | Consent requests, recovery confirmations, advisories with feedback, including requests delivered without buttons |
| Automations | resident | What do automations do for me? | Read-only state and decisions with reasons; own consents with revoke |
| Notifications | resident | What did Heima tell me? | Notifications addressed to the resident's audiences (Layer 6 records audiences, not per-person deliveries); "My preferences": language, level per family, own endpoints (Layer 6 §5.4) |

The resident Overview shows the house map and what Heima is doing, in plain language and without
technical identifiers. For residents and administrators it also shows the declared household context
(Layer 2 §2.9) with two actions: "Guests are staying" (optional end and guest rooms, default rooms
preselected) and "We are away until…" (end required), each ending at its end or with "End now".
They call `household/declare` and `household/end`; a guest or device account never sees them. Every configuration section shows the pending-changes line "Review changes (n)", which opens the change set page `/heima/changes` (§5.6 V5).

### 5.1 Panel addresses (CA4-106)

Every section and object has a stable address, so notifications, explanations and other objects
can link to exactly what they concern. The scheme is a public contract that other layers use
without calling Layer 8:

```text
/heima/<section>[/<type>[/<id>]][?at=<EvidenceInstant>]
```

| `section` | `type` → `id` |
|---|---|
| `overview` | none |
| `todo` | `request` → Layer 0 response-ingress `request_id` |
| `automations` | `reaction` → `reaction_id`; `proposal` → `proposal_id`; `guard_profile` → `guard_profile_id` (CA4-179); `goal` (no id): the goal flow (CA4-245) |
| `house` | `room` → `room_id`; `opening` → `opening_id`; `zone` → `zone_id`; `map` (no id) |
| `people` | `person` → `ha_person_id`; `consent_authority` (no id) |
| `devices` | `sensor` → `sensor_id`; `actuator` → `actuator_id`; `fusion_rule` → `fusion_id` |
| `understanding` | `resolver` → `resolver_id` |
| `learning` | `definition` → learning definition id |
| `extensions` | `extension` → `extension_id`; `instance` → extension `instance_id` |
| `notifications` | `item` → Layer 6 item tag |
| `system` | `history` → `composed_generation_id`; `health` (no id); `info` (no id, CA4-206) |
| `changes` | none: the session change set page (CA4-245) |

- Sections and types are closed English tokens, independent of the viewer's language. A `type`
  without `id` opens that list (for example `/heima/automations/proposal`).
- Ids are Heima's stable identities, percent-encoded; never a name or a Home Assistant `entity_id`,
  so an address carries no personal data and survives a rename. A `request_id` in an address grants
  nothing: answering still goes through the authenticated ingress (Layer 0 §5.1.3).
- `?at=` opens the object's "Why?" view at that instant (§8). Where it is meaningless it is ignored.
- **Goal flow address (CA4-245).** `/heima/automations/goal` takes two more query parameters:
  `room` (a `room_id`) and `step` (the step token: `goal`, a channel step's `action_intent`, a
  generated-producer step's produced `fact_type`, `settings`, `conditions` or `review`; §5.6 V3).
  With an open goal draft in the session (§5.6 V3 "Exit and reopen") the address shows that draft
  at the named step, or at its first step not done when the token names no step of it. Without one
  it opens the Goal step, with the Room preselected when `room` names an active Room. A nested
  level (§6.6 "Nested creation") has no address: its unsaved form cannot be restored, so it opens
  its step. A Reaction group page (§5.6 "Object pages") has no address either: a group has no id
  (Layer 5 §4.2, CA4-219) and its label is a name, so it opens from the Automations list and a
  reload returns to that list. `changes` and `goal` are administrator addresses; for any other role they open the
  Overview.
- `todo` opens the resident To do section; for an administrator it opens the Overview's items to do
  with that request selected.
- An address whose object no longer exists, or which the viewer's roles cannot see, opens its
  section with the same "This item is no longer available" notice in both cases, so it never
  reveals whether a hidden object exists. Authorization stays in the backend (§4); an unknown
  section or type opens the Overview.

### 5.2 Panel states (CA4-108)

The panel always says whether what it shows is live and whether Heima is working. The states come
from the connection itself, the health projection and the Layer 0 recovery state (§10.3); nothing
polls.

| Situation | Administrator | Resident |
|---|---|---|
| Backend unreachable (integration not loaded, HA restarting, websocket lost on load) | Full-page "Heima is not reachable"; retries on reconnection | Same |
| Live subscription interrupted while open | Last values stay, dimmed, with "updated at <time>"; resynchronized on reconnection | Same |
| `startup_recovery`, before the first committed cycle | Banner "Heima is starting"; map without live overlays | Same |
| No active configuration yet (first start not done; `session` `composed_generation_id` is `None`, CA4-178) | Empty Overview with "Start setup" (§11) | "Heima is not set up yet; ask an administrator" (no Person exists yet, so every non-administrator sees it, in the public register) |
| `power_recovery` or `degraded_recovery` | Banner naming the recovery kind (for `degraded_recovery`, also an open power episode when `FrozenRecoveryView` carries one, Layer 0 §7.1), the pending recovery confirmations and a link to System | "Heima is resuming after an interruption"; confirmations are already in To do |
| Health `degraded` | Banner listing the active degradation diagnostics in plain language (§14.3, CA4-240), linked to System → Health | No banner; affected objects already show as unavailable |
| Health `error` | Banner with the cause, linked to System | "Heima has a problem and may not act as expected" |
| Panel outdated: the `session` `panel_bundle_id` differs from the `panel_bundle_id` built into the loaded panel (CA4-206) | Banner "Heima was updated: reload the page" with a reload action | Same, in the public register |

At most one banner shows: the most severe, ordered error, unreachable states, panel outdated,
recovery, starting, degraded. The panel compares the two ids on every `session` result, so a page
left open across an update shows the banner after reconnection. `recovery_settling` and `normal` show none. Administrators are also notified of the
error state and its end by the Layer-6 `system.health` notification, which links to
`/heima/system/health` (CA4-109). Resident text is plain language without codes
or identifiers (§12). Every situation's full detail stays in System (§14). A user with no role
(§4) and the map card (§9.14) show the public text (§4.1).

### 5.3 Phones and accessibility (CA4-111)

The panel is fully usable from the HA companion app on a phone and with assistive technology. It
reuses HA's frontend components, themes and layout breakpoints wherever they exist.

- **Width.** Every section works from 360 CSS pixels wide without horizontal page scrolling; only
  wide tables and the map scroll inside their own frame. Below HA's narrow breakpoint the section
  navigation collapses into a menu, tables become card lists, forms use one column and the
  pending-changes bar stays fixed at the bottom.
- **Touch.** Interactive targets are at least 44×44 CSS pixels. Every function, the map editor
  included, works by touch.
- **History.** Every view is an address (§5.1), so the phone's back gesture returns to the previous
  view instead of leaving the panel.
- **Standard.** WCAG 2.2 level AA is the target:
  - the whole panel is operable by keyboard, with a visible focus and a logical order;
  - controls have accessible roles and names; live updates are announced politely and grouped, so a
    screen reader is not interrupted at every cycle;
  - color never carries information alone: occupancy, states and severities also have text, an icon
    or a pattern; contrast holds in light and dark HA themes;
  - text scales to 200% without loss of content or function;
  - animation stops under `prefers-reduced-motion`.
- **Direction.** Styles use logical properties (start/end), so a future right-to-left locale needs
  only its resource file (§12).
- **Map.** The house map has an equivalent list view (§9.12) and touch, keyboard and button
  navigation (§9.13).

### 5.4 Extensions section (CA4-131)

An extension is presented as one entity although its roles are staged in the Layer-2 and Layer-3
generations (Layer 7 §4). The section lists the registered extension types (`extensions/catalog`)
and, per instance: its parameters, input-slot bindings, claims and analyzer bindings; its runtime
state (`healthy | backing_off | faulted`, Layer 7 §8) with the last failure reason; its recent run
cost and the extension class's share (Layer 3 §5.3.1); each produced fact with its availability and
its consumers from the dependency index; and each unbound or unproduced input key as a requirement
suggestion (§6.5). Editing happens only here; Devices shows `ext.*` facts beside the Fusion rules and
other consumers that use them, Learning shows the analyzer bindings and their pending proposals, and
System shows extension health, all read-only and linked to this section.

Enabling an instance whose declared envelope exceeds the current slow-path memory budget shows a
warning (`extension_envelope_exceeds_capacity`, Layer 3 §5.3.1): it is accepted, but its runs are
rejected and its facts expire until capacity allows it. A `faulted` instance offers no restart and is never disabled automatically: it returns to `healthy`
after its first successful run (Layer 7 §8), and an administrator may disable or remove it with an
ordinary edit. Removing an instance previews its full impact (breaking consumers, proposals that
become not approvable, Layer 7 §9); there is no separate removal path. Residents, guests and device
accounts never see extensions as objects.

### 5.5 House avatar (CA4-189)

The panel header shows a small house avatar beside the health chip. It is presentation only: Layer 8
selects one image from facts that already exist and creates no claim, so it does not reintroduce the
retired composite `house_state` (Layer 4 §9). Its state is the first available entry of this fixed
precedence; an unavailable or absent fact passes to the next entry:

1. `vacation` — an active `household.planned_absence` (Layer 2 §2.9);
2. `away` — casa `presence` is `absent` (Layer 4);
3. `guest` — an active `household.guest_stay` (Layer 2 §2.9);
4. `home` — otherwise, including when no fact above is available.

No activity selects a state (CA4-249): `activity.sleeping`, `activity.working` and
`activity.relax` are room-scoped (Layer 4 §9.5–§9.7) and no casa activity or quiet/sleep claim
exists (Layer 4 §9). One room's activity is not the house's, and `quiet_hours.active` is a schedule,
not sleep (Layer 5 §3.2). An activity state returns only with a reviewed casa claim.

The season is the meteorological season of the local date in the HA time zone: March–May spring,
June–August summer, September–November autumn, December–February winter, shifted by six months when
the HA latitude is negative. No weather input and no other time window applies.

The avatar reveals household presence, planned absence and guest stay, so it follows the
resident-data rule of §4.1: a resident (or an administrator who is also a resident) sees the
selected state; a public viewer and a non-resident administrator always see the season's `home`
image. The backend `overview` result carries the selected `{state, season}` already filtered for the
viewer (§13); the panel never derives it from raw facts. It is recomputed from Layer 0 committed
state (§10.3), never polled.

Images are core assets of the panel bundle: one 256×256 WebP per season and state (16 images, no
`away_alarm` and no activity state); an animated variant plays only when `prefers-reduced-motion` is not set. Alt text is
the translated state and season in the core resources (§12), e.g. "Heima: away (winter)".
`away_alarm` is not an Initial-V3 state: `security.alarm_mode` is read only by Layer-5 policies
(Layer 2 §2.10); a later issue may revisit it (CA4-189 review, deferred topic).

### 5.6 Visual system (CA4-243)

- **V1 HA components.** Panel controls are Home Assistant's own frontend components (cards, buttons,
  text fields, selects, pickers, expansion panels), so Heima looks and behaves like the rest of HA.
  Every control has an accessible name: its field label (§5.3), also for HA pickers.
- **V2 Words of the house.** Section lists, cards and form headings name rooms, devices and
  automations by their glossary terms (§12). Engine objects and fields (Reaction descriptor and
  version, guard profile, relation profile, Location ids, channel contracts, adapters) appear only in
  the closed Advanced section (§6.6) or in System. Each Reaction descriptor label (§12) is written as
  what the automation does for the house, not as its descriptor id. In the goal flow the form
  heading already names the goal; the descriptor label is not repeated under it when it equals the
  goal label.
- **V3 Goal flow as steps.** The goal flow (§6.5) is a full page at its own address (§5.1, CA4-245):
  the step list on the left, the current step on the right, a bar with a link back to Automations,
  the goal heading and "Exit". Its steps, in order (CA4-245):
  - **Goal.** The place (the Rooms with an offered goal, §6.5 "Goal list", then "Whole house" and
    the Zones) and, for a Room, its offered goals, each stating in house words the devices it needs
    (from `goals/list`). "Other automations" lists every other descriptor of
    `reactions/descriptors` for that place (§6.5 "Other automations").
  - **Needs.** One step per channel need intent and one per generated-producer need, as below; for an
    other automation, one `settings` step with the Reaction form's fields.
  - **Conditions.** The guard profile step (§6.5 "Goal guard profile"), after the need steps or the
    `settings` step (amended 2026-12-14).
  - **Review.** One row per step in house words, each with "Change", which opens that step; the
    names; the closed Advanced section; the notice that the automations start in trial
    (`notification_only`, Layer 5 §4.2) and that nothing changes before Apply. Its primary action is
    "Add to changes", which closes the flow and opens the change set page `/heima/changes` (V5);
    in the first start it returns to the goals step (§11). Review never shows a member channel
    field: a member is chosen only in its channel step.

  Each step has one primary action; a met need shows as done. Nested forms follow §6.6
  "Nested creation" (CA4-242): a nested level shows as a sub-item of its step in the step list and
  in a "where you are" trail above the form (goal, step, nested levels). Steps of a channel need
  (CA4-244):
  - **One step per intent.** `goals/list` returns one channel need per member (§13); the flow shows
    one step per member `action_intent`: the members with the same intent form one step.
  - **Counter.** The flow shows "Step k of n", n being the Goal step, the need steps, Conditions and
    Review (CA4-245); a met step counts.
  - **Start.** The flow opens at the first step that is not done (Review when every step is done),
    so a step bound at once (one choice) is not shown before the administrator goes Back to it.
  - **Step name.** A channel need step is named by the `channel_kind` label of the channels the
    translation table pairs with its intent (`choice.channel_kind.<kind>`, §6.6 "Labels"); several
    kinds are joined by the viewer's locale disjunction; equal kinds appear once. The intent label
    is not the step name.
  - **Choices.** A choice is one Actuator channel pair of the member's channel field (§6.6, filtered
    by the Reaction's subject and the member's `action_intent`), active or pending `add`, labeled as
    that field labels its values: the Actuator's effective name (Layer 2 §2.7) and, when the Actuator
    has more than one channel, the channel's `controlled_channel`. Counting is by pair, not by Actuator.
  - **Met with one choice.** When the step's members are empty and exactly one choice exists, the
    panel binds it to the member at once, as the nested-creation return does (§6.6). A step with
    bound members shows "<step name>: <their Actuator names, joined by the locale conjunction>" and a
    "Change" action.
  - **Met with several choices.** When the step's members are empty, the step lists the choices as
    checkboxes. The step heading asks "Which <step name>?"; each checkbox is labeled by its choice
    (its accessible name, V1), so the step name is shown once in the step body. The primary action
    binds the checked pairs: "Use this <step name>" with one checked, "Use selection (<n>)" with more;
    it is disabled with none checked. The first checked pair binds the step's member; each further
    pair adds a member with the same `action_intent` and the same `parameters`, in choice order. A
    choice that would make the bundle exceed `max_actuation_members` (§13) cannot be checked. The
    primary action then moves to the next step at once; there is no confirmation view in between.
    With two or more members the group choice of §6.1 applies; it appears in the step, below the
    checked choices, before the primary action (CA4-245).
  - **Change.** It lists the same checkboxes with the step's bound pairs checked; the primary action
    makes the step's members the checked pairs: an unchecked member is removed (the step keeps at
    least one), a newly checked pair is added as above, and the flow moves to the next step.
  - **Done marker.** A channel step reads as done in the step list only when at least one of its
    members is bound; a need met by the Room's Actuators while the members are empty is not done. A
    generated-producer step reads as done when its need is met.
  - **Generated-producer step (CA4-252).** The step lists the need's suggestions (§6.5 "Goal device
    needs") as checkboxes, each labeled by its card title; a suggestion that §6.5 "Multiple
    selection" never selects together with others (`device_sibling`) keeps its own accept action.
    The primary action, "Use this <step name>" with one checked and "Use selection (<n>)" with more,
    is disabled with none checked and opens the §6.5 "Multiple selection" Sensor form for the
    checked suggestions (one row per entity, the Room given once) as a nested level; its "Add to the
    automation" returns to the step after it ("Nested return" below). "Create from an HA entity"
    is a secondary action beside it. When the need is met, the step names the Sensors, active or
    pending `add`, that meet it at the Room; its primary action moves to the next step, and a
    secondary "Add another sensor" lists the remaining suggestions as checkboxes with "Create from
    an HA entity", as above. A staged Sensor is removed on the change set page (V5), not in the
    step.
  - **Member already set.** A member the administrator has set is never rebound automatically; the
    step shows it as bound.
  - **Unmet.** With no choice, the step offers the need's suggestions or "Create from an HA entity"
    (§6.5, §6.6 "Nested creation").
  - **Back.** Every step after the first, Review included, has a secondary "Back" action to the
    previous step, beside its one primary action; nothing is discarded. The step list stays
    selectable.
  - **Nested return.** "Add to the automation" in a nested form opened from a step returns to the
    step after it; "Back to the automation" returns to that same step.

  - **Exit and reopen (CA4-245).** At most one goal draft is open in the session. "Exit" leaves the
    flow and discards nothing: the draft stays with the session change set, and the edits it staged
    stay in its group on the change set page (V5). "New goal" with an open draft asks to reopen it or
    to discard it; discarding it is the "Discard" of its group on the change set page (V5): it removes
    the edits the draft staged except those another group still needs, which it names. Choosing another
    place or goal in the Goal step of an open draft asks first, as "New goal" does; confirming discards
    the draft in the same way and starts a new one, and choosing the same goal changes nothing. "Reopen" restores the draft at its first step not done, or at Review when it was
    added to changes; a change there replaces the group's edits. Applying the change set while a
    draft is not added to changes states that the draft is discarded and its staged devices applied.

  A binding is an ordinary edit of the Reaction draft in the session change set: nothing is applied
  before Apply (§6.4).
- **V4 Lists first.** Each section starts with what is configured, grouped by Room (no Room last);
  suggestions and "Add" follow. In Automations the one entry point that creates a Reaction is
  "New goal" (V3, CA4-245). A section with nothing configured shows one sentence and its primary
  action, not one card per kind.
- **Object pages (CA4-245).** Selecting an item opens its own page at its §5.1 address; there is no
  details column. The page shows a trail (section, Room), the object's label, "Change" (primary) and
  "Remove"; its current state with "Why?" (§8) where it has one; its settings in house words with
  the closed Advanced section (§6.6); "Used by" when `objects/get` returns `used_by` (§13), with the
  consequence of removing it; and its history slice (§7). "Change" opens its form in place of the
  page at the same address. A new object's form opens as a page of its section. A Reaction group
  opens its group page, which lists the members and holds the group form (§6.1); the list never
  edits a group inline. The group page is a view of `/heima/automations` with no address of its
  own (§5.1); each member's page shows "Group: <group label>" with a link that opens it.
- **V5 One primary action.** A form or card has one filled primary button; others are outlined. The
  session change set shows as one line, "Review changes (n)", that opens the change set page
  `/heima/changes` (CA4-245):
  - **What changes.** The edits grouped by the flow that staged them (a goal draft, an object form, a
    suggestion acceptance, a restore). The grouping is session view state only: it changes no edit,
    no validation and no preview. Each group has "Reopen" (the goal draft, V3, or the object's form)
    and "Discard"; discarding a group removes its edits except those another group still needs (a
    shared guard profile, a Sensor another draft binds), which the page names.
  - **Groups without one form (CA4-245 amendment 14).** "Reopen" of a goal group that was added to
    changes while another goal draft is open asks first, as "New goal" does (V3 "Exit and reopen"):
    reopen the open draft, or discard it and reopen the chosen group. The revalidation `replace`s
    added by "Adopt this change" or "Adopt in all" (§6.3) form one "Adoptions" group; its "Reopen"
    opens the Reaction's page and its "Discard" removes the revalidations, which restores their
    `breaking` entries (§6.3). A suggestion acceptance that staged several objects (§6.5 multiple
    selection) has "Reopen" on each row, which opens that object's form; a Reaction group form
    (§6.1) reopens its group page; a group whose edit is a `remove` reopens the object's page.
  - **Words of the house.** Each edit reads "New", "Change" or "Remove" with the object's kind label
    and effective name; a `replace` lists its changed fields as field label, old value, new value
    (§6.6 "Labels", §6.3 `ObjectDiff`). No JSON and no id is shown, also in a §6.4 rebase conflict:
    a conflicting edit lists each leaf field whose value differs between the current definition and
    the edit's payload, as field label, current value, edit value (CA4-245 amendment 14).
  - **Effects** and **Blocking errors** are the §6.3 blocks; "Apply changes" is the primary action
    and "Discard all" an outlined one. After a successful apply the panel returns to the address from
    which the change set page was opened, or to the Overview when the page was opened directly, and
    confirms the apply there (CA4-245 amendment 15). When the goal flow's Review opened it, the flow is
    closed (V3), so the panel returns to `/heima/automations`, the flow bar's link back (CA4-245
    amendment 16).

## 6. Editing configuration (L8-C4)

### 6.1 Two kinds of action

- **Configuration edits** are Layer 0 §4.7 mutations: adding, changing or removing any Layer-1/2
  place or registry object, a learning definition, a semantic resolver definition, a Reaction
  configuration (including descriptor-specific preparation inputs such as the comfort-trajectory
  prerequisite generation), Layer-6 recipients and family options. They enter the session change
  set. A learner-origin Reaction's configuration is not editable from the panel (Layer 5 §4.2): it
  changes only through a new reviewed proposal; the panel offers disablement and shows why. The one
  exception is its guard profile (Layer 5 §4.1, CA4-201): the panel offers to choose another one,
  which enters the change set as a `replace` that changes only that reference. Any
  Reaction, learner-origin included, can be removed (Layer 5 §4.2), and an invalid one can be
  revalidated: the panel's "revalidate" action loads a `replace` with its unchanged configuration
  into the change set (Layer 5 §4.2). The preview offers the same `replace` for each Reaction that
  the change set would invalidate, before it is applied (§6.3, CA4-207). Any
  Reaction can be renamed: `display_name` is catalog metadata, unique across Reactions, and a
  rename never creates a configuration generation (Layer 5 §4.2).
- **Reaction groups (CA4-219).** Reactions sharing a `group_label` (Layer 5 §4.2 "Reaction groups")
  are shown as one entry with the group's label and its group actions; opening it opens the group
  page (§5.6 "Object pages"), which lists the members, each with its own state and actions. One group form edits them together and expands to ordinary
  edits of the session change set:
  - creating a group with N members of one admin-direct descriptor whose configuration has an
    `ActuationBundle` adds N Reactions, one member each, with the common configuration and the
    `group_label`; each `display_name` is prefilled "<group_label> · <member Actuator label>" and
    stays editable;
  - in the goal flow (CA4-244; shown in the channel step, CA4-245), the split into one Reaction per member is offered only when
    the bundle has at least two members with an Actuator chosen. If the configuration admits
    one member only (the descriptor version's member bound, or a timing path that accepts one
    member, such as `room_vacancy_return_delay`, Layer 5 §7.0.4, listed in the descriptor's
    `single_member_timing_paths`, §13), the split is automatic and the form states "<n> automations will be created, one per <member label>", with
    no control. Otherwise the form asks, in house words, whether the members act together (one
    all-or-nothing bundle, Layer 5 §7.0.4: a member blocked by a hold blocks the others) or each on
    its own (one Reaction per member); the default is each on its own. The choice is never a step
    and never a required confirmation;
  - the form shows the fields common to the members that share one descriptor and version and
    whose configuration is editable (Layer 5 §4.2); a field whose values differ shows "different
    values", and setting a common field adds one `replace` per such member, with the same value.
    Each `replace` is an ordinary configuration successor (it returns that Reaction to
    `notification_only`), which the preview states per member. When the members do not share one
    descriptor and version, the group is a list without common fields;
  - adding a member adds one Reaction with the common configuration; removing a member is that
    Reaction's `remove`; leaving the group, or joining one, is a `rename` that changes only
    `group_label`; renaming the group is one `rename` per member;
  - a learner-origin member can join or leave a group (metadata only) and its configuration fields
    stay read-only;
  - "Add variant" (CA4-247), on an admin-direct Reaction or group whose descriptor declares
    optional direct axes, adds a member as above, prefilled from the source (trigger, members,
    settings, guard profile), and opens its form at "When". A variant changes exactly one axis
    (amended 2026-12-16, G1): the administrator picks it among the source's included axes or adds
    one it omits, preselected when the source includes exactly one; every other axis keeps the
    source's choice, so the two stay disjoint on the changed axis. On an included axis the new
    member's choice is preset to the other bucket; on an added axis the administrator picks the
    bucket, and the form also offers the source's `replace` with the complementary bucket (checked
    by default; it returns the source to trial, Layer 5 §4.2).
    When the source has no `group_label`, the group label is prefilled with its `display_name` and
    set on the source by its checked `replace`, or by a `rename` when the `replace` is unchecked
    (§6.2: a Reaction renamed and revalidated together is one `replace`). The new member's
    `display_name` is prefilled "<group_label> · <bucket>[ · <bucket>]", the house words of the
    buckets of every axis it includes in canonical order, and stays editable, as a group member's
    is (above); a source without an explicit `display_name` gets the same form from its own
    buckets in its checked `replace`, because two Reactions of
    one descriptor and Room cannot both use the composed name (Layer 5 §4.2).
    The member targets stay editable: the variant differs in what it does, not only in when;
  - a group immediate action (promotion, disablement or household consent revocation, Layer 5
    §4.2 commands 4, 6 and 5) is one confirmation dialog that
    lists every member and its consequence, then one immediate command per member for which the
    panel offers that action on its own; the other members are listed as not applicable and get no
    command. Each command succeeds or fails on its own, and the dialog reports each result.
- **Immediate actions** are governance or answer commands that are not configuration mutations:
  promotion, disablement, consent grant or revoke, consent-authority changes, proposal review,
  artifact adoption mode, Layer-3 lifecycle stage changes (Layer 3 §4.7), live-signal promotion and
  signal-artifact adoption (Layer 3 §4.9), Layer-2 serving adoption and its mode (Layer 3 §4.9,
  CA4-222; like a proposal acceptance, the initial adoption commits the rule's approved bounds with
  it),
  answers to requests, finding acknowledgement, house-map layout saves (§9.9: presentation only,
  so no consequence dialog).
  They take effect at once after a confirmation dialog that states their consequence, and never
  enter the change set. For a proposal acceptance or a promotion, the dialog also shows Layer 5's
  overlap notice (Layer 5 §4.1): same-descriptor automatic learner-origin Reactions on a shared
  channel, with a link to disable them; it never blocks. Accepting a learned proposal is the one immediate action that creates
  configuration: it may name the new Reaction and commits it as one composed generation with an
  empty impact record (Layer 5 §4.1); an open change set is then rebased (§6.4). Its dialog asks for
  the guard profile (Layer 5 §4.1, CA4-201): it lists the active profiles with the proposal's
  subject that bind every required capability, marks which permitted extras each binds, and, when
  none fits, offers to create one through the change set, prefilled with the required bindings
  and the proposal's subject; the acceptance is available after that change set is applied.

### 6.2 Session change set

```python
EditOperation = Literal["add", "replace", "remove", "rename"]  # "rename": layer5 reaction only (CA4-188)

@dataclass(frozen=True)
class ConfigurationEdit:
    owner_layer: Literal["layer2", "layer3", "layer4", "layer5", "layer6"]
    object_kind: str                  # closed per owning layer, e.g. "sensor", "zone", "reaction"
    object_id: str
    operation: EditOperation
    expected_fingerprint: str | None  # the object's definition fingerprint the edit was based on
    payload: CanonicalJsonObject | None   # complete typed definition for add/replace; {"display_name", "group_label"} for rename

@dataclass(frozen=True)
class ChangeSet:
    base_composed_generation_id: str | None   # None exactly when no manifest is active (§11; CA4-167)
    edits: tuple[ConfigurationEdit, ...]  # at most one edit per object, canonical order
```

Editable object kinds, closed per owning layer (rooms, openings, zones and topology are staged with
the Layer-2 generation, Layer 0 §4.7):

| `owner_layer` | `object_kind` |
|---|---|
| `layer2` | `room`, `opening`, `zone`, `zone_role_binding`, `person`, `declared_context_source`, `guest_stay_defaults`, `actuator_defaults` (CA4-239), `sensor`, `fusion_rule`, `actuator` |
| `layer2` (extensions) | `extension_producer` (the producer role of an extension instance, Layer 7 §4) |
| `layer3` | `learning_definition` (including its family enabled state), `extension_analyzer` (the analyzer role of an extension instance) |
| `layer4` | `semantic_resolver_definition` |
| `layer5` | `reaction` (admin-direct configuration; `display_name` and `group_label`, removal, restore or unchanged-configuration revalidation for any Reaction, Layer 5 §4.2), `guard_profile`, `comfort_trajectory_prerequisite` |
| `layer6` | `recipient`, `house_endpoint` (CA4-135), `family_options` |

An extension instance with both roles is one entity with two edits sharing its `instance_id`: the
Extensions form always adds, replaces and removes them together, and change-set validation rejects
an unpaired edit of a dual-role instance. A single-role instance has one edit.

`rename` is the metadata-only edit of Layer 5 §4.2 and exists only for `owner_layer="layer5"`,
`object_kind="reaction"` (CA4-188). Its payload is exactly `{"display_name": str | None,
"group_label": str | None}` (CA4-219; a `display_name` of `None` returns to the composed name, a
`group_label` of `None` leaves the group), and it needs the base `expected_fingerprint`. It creates no
configuration generation. A `replace` always carries the complete configuration, so a `replace` whose
configuration is unchanged is a revalidation and creates one; a Reaction that is renamed and
revalidated together is one `replace` with the new `display_name` and `group_label`. Every other kind changes its
display name with `replace`, because display names are excluded from its semantic fingerprints
(Layer 2 §2.7). Change-set validation rejects `rename` for any other kind and a `rename` payload with
any other field.

`expected_fingerprint` is the SHA-256 of the RFC-8785 canonical definition of that object in the
base generation, computed by Layer 8 itself, so every kind has one without an owner-specific
fingerprint; `None` exactly for `add`.

**Definition encoding (CA4-193).** An `add`/`replace` payload and the canonical definition are the
same JSON object: the owning layer's configuration dataclass for that `object_kind`, field for
field, under Layer 1's shared canonical JSON rule (§3 of Layer 1). Every declared field is present,
an absent optional value is `null`, and a missing or extra field is a staging error. A nested
dataclass is its own field object; a tuple is an array; a set is an array in the order the owning
contract states; a mapping with string keys is an object; a mapping with other keys (for example
`WeightedQuorumStrategy.weights`, keyed by `FactRef`) is an array of `{"key": ..., "value": ...}`
objects ordered by the canonical JSON bytes of the key (CA4-214). Where a field's declared type is
a union
of dataclasses (for example `Sensor.binding`, `Sensor.interpretation`, `FusionRule.strategy`,
`FusionRule.stability`), the member's field object carries one added field `kind` whose value is
that dataclass name in snake_case (`"state_read_binding"`, `"numeric_interpretation"`,
`"formula_strategy"`, `"window"`), following the `{"kind": ...}` precedent of Layer 3's
`BucketValue`. A `None` member stays `null`. No union member may declare its own field named
`kind`. Staging rejects an unknown or missing `kind`. The definition is the
administrator-authored part of the owning dataclass (D4): it includes the object's own id field
when the dataclass declares one (equal to `object_id`) and excludes only the fields the owning
layer assigns at staging — generation id, generation index, definition fingerprint, staging actor
and instant, and compiled plans. The owning layer names those fields (Layer 5 §3.2 for
`guard_profile`, §4.2 for `reaction`); a Layer-2 configuration dataclass has none. `objects/get`
returns the definition in this encoding, so the read form is the editable form, and a `StagingError.field_path` and a diff
`field_path` are RFC 6901 pointers into it. `rename` keeps its `{"display_name", "group_label"}`
payload.

**Core-generated objects (CA4-203).** An object that the owning layer generates from other
configuration (the room and casa occupancy rules and the household presence rule, Layer 2 §2.6.1,
§2.8.1, §2.8.2; derived learning instances, Layer 3 §4.1.3) has an `objects/get` definition in the
encoding above, including its derived fields, and the owning layer names its editable fields
(`stability` for the generated rules; the exposed parameters and the enabled state for a derived
learning instance). Its only edit is a `replace` carrying that complete definition with
`expected_fingerprint` of the base definition. Staging rejects a difference in any other field with
`unsupported` at that field's `field_path`, and rejects an `add` or `remove` of a generated object
with `conflict`; the object exists exactly while its derivation produces it. The owning layer
records the edited values in its generation with the generated object and applies them at every
re-derivation; an edited value that no longer validates reverts to the declared default with a
staging diagnostic, and the values are dropped when the derivation no longer produces the object.
Returning to the default is a `replace` with the default value; there is no reset command. Every
`objects/list` item and `objects/get` result carries `editable_fields: tuple[str, ...] | None`:
`None` when every field of the definition is editable, otherwise the RFC 6901 pointers, in the
definition encoding, of exactly the fields the owning layer names as editable (`("/stability",)`
for a generated rule; the guard-profile reference alone for a learner-origin Reaction, §6.1,
CA4-201). The panel renders every other field read-only and never infers editability from an id
or an `object_kind`; staging stays the authority and rejects any other change as above.

The change set lives in the administrator's browser session; it is not persisted on the server or
shared, and leaving the page warns before losing it. Each edit is validated immediately by the owning layer's
staging validator and its errors are shown next to the field: a `StagingError` (Layer 0 §4.7, CA4-180) with a `field_path` beside that field, one with `field_path=None` at the top of the object's form. Editing the same object again
replaces its edit.

**Reload of the page (CA4-251).** A page reload that the browser or HA starts (a discarded tab, a
frontend reconnection) does not lose the session. The panel keeps the session change set (its
`base_composed_generation_id` and edits), its groups (§5.6 V5) and the open goal draft (§5.6 V3
"Exit and reopen", with its current step) in the browser tab's `sessionStorage`: never in
`localStorage`, on the server or in another tab, and cleared by the browser when the tab closes.
The panel writes the record after every change of these and removes it when an apply succeeds
(§6.4), or when the change set is empty and no goal draft is open. On load it restores the record only when it belongs
to the same HA user and the same `panel_bundle_id` (§14.2, CA4-206); otherwise it removes the
record and, when the record held edits or a goal draft, states once that the unapplied changes were discarded.
Restored edits are validated again at once, as above; a base generation that is no longer active
is rebased as in §6.4. The goal draft reopens at the step its address names (§5.1 "Goal flow
address"). An open nested level (§6.6 "Nested creation") and an object form whose edit is not yet
in the change set are not kept: they reopen as §5.1 states. When `sessionStorage` is unavailable or
a read or write fails, the panel works as without this record; a record that does not parse is
removed. Closing the tab, or an app that the operating system ends, still loses the session: the
leave warning above stays.

**Guard capabilities of a Reaction edit (CA4-245 amendment 11).** For a Reaction edit, the
validation result also carries, from the same Layer 5 staging validator,
`required_guard_capabilities`: the capabilities its current configuration requires (Layer 5 §3.2,
the union of its member variants' sets), each `{capability: {capability_id, version},
default_binding}`, where `default_binding` is the complete binding when the capability fixes one
(§6.6 "Producer fields", `occupancy`) and `null` otherwise; and `permitted_guard_capabilities`: the
capability refs its guard contract permits. Both are returned whenever the descriptor and the
members validate, also when the edit has other errors, and are absent otherwise. The panel holds
no copy of the guard contracts. A failing edit other than the validated one does not suppress them:
they are computed as the preview computes its errors, after removing every other failing edit and
staging again (§6.3 "All failing edits", CA4-239); a member that needs a removed edit does not
validate, so the fields are then absent. The result's `errors` are unchanged by this rule
(amended 2026-12-14, CA4-245 amendment 13).

**Active or pending `add` (CA4-230).** Where this specification offers, counts or finds objects
that are "active or pending `add`", it means the objects of the candidate composition (§6.3): the
active generation with the change set's edits applied. A pending `add` counts; a pending `replace`
counts with its new definition only; a pending `remove` excludes the object.

### 6.3 Preview

`preview_change_set(change_set)` asks Layer 0 to stage the candidate composition (§4.7) and returns:

```python
@dataclass(frozen=True)
class ChangePreview:
    base_composed_generation_id: str | None   # as in ChangeSet
    changes: tuple[ObjectDiff, ...]       # field-level old/new values per edited object (CA4-181)
    impact: ImpactRecord                  # Layer 0 §4.7 canonical record
    impact_fingerprint: str
    errors: tuple[StagingError, ...]      # blocking, each with its object reference (Layer 0 §4.7, CA4-180)
    warnings: tuple[StagingError, ...]    # non-blocking (Layer 0 §4.7 "Warnings", CA4-247), canonical edit order
```

**Warnings (CA4-247).** `warnings` holds every staging warning of the edits that do not fail, in
canonical edit order; it never prevents Apply and needs no confirmation. The change set page shows
each one in the effects block, linked to both objects, and the object's form shows it under the
field it names ("This automation and <other> can act on the same light at the same moment: Heima
then blocks both"). Initial V3 has one warning, `overlap` between two Reactions (Layer 5 §3
"Optional direct axes").

**All failing edits (CA4-239).** Staging validates each edit of the change set and `errors` holds the
first error of every failing edit, in canonical edit order, in one preview. An error that only
exists because another edit failed (for example a reference to an object whose own edit failed) is
not reported. A preview with errors still carries `changes`: the `ObjectDiff` of every edit that does
not fail, from the same staging that removes the failing edits, so the change set page lists their
fields (§5.6 V5; CA4-245 amendment 14). A failing edit shows its error and no field list.

The page shows three blocks: what changes, effects on the rest of the house (breaking and
semantic-only entries in plain language, each linked; for example "this automation returns to
trial and needs promotion and consent again"), and blocking errors. A Person edit blocked by
consent authority names the missing step ("Remove <person> from consent authority first", Layer 5
§7.1.1) and links to that action. Preview is a slow-path
staging run; it never mutates anything.

**Adopting a change in dependent Reactions (CA4-207).** A change elsewhere that makes a Reaction's
plan fail validation is `breaking` for it (Layer 0 §4.7, for example a replaced guard profile whose
new generation the Reaction does not retain, Layer 5 §3.2). The preview never rejects such a change
set for that reason; it lists the entry, and applying it makes the Reaction `configuration_invalid`.

- For each `breaking` Reaction entry, the effects block offers "Adopt this change in <automation>",
  and "Adopt in all" for every such entry. It adds the Reaction's revalidation `replace` (its
  unchanged configuration, Layer 5 §4.2, admin-direct and learner-origin alike) to the session
  change set and stages the preview again. Nothing is added without this action, or without the
  goal flow's Conditions step confirmation, which adds the same revalidations (§6.5 "Goal guard
  profile", CA4-245).
- An adopted Reaction is no longer a `breaking` entry: it is an edited object whose successor
  generation starts `notification_only`, and the effects block says so ("returns to trial; promotion
  and consent are needed again"). With the change and its adoptions in one commit, the Reaction is
  never `configuration_invalid`.
- If the revalidation does not validate against the candidate composition, the preview shows its
  errors bound to that Reaction (CA4-180); removing that edit restores the `breaking` entry.
- **Used by.** A guard profile's page lists the Reactions whose current configuration generation
  uses it (`objects/get` `used_by`, §13). While a guard profile is edited, the form states that
  changing it stops those automations until the change is adopted, and that adoption returns them
  to trial.

**Object diff (CA4-181).**

```python
@dataclass(frozen=True)
class FieldChange:
    field_path: str                       # RFC 6901 pointer into the definition (as StagingError)
    old: CanonicalJsonValue | None        # absent (None) for an add
    new: CanonicalJsonValue | None        # absent (None) for a remove

@dataclass(frozen=True)
class ObjectDiff:
    owner_layer: Literal["layer2", "layer3", "layer4", "layer5", "layer6"]
    object_kind: str
    object_id: str
    operation: EditOperation
    fields: tuple[FieldChange, ...]       # leaf fields that differ, in canonical path order
```

Layer 8 computes it from the base generation's canonical definition and the edit payload; an
array element that differs is reported at its own index path.

### 6.4 Apply

`apply_change_set(change_set, impact_fingerprint, operation_id)` commits through Layer 0 §4.7 with
the base generation and the reviewed fingerprint (none needed when the impact record is empty).
The base is always compared, also with an empty impact record (Layer 0 §4.7): a base of `None`
is accepted only while no manifest is active. If the active generation changed meanwhile, Layer 0
rejects it without mutation; Layer 8 rebases
the edits on the new base — an edit whose `expected_fingerprint` no longer matches is a conflict
the administrator resolves field by field — and shows the preview again. An exact retry with the
same `operation_id` returns the first result.

### 6.5 Configuration suggestions (CA4-107)

Lower layers define what Heima may suggest; Layer 8 shows the suggestions where they apply and turns
an accepted one into an ordinary edit. The sources form a closed list:

| Suggestion | Source | Shown in |
|---|---|---|
| A `Room` for an HA area not yet linked: name from the area, floor from the area's HA floor level when it has one | Layer 2 §2.6 | House |
| A `Zone` from an HA label on areas, or from the `interior` rooms of one floor (CA4-238; an `exterior` room is added to a Zone only by hand) | Layer 1 §6, §7.1 | House |
| A `Sensor` from an `EnvironmentalDiscoveryCandidate` (`auto_compatible` or `review_required`, including occupancy evidence, CA4-196) | Layer 2 §3.4 | Devices, under the room of its suggested location |
| Another role of a registered device: an unregistered entity with the same HA `device_id` that yields no `actuator_entity` or `discovery_entity` suggestion; it prefills a `Sensor` with only the binding and `device_id` (CA4-211) | Layer 2 §3 (`device_id`), §6.1 | Devices, on that device |
| An `Actuator` for an HA entity that matches a channel catalog row with an `auto` match, is no Actuator yet and is no group entity (CA4-197, CA4-220) | Layer 2 §6.1 | Devices, under the room of its area |
| A `Sensor`, and a Fusion rule when the requirement names one, for a consumer input that no registered producer provides in the open change set: an extension slot, a Reaction guard binding or descriptor input, a learner slot or an activity-profile binding (CA4-209) | Layer 7 §4; Layer 5 §3.2, §7; Layer 3; Layer 4 §9 | Where the consumer is edited (Extensions, Automations, ...), on that consumer |
| A `Person`'s `ha_user_id` from the HA person's linked user | Layer 2 §2.8 | People, on that person |

```python
SuggestionSource = Literal["ha_area", "ha_label", "floor", "discovery_entity", "actuator_entity", "device_sibling",
                           "producer_requirement", "person_user"]

@dataclass(frozen=True)
class SuggestionKey:
    source: SuggestionSource
    source_id: str      # area id, label id, floor number, entity id plus read path, entity id plus
                        # actuation adapter id, device id plus entity id, the consumer's
                        # object kind and id plus the field path (CA4-209), or HA person storage id
```

- **One suggestion per entity (CA4-211).** An HA entity yields at most one Sensor-or-Actuator
  suggestion: `actuator_entity` when it matches a channel catalog row (an entity that matches no row
  cannot be an Actuator, Layer 2 §6.1), else `discovery_entity` when it is a discovery candidate,
  else `device_sibling` when its device backs a registered Sensor or Actuator. When the entity's
  device backs a registered Sensor or Actuator, the same suggestion, with the same key, is also
  listed on that device.
- **Eligible entities (CA4-218).** An HA entity yields a `discovery_entity`, `actuator_entity` or
  `device_sibling` suggestion only when HA's entity registry marks it enabled, not hidden, and
  without an entity category (`config` or `diagnostic`): a disabled entity has no state, a hidden
  one is usually represented by another entity (for example a switch shown as a light), and a
  categorized one is a device setting or diagnostic, not the device's function. The rule uses only
  HA's generic registry metadata, never an integration name. A purpose template
  (`forms/template_prefill`, §6.6) does not apply it: the administrator chose the entity.
- **Computed on demand.** `suggestions/list` is a slow-path query over the active generation and
  HA's area, floor, label, device and entity registries and current state objects; a
  `producer_requirement` suggestion is derived only from the open change set's staging errors
  (an input with no producer, a required binding missing), because a consumer with an unproduced
  input never reaches the active generation (CA4-137, CA4-209). Suggestions are
  never stored, never evaluated in a cycle and never reach a lower layer as data.
- **Accepting** opens the ordinary add form, prefilled. Every `required_admin_decisions` item of a
  discovery candidate, and every field the source cannot determine (a room's `enclosure`, a floor
  the area does not give, a Sensor's indoor or outdoor meaning, its opening relation), is marked and
  mandatory **only while it has no value** (CA4-241): a decision that the prefill already answers
  (a Room from the HA area, an id or `fact_type` derived from it, a prefilled admission or hold) is
  confirmed by accepting and is neither marked nor listed on the card. The question of a
  `review_required` row stays a marked decision, because its answer is never prefilled. The result is an `add` edit in the change set, validated, previewed and applied like
  any other (§6.2–§6.4); nothing is created without apply. A `person_user` suggestion concerns an
  existing Person, so accepting it opens that Person's edit form with `ha_user_id` prefilled and
  yields a `replace` with the Person's current fingerprint (§6.2; Layer 2 §2.8: the stored value stays
  in force until this commit). It is offered when the linked user differs from the stored
  `ha_user_id`, including a stored `None` (CA4-210).
- **Producer requirements (CA4-209).** Accepting a `producer_requirement` suggestion opens the same
  creation as the consumer field's "Create from an HA entity" (§6.6 "Producer fields"), prefilled
  from that field's `ProducerRequirement`: for an extension, the slot's `fact_type`, value contract
  and bound `Location`. The administrator chooses the entity and every semantic decision. The
  consumer declares the need, the administrator creates the record (AR-8). An HA entity whose only
  use is such a need (a helper, a weather or climate attribute, Layer 2 §3.4) is never an entity
  suggestion of its own.
- **Multiple selection** is offered for rooms from areas, whose only decisions are floor and
  enclosure, and for Actuator suggestions of one Room and one catalog row (CA4-197), whose shared
  decisions (the Room; `hold_duration` comes prefilled from `ActuatorDefaults`, CA4-239) are given once for all selected
  entities; each still becomes its own `add` edit. For Sensors (CA4-229), a decision that Layer 2
  makes per reading stays per item, and only the location is shared:
  - `discovery_entity` suggestions of `auto_compatible` candidates with one suggested Room: the
    location is one required decision for all selected items, prefilled with that Room and still
    marked (Layer 2 §3.4); each item's ids are derived from it as for a single acceptance;
  - occupancy evidence suggestions with one suggested Room: one form with one row per selected
    entity; the Room is given once; each row has its `<kind>` (prefilled), its
    `physical_evidence_admission` (prefilled `immediate`, editable, CA4-239) and its `physical_evidence_vacancy`
    (filled with `required`), which are per-reading choices (Layer 2 §2.4);
  - a mixed selection shows one section per kind above; `device_sibling` suggestions, whose prefill
    holds only the binding and `device_id`, are never selectable together and open one at a time.

  Each selected item becomes its own `add` edit, validated and previewed like any other.
- **Goal device needs (CA4-229).** A *goal* is a registered Reaction descriptor whose
  `authoring_modes` contain `admin_direct` (§13 `reactions/descriptors`), chosen for one Room as
  its subject. What the goal needs is derived from registered contracts only: no descriptor
  declares a device list (Layer 1 §7, CA4-132) and the panel holds none. The needs are:
  - **Channel need.** Each `legal_action_intents` entry that the core translation table indexes
    (Layer 5 §6.0) needs an Actuator channel of a catalog row whose `channel_kind` and
    `actuation_adapter_id` the table pairs with that intent (Layer 2 §6.1). It is met by an Actuator
    at the Room, active or pending `add`, with such a channel. It is offered as the Room's
    `actuator_entity` suggestions of those rows and, for a `review_required` row, as that row's
    purpose template (§6.6) when an eligible entity linked to the Room (by its HA area, or else its
    device's area) matches the row's endpoint predicate and backs no Actuator.
  - **Generated-producer need.** An input whose fact a core-generated rule produces is met through
    that rule's inputs. A trigger or input on `occupancy.physical` at the Room (for example
    `room_occupancy: absent -> present`, Layer 5 §7.0.4) needs an occupancy evidence Sensor at the
    Room (Layer 2 §2.6.1) and is offered as the Room's occupancy evidence suggestions and template.
    The casa `occupancy` guard (Layer 5 §3.2) is met by any Room's producer (Layer 2 §2.8.2) and
    adds no need of its own.
  - **Producer need.** Every other input is a `state_producer` field of the goal's Reaction form or
    of its guard profile and keeps its `ProducerRequirement` (§6.6 "Producer fields"), for example
    the `ambient_dark` binding the administrator adds to the guard profile.

  An intent is realizable in a Room when its channel need is met or offered there, or when it is an
  `advisory_intents` entry (Layer 5 §3.2). A goal is offered for a Room when the descriptor's
  `subject_validator` admits the Room as subject and at least one of its `legal_action_intents` is
  realizable there. A descriptor whose intents the table does not index and none of which is
  advisory is offered nowhere: with the Initial-V3 catalog, `environment.air_extraction` and
  `safety.weather_protection` are not offered. A new catalog row or translation entry makes such a
  goal available with no Layer 8 change. Choosing a goal opens the goal flow (§5.6 V3) for the
  Reaction of that descriptor with the Room as subject; its member fields are Actuator channel
  fields (§6.6), so the goal, its
  devices and its Reaction are edits of one change set with one preview and one apply (CA4-198 S9,
  CA4-209). A need that is still unmet in the change set is a staging error of the Reaction and is
  shown next to its field. The goals are listed by `goals/list` (§13) in descriptor id order, in the
  first-start goals step (§11) and in the Goal step of "New goal" in the Automations section.
- **Other automations (CA4-245).** In the Goal step, "Other automations" lists, for the chosen place,
  every `reactions/descriptors` entry that `goals/list` does not offer there (for "Whole house" and
  a Zone, every entry). Choosing one opens the same goal flow with that place as subject and one
  `settings` step holding the Reaction form's fields, each with its §6.6 "Create from an HA entity",
  then the Conditions step (amended 2026-12-14); `guard_profile_id` is prefilled as for a goal
  (§6.5 "Goal guard profile"), so it sits in the closed Advanced section (§6.6 "Advanced fields").
  `subject_validator` stays the authority and rejects a place it does not admit, next to the
  subject. There is no other entry point that creates a Reaction.
- **Goal Reaction id (CA4-245 amendment 12, 2026-12-14).** Choosing a goal or an other automation
  prefills the Reaction's `reaction_id` with `<place>_<descriptor>`: `<place>` is the `room_id`,
  the `zone_id` or `casa`, and `<descriptor>` is the `reaction_descriptor_id` with each `.` replaced
  by `_` (for example `cucina_routine_actuation_bundle`); suffix `_2`, `_3`, ... when the id is
  taken by an object active or pending `add`. It is a prefilled field, so it sits in the closed
  Advanced section and stays editable (§6.6 "Advanced fields"). The draft is therefore validated
  from its first step (§6.2); a group split derives each member's id from it (§6.1).
- **Goal guard profile (CA4-239).** Choosing a goal prefills the Reaction's `guard_profile_id`. If
  exactly one guard profile, active or pending `add`, has that Room as subject, it is that profile;
  otherwise the same change set gets an `add` of `<room_id>_guards` (suffix `_2`, `_3`, ... when
  taken) with the Room as subject and one binding for each guard capability that the goal's Reaction
  requires (Layer 5 §3.2), at that capability's default binding (amended 2026-12-10: for a light goal,
  `occupancy` at `casa`). `goals/list` returns these bindings with each goal
  (`required_guard_bindings`), so the panel holds no copy of the rule. A Room's existing profile is
  reused; if it lacks a required binding, the preview shows that error.

  Amended 2026-12-14 (CA4-245 amendment 11). The rule applies to every place of the goal flow and to
  an other automation: the place is the Room, the Zone or `casa`, and the added profile is
  `<room_id>_guards`, `<zone_id>_guards` or `casa_guards` (same suffix rule) with that place as
  subject, also when it has no binding. A profile is reused only when it is compatible with the
  draft Reaction: every capability it binds is in the draft's `permitted_guard_capabilities`
  (§6.2), as for a learned Reaction (§6.1, CA4-201); "exactly one" counts only compatible profiles.
  The panel applies the rule to the draft's first validation result that carries
  `permitted_guard_capabilities`, and again whenever a later result changes the compatibility;
  until then a goal keeps the prefill above and an other automation has no `guard_profile_id`; it then replaces the draft's `guard_profile_id` and, when it adds a
  profile, discards the profile `add` it staged before, if no other edit references it. A
  capability without a default binding gets no binding in the added profile: the Conditions step
  shows its binding field.

  The goal flow's Conditions step (CA4-245) edits that profile, "Heima acts only when all these
  conditions are true":
  - the required bindings are listed as locked ("required by the goal"); they are the draft
    Reaction's `required_guard_capabilities` (§6.2) for its current configuration (amended
    2026-12-14). One with a default binding is bound to it; one without shows its binding field with
    its producer choices and "Create from an HA entity", as a checked condition does. When a later
    change of the draft (its members or settings) changes the set, the step follows it: a newly
    required capability is listed locked, and one that is no longer required stays bound as a
    checked optional condition, which the contract permits (Layer 5 §3.2). While the draft's
    validation result carries no `required_guard_capabilities` (its members do not validate yet),
    the step lists no required condition and is not done;
  - every other capability of the guard binding field's variants (§6.6 "Producer fields") is an
    optional condition with a checkbox; checking one shows its binding field in the step, with its
    producer choices and "Create from an HA entity" as a nested level; a Fusion rule the step
    creates carries its threshold as a required decision, never prefilled (§6.6), and an existing
    producer is shown with its threshold read-only and a link to its page;
  - the step's primary action stages the profile's `add`, or a `replace` when its bindings changed,
    and nothing when they did not; the step is done when every required binding is present and every
    checked condition has a producer;
  - below the conditions, "When" (CA4-247) shows one choice per optional direct axis of the draft's
    descriptor (`optional_direct_axes`, §13) that is legal for the place: "Always" (the axis
    omitted; the default) or one bucket, in house words ("Only during quiet hours", "Only outside
    quiet hours"; "Only while the room is private", "Only while the room is not private"). A choice
    sets the draft Reaction's `canonical_envelope` (Layer 5 §3 "Optional direct axes"), never the
    shared profile, so it changes no other Reaction. A chosen axis whose input has no producer shows
    its producer field (§6.6 "Producer fields"), and the step is done only when it has one;
  - the profile stays shared per Room. When `used_by` (§13) names Reactions other than the draft's,
    the step names them and states that changing the conditions returns them to trial until they
    are promoted again. Confirming a changed profile then adds each such Reaction's revalidation
    `replace` (§6.3, CA4-207) to the change set, in the goal's group.
- **Goal list (CA4-238).** The list shows only the Rooms with at least one offered goal, each
  titled by the Room's label (§6.6 "Labels"). When no Room has one, the list is one line
  `goals.none_offered` ("No goal is available yet: add a device to a room"). A failed `goals/list`
  shows an error with a retry action, never an empty list.
- **Presentation by Room (CA4-229).** Devices groups the `discovery_entity`, `actuator_entity` and
  `device_sibling` suggestions by Room: the Room linked to the entity's HA area, or else to its
  device's area, as the Layer 2 prefill rules derive it (Layer 2 §3.4, §6.1); a suggestion with no
  such Room is in one group "No room". In each group:
  - first, as cards, the suggestions that offer a need of a goal staged for that Room in the open
    change set;
  - then one closed row "Other devices in this room" with the count of its other suggestions that
    are not dismissed. Opening it lists their cards, with multiple selection (above) and "Dismiss
    all".

  With no goal staged for a Room, none of its suggestions is open. The grouping changes only the
  presentation: every suggestion keeps its key, card summary, acceptance and dismissal. A
  `device_sibling` suggestion is also listed on its device (above). The same grouping applies on the
  Devices page after the first start.
- **Dismissing** records the `SuggestionKey` as Layer-8 view state: installation-wide, stored with
  HA's storage helper, never part of the composed generation. (Finding acknowledgement is different:
  it changes only the acknowledging administrator's view, Layer 3 §6.1.1.)
  "Show dismissed" lists them and restores any. A key whose source no longer exists is dropped.
  A suggestion that the configuration now satisfies (the area is linked, the entity is registered)
  disappears without being dismissed. A `producer_requirement` suggestion cannot be dismissed
  (CA4-209): it restates a blocking staging error of the open change set, which dismissal would not
  remove; it disappears when the error does. "Dismiss all" on a closed Room group (CA4-229)
  dismisses each suggestion of the group as one `SuggestionKey`; there is no group key, so a
  suggestion that appears later in that Room is counted and listed.
- **Card summary (CA4-217).** Before it is accepted or dismissed, each suggestion card states
  what accepting proposes, from the suggestion's own prefill and the §6.6 "Labels" rules; the panel
  derives nothing else. The title is the object kind and the prefilled `display_name`; without one,
  a `floor` Zone is titled `suggestion.floor_zone` with its level, and any other suggestion by its
  entity or source id. One summary line follows:
  - `ha_area` Room: the HA area name and the floor level, or `suggestion.floor_undecided`;
  - `ha_label` and `floor` Zone: the member Rooms' labels in the locale list format;
  - `discovery_entity`, `device_sibling` Sensor and `actuator_entity` Actuator: the entity's HA name
    (its `entity_id` when HA has none), the template label `template.<template_id>` when the
    prefill has one, and the suggested Location's label when there is one;
  - `person_user`: the Person's label and the linked HA user's name;
  - `producer_requirement`: the requirement's `fact_type`, or its slot label `slot.<slot>`, or,
    when it fixes neither, the label of the variant that carries the field (§6.6 "Labels", for
    example `variant.bindings.ambient_dark`), and the consumer's label.

  The required decisions are listed as field labels (`field.<name>`), marked as decisions. Accepting
  opens the prefilled form, as above; nothing is created before apply.
- **First start (§11)** draws on the same suggestions for its rooms, topology, goals and devices
  steps.
- Automations are not suggested here: suggested automations remain Layer 5 proposals (Automations
  section) and the goals offered for a Room (above, CA4-229).

### 6.6 Form presentation (CA4-198)

Every configuration form is drawn from a backend description, as admin-direct Reaction forms are
from `reactions/descriptors` (§13): the panel holds no copy of a vocabulary, default or template.
The payload stays the owning dataclass of §6.2; this section governs only how its fields are
presented and what a new form contains.

```python
FieldWidget = Literal["choice", "ha_picker", "text", "number", "boolean", "duration", "object",
                      "list", "map", "variant"]

@dataclass(frozen=True)
class HAPickerFilter:
    registry: Literal["entity", "area", "device", "person"]
    domains: tuple[str, ...] = ()         # entity only; empty: any domain
    device_classes: tuple[str, ...] = ()  # entity only; empty: any device class

@dataclass(frozen=True)
class FieldPresentation:
    field_path: str                       # RFC 6901 pointer into the definition (§6.2), or into
                                          # one item when inside item_fields
    widget: FieldWidget
    choices: tuple[str, ...] | None       # choice only: canonical values in owner order
    choice_values: tuple[Mapping[str, object], ...] | None  # choice only, same order as choices:
                                          # the fields one choice sets (CA4-212); None: the choice
                                          # value is the field's value
    item_fields: tuple["FieldPresentation", ...] | None     # object, list and map only: the
                                          # fields of the object, of every list item, or of every
                                          # map value (CA4-212, CA4-213)
    picker: HAPickerFilter | None         # ha_picker only
    default: object | None                # canonical JSON placed in a new form; None: no default
    advanced: bool
    required_decision: bool               # no default; the administrator must choose
    length: int | None = None             # list only: exact item count (a fixed tuple, CA4-213)
    variants: tuple["VariantPresentation", ...] | None = None  # variant only, owner order
    reference: Literal["room", "zone", "opening", "state_producer"] | None = None
                                          # choice only: the choices name Heima objects of this
                                          # kind (CA4-216); None: a closed vocabulary
    requirement: "ProducerRequirement | None" = None  # state_producer only (CA4-209)

@dataclass(frozen=True)
class FusionRequirement:                  # CA4-209
    strategy_id: str                      # a registered Layer 2 §5.3 strategy,
                                          # e.g. "numeric.hysteresis_condition.v1"
    parameters: Mapping[str, object]      # the configuration fields the consumer fixes,
                                          # e.g. {"direction": "below"}; never a threshold
    input_slots: tuple[str, ...]          # the slots whose producers may feed it

@dataclass(frozen=True)
class ProducerRequirement:                # CA4-209; field names of ExtensionInputSlot (Layer 7 §3)
    fact_type: str | None                 # exact when the consumer fixes it, e.g.
                                          # "quiet_hours.active"; None: any fact type
    value_contract: FactValueContract     # Layer 1 §3
    location_kinds: frozenset[str]        # legal Location scopes of the produced claim
    slot: str | None                      # Layer 3 binding slot or Layer 2 §3.4 slot token
    device_classes: tuple[str, ...] = ()  # boolean only: HA device classes that carry the
                                          # meaning (e.g. door, window); empty: any
    fusion: FusionRequirement | None = None  # the need is the output of this Fusion strategy

@dataclass(frozen=True)
class VariantPresentation:              # CA4-213, CA4-214
    variant: str                          # stable id and translation-key suffix: a formula
                                          # strategy's formula_id; else the value of its one
                                          # match member; "value", "null", or "boolean", "string",
                                          # "number" for a scalar member of a union
    match: Mapping[str, str]              # object member only: the members whose values identify
                                          # it, e.g. {"kind": "window"}, {"scope": "room"},
                                          # {"kind": "formula_strategy",
                                          #  "formula_id": "numeric.difference.v1"}; a key is
                                          # an RFC 6901 pointer relative to the object when the
                                          # value is in a nested object, e.g.
                                          # {"/capability/capability_id": "ambient_dark"}
                                          # (CA4-209); else empty
    widget: FieldWidget                   # "object" for an object member, "duration" for a
                                          # Window, else the scalar widget
    item_fields: tuple[FieldPresentation, ...] | None  # object variant only, relative pointers
    default: object | None                # the complete value placed when this variant is chosen

@dataclass(frozen=True)
class PurposeTemplate:
    template_id: str                      # the owning prefill rule, e.g. "layer2.occupancy_evidence",
                                          # "layer2.environmental.temperature", "layer2.channel.ha_switch_v1"
    object_kind: str
    picker: HAPickerFilter                # the entities the template accepts
    slot: str | None                      # the Layer 2 §3.4 slot its prefill fills: "wind" for
                                          # "layer2.environmental.wind" and for
                                          # "layer2.attribute.weather.wind_speed"; else None (CA4-248)
    question: str | None                  # translation key of a review_required question:
                                          # "question.<template_id>" (CA4-216)

@dataclass(frozen=True)
class FormSchema:
    object_kind: str
    fields: tuple[FieldPresentation, ...]
    templates: tuple[PurposeTemplate, ...]
```

- **Choices.** A field whose owning type is a closed vocabulary is a `choice`, never free text:
  a `Literal` of the owning dataclass (`physical_evidence_admission`, `physical_evidence_vacancy`,
  `recovery_observation`,
  `power_recovery_policy`, `hold_scope`, `enclosure`, `household_role`, `Location.scope`); a closed
  core registry (channel catalog rows, Layer 2 §6.1; registered formulas, Layer 2 §5.3;
  semantic resolver kinds, Layer 4 §4.1); and a reference to a Heima object (`room_id`, `zone_id`,
  `opening_id`, a `FactRef` producer, a Reaction member's Actuator channel), whose choices are
  the active generation's ids, to which the
  panel adds the ids of its own change set's pending `add` edits of the kind its `reference` names
  (CA4-216). A channel is chosen as one catalog
  row: choosing it sets `channel_kind`, `observable_state_contract_id` and `actuation_adapter_id`
  together. Each value is shown through its label (§12, "Labels" below).
- **Composite choices (CA4-212).** A choice that sets several fields carries `choice_values`: for
  each canonical value in `choices`, the object of field values it sets, keyed by RFC 6901 pointers
  relative to `field_path`. A channel row choice has `field_path` at the channel item, the row's
  `actuation_adapter_id` as its canonical value (the catalog row identity, Layer 2 §6.1, as in the
  template id and the `actuator_entity` suggestion key) and `choice_values` with its
  `channel_kind`, `observable_state_contract_id`, `actuation_adapter_id` and `controlled_channel`
  equal to `channel_kind`. The panel copies the values the backend sends; it keeps no catalog.
- **Nested and repeated fields (CA4-212).** An `object` or `list` field carries `item_fields`:
  the presentation of the fields of that object, or of every item of that list, with
  `field_path` relative to the object or to one item. The panel applies them to each item present,
  whatever the list length; a new item starts from the `default` values of its `item_fields`.
  Nesting has no fixed depth (a `where` inside a list item is an `object` with its own
  `item_fields`). No pointer contains a wildcard or an index. Inside `item_fields` the pointer
  `""` denotes the object, item or map value itself (CA4-213); the CA4-212 channel row choice is
  the item at `""`.
- **Variants (CA4-213).** A field whose owning type is a union is a `variant` field: a union of
  dataclasses tagged by `kind` (§6.2), a union of a scalar and a dataclass, an optional object or
  `Window` (variants `"null"` and `"value"`, or `"null"` plus the tagged members), and a `Location`, tagged by `scope`, whose variant defaults
  carry all four members with `None` where the scope uses none. Each `VariantPresentation` lists
  only the fields of its own variant. An object variant is identified by `match` (CA4-214, which
  replaces CA4-213's single `discriminator`): exactly one variant's `match` members all equal the
  members of a valid value; `null`, `"value"` and scalar variants are identified by the JSON
  type. Choosing a variant replaces the whole value with that
  variant's `default`, so no member of another variant remains; the fields of the chosen variant
  follow the ordinary rules (choices, advanced, required decision). An optional scalar, choice or
  `ha_picker` (for example `display_name`, `physical_evidence_admission`, `device_id`) is not a
  variant: its widget accepts empty as `None`. An optional list or fixed tuple (`numeric_bounds`) is
  a variant with `"null"` and `"value"`.
- **Formula configurations (CA4-214).** `FusionRule.strategy` has one variant per non-Formula
  strategy (`match` on `kind`) and one per registered formula (`match` on `kind` and
  `formula_id`). A formula variant's `item_fields` hold `/configuration` as an `object` whose own
  `item_fields` are derived from the formula's declared `configuration_type` (Layer 2 §5.3) by the
  rules of this section, closure included; the variant's default
  is `{kind: "formula_strategy", formula_id, configuration}` with the declared field defaults, and
  each configuration field without a default is a `required_decision` that starts `null` (an empty
  array for a list). A formula with no `configuration_type` has `configuration` `null` and no
  fields. A new formula is a new variant with no Layer 8 change.
- **Maps and fixed tuples (CA4-213).** A `map` field has free-text keys (an HA state, for
  example) and one `item_fields` entry at `""` describing every value. A fixed-length tuple is a
  `list` with `length`; a set of references (`room_ids`) is a `list` whose item at `""` is a
  reference `choice`.
- **Choice scope (CA4-213).** The choices of a field never depend on the value of another field
  (for example the fact types compatible with a guard capability): the schema offers the whole
  set, and staging rejects an incompatible combination next to its field. The one exception is
  the Actuator channel field below (CA4-231): the panel shows only the channels that fit the
  Reaction's subject and the member's `action_intent`, from data the backend supplies; this filter
  is presentation only, and staging stays the authority.
- **Closure (CA4-213).** Every type reachable from an editable definition is presented by exactly
  one of: a scalar widget, `choice` (with or without `choice_values`), `ha_picker`, `duration`,
  `object`, `list`, `map` or `variant`. A Reaction's form is drawn from `reactions/descriptors`
  (§13), not from `forms/schema`. A definition type that fits none of these is a specification
  gap of this section, resolved before any form presents it.
- **HA references.** A field that names an HA registry object is an `ha_picker`: `entity_id` (filtered
  by the template or field), `ha_area_id`, `device_id` and `ha_person_id`. The panel uses Home
  Assistant's own picker components with the schema's filter; the backend lists no HA registry.
  Choosing an HA person fills `ha_user_id` from that person's linked user, the §6.5 `person_user`
  rule. Choosing an entity fills `device_id` from the entity.
- **Advanced fields.** A field is `advanced` when it has a default or a value derived by a template
  and is not a `required_decision`: for example `reliability` (1.0), `recovery_observation`
  (`none`), `power_recovery_policy` (`never`), `hold_scope` (`channel`), `correlation_group`,
  `unit_contract`, the generated `sensor_id` or `actuator_id`, `display_name`. Advanced fields sit
  in a closed "Advanced" section with their values filled in; the one exception is the goal flow's
  Review, which shows the names (`display_name`, and `group_label` with two or more Reactions) as
  visible fields (CA4-245). The section opens when one of its
  fields has a `StagingError` (§6.2), which stays next to that field. A field without a default that
  the owning layer requires to be explicit (`physical_evidence_admission`, Layer 2 §2.4) is a
  `required_decision`: always visible, empty, mandatory.
- **Nested creation (CA4-242).** A form opened from another form (a goal need card, or "Create
  from an HA entity" of a field) is nested in its consumer form. It shows a heading "For <consumer
  kind> «<consumer label>» · <Room>: add <kind>" (for a Reaction: "For automation «<display name,
  or goal label>»"; the Room part only when the consumer's subject is a Room) and a "Back to
  <consumer kind>" link that discards only the nested form. Its save button reads "Add to the
  automation" (`add_to_consumer`) for a Reaction consumer and "Add" for any other consumer
  (amended 2026-12-10: a standalone guard profile has no automation to name); the action is the
  ordinary keep-in-session of the edit. A nested form opened from an accepted suggestion shows,
  under its heading, that suggestion card's title and summary (§6.5), so the administrator sees which
  HA entity is added; the entity is named by its effective name (Layer 2 §2.7), not by its id. Back
  in the consumer form, a short message "<object label> added" is shown and the need card reads as
  met.
  **One stack (CA4-245).** Every nested form, whatever opened it (a need card or suggestion, the
  "Create from an HA entity" of a producer, Actuator channel or generated-producer field, the second
  step of a `fusion` creation), is one level of one stack over its consumer form. A level may open a
  further level (a Fusion rule's input Sensor); "Back to <consumer kind>" discards only the top
  level, and saving it returns to the level below, which chooses the new object at once.
- **Save button (CA4-242).** Outside a nested form the button that keeps an edit in the session reads
  "Add to changes" for an `add` and "Save to changes" for a `replace` (`stage_add`, `stage_replace`).
  Nothing is applied before Apply (§6.4).
- **When field errors show (CA4-242).** A field's `StagingError` is shown after the administrator
  changes that field or presses the save button, never on an untouched field of a new form. A
  missing value of a required field reads as `required`, not as a type error.
- **Purpose templates.** A new Sensor or Actuator form starts with a template choice, or an empty
  form. The templates are exactly the prefill rules of Layer 2 §3.4 (each `auto_compatible` slot
  and the occupancy evidence candidate, and each attribute row) and Layer 2 §6.1 (each catalog row);
  Layer 8 defines none of its own. After the template, the entity picker accepts only entities its filter matches; the
  chosen entity produces exactly the prefill a suggestion for that entity produces (§6.5), and the
  template's `required_admin_decisions` and question are marked as for a suggestion. A new prefill
  rule in Layer 2 is a new template with no Layer 8 change. The panel reads a template's slot only from
  `slot`, never from the `template_id`: for the slot-prefill ids after the location decision (§6.5)
  and for the templates and inputs that serve a requirement's slot ("Producer fields") (CA4-248).
- **Template prefill (CA4-215).** The panel obtains that prefill from `forms/template_prefill`
  (`template_id`, `entity_id`; §13). The backend applies the template's own prefill rule, the same
  function that builds the suggestion, to the HA registry entry and current state object of that
  entity and returns the fields an accepted suggestion of that entity carries: `object_kind`,
  `template_id`, the prefilled `definition`, its `required_admin_decisions` and the question. Ids
  use the active generation; the panel re-derives them against its change set's pending `add` ids
  and after the location decision, as for an accepted suggestion (§6.5). The query neither consults
  nor changes dismissals, and it does not skip an entity that a registered Sensor or Actuator
  already uses: the administrator chose the entity, and staging rejects a duplicate the owning layer
  forbids. When the rule yields no prefill for that entity, or the prefill of another template (an
  environmental reading whose unit or state class does not fit the slot, Layer 2 §3.4, which the HA
  picker filter cannot express; an entity outside the filter; an entity HA no longer has), the
  query fails with
  `template_not_applicable` and its reason, and returns no partial prefill. The panel shows the
  reason next to the entity picker; the administrator chooses another entity or the empty form. An
  unknown `template_id` fails with `invalid_format`.
- **Group overlap (CA4-220).** When the Actuator form's entity is a group entity (Layer 2 §6.1)
  one of whose members backs an Actuator, active or pending `add`, or is a member of a group entity
  that backs one, the form states that both Actuators command the same endpoints and names the other
  Actuator. It does not block: membership is HA live state, read with the template prefill from the
  entity's current state object.
- **Producer fields (CA4-209).** A `state_producer` field of a consumer (a Reaction guard binding
  or descriptor input, a learner slot, an activity-profile binding, an extension slot) carries the
  `ProducerRequirement` that its owning layer derives from the consumer's own binding contract (the
  guard capability's binding validator, the descriptor input, the slot); it never widens that
  contract. A binding with alternative shapes (a `wind` reading with a limit or a hazard state,
  Layer 5 §3.2) is a `variant` field with one requirement per variant, matched by
  `/canonical_binding/kind` (CA4-246): the `reading` requirement is numeric with the capability's
  candidate slot, the `hazard_state` requirement is boolean with its fixed casa `fact_type`, and
  `limit` is an empty required decision, never prefilled. A guard binding
  `{capability, canonical_binding}` is a `variant` per capability that the guard contract permits,
  matched by `/capability/capability_id`; its `canonical_binding/fact_type` field carries that
  capability's requirement, and a capability whose binding the contract fixes (`occupancy`, and
  `opening_security` from the active or pending alarm Sensor, Layer 5 §3.2, CA4-246) has that
  complete binding as its variant `default` and no producer field. An optional direct axis chosen
  in "When" (§6.5, CA4-247) is a producer field with the boolean requirement of its fixed input:
  casa `quiet_hours.active`, or `privacy.active` at the draft's Room (Layer 2 §3.4 "Privacy
  state"). Staging remains the
  authority: a rule that narrows the choice further (the hazard state of a covering
  `safety.weather_protection` Reaction, Layer 5 §7.4) is reported by validation, not by the filter.
  - The choices are the producers, active or pending `add`, whose claim satisfies the requirement:
    equal `fact_type` when it is fixed, equal `value_contract`, a legal `Location`, and, with
    `fusion`, a Fusion rule of that strategy and parameters.
  - Next to them the field offers "Create from an HA entity". It lists the HA entities that can
    produce the requirement by the Layer 2 §3.4 "Requirement sources" rules: by default only the
    entities eligible for suggestions (§6.5 "Eligible entities"), with "show all" for any other.
    Choosing one opens the `Sensor` add form prefilled with the binding, interpretation,
    source-shape expectation, `fact_type` (the requirement's, or the §3.4 slot prefill), and the
    consumer subject's `Location` when the requirement admits it, else that `Location` is a required
    decision. The `add` enters the session change set and its claim is chosen in the field at once,
    as any pending `add` (CA4-198 S9).
  - With `fusion`, the creation has two steps: the input, chosen among existing producers of an
    `input_slots` slot or created from an HA entity as above; then the Fusion rule `add`, prefilled
    with the strategy, the requirement's parameters, the input and the output `fact_type` when the
    requirement fixes it (else a required decision). Every threshold is an empty required decision,
    never prefilled (Layer 2 §3.4). Its output claim is chosen in the field. This supersedes the
    CA4-192 decision D4 "no panel preset": the field creates what its requirement needs, for any
    requirement with a `fusion`.
  - Light compensation (CA4-222). For an `ambient_dark` binding, when the candidate generation
    derives a light compensation for the chosen lux Sensor (Layer 2 §2.6.3), the input step
    preselects its `room_signal.illuminance_compensated.<sensor_id>`; the raw reading stays
    selectable. The hysteresis `add` is prefilled with `Stability(to_false=Window(seconds=120))`,
    editable: a reading measured before the lights went off but reported after leaves `False`
    pending until a fresh reading cancels it (Layer 2 §5.2). An existing hysteresis feeding
    `ambient_dark` over the raw fact of a Sensor with a generated compensation shows a
    non-blocking staging warning on the rule and on the guard profile, with an action that opens
    the rule's `replace` with the compensated input.
  - Serving adoption (CA4-222). When the light-contribution artifact of a compensation rule first
    passes its gates, the Learning page and the Overview items to do show one request per rule, for
    example "Cucina, `cucina_illuminance`: compensate the lights (finestra +529 lx, cucina +33 lx)",
    with the learned cells, the mode choice and `ceiling_lx` prefilled with the highest upper
    uncertainty bound, editable. A later revision rejected by the bounds shows a revision-specific
    review; one within them is applied by the system and listed in history.
- **Actuator channel fields (CA4-229, CA4-231).** A Reaction member's `{actuator_id,
  controlled_channel}` is presented as one choice field. It has no `FieldPresentation`: a Reaction
  form is drawn from `reactions/descriptors` (§13), and the panel builds this field from the
  descriptor's `member_channel_pairs` and the Actuator definitions it already holds. Its choices are
  the channels of Actuators, active (`objects/list`) or pending `add` (§6.2), whose `where` lies in
  the Reaction subject (its Room, a Room of its Zone, or any Room for `casa`) and whose
  `(channel_kind, actuation_adapter_id)` is listed in `member_channel_pairs` for the member's
  `action_intent`; a channel of any other pair is not offered, and an intent with an empty list
  offers no channel. An advice member that
  names only an opening uses the `opening` reference instead (Layer 5 §3.2 "Member delivery"). A
  value is the pair, labeled by the Actuator's effective name (Layer 2 §2.7) and, when the Actuator has more than one
  channel, the channel's `controlled_channel`. Next to the choices the field offers
  "Create from an HA entity", as a producer field does: it lists the `actuator_entity` suggestions of
  those rows in the subject's Rooms (by default only eligible entities, §6.5, with "show all") and the
  purpose templates of their `review_required` rows; choosing one opens the Actuator add form with
  the prefill of that suggestion or template, and the new channel is chosen in the field at once,
  as any pending `add` (CA4-198 S9). Staging remains the authority: a member that the descriptor's
  `member_validator` rejects is reported next to the field.
- **Generated-producer fields (CA4-229).** A `state_producer` field (a trigger or an input) whose
  fact is `occupancy.physical` at a Room is met by that Room's core-generated rule (Layer 2
  §2.6.1), which no administrator authors. Its "Create from an HA entity" therefore lists that Room's
  occupancy evidence suggestions and offers the occupancy evidence template, and the creation is
  the evidence Sensor `add`. As soon as the change set holds an evidence Sensor at the Room, the
  claim `occupancy.physical` at that Room is a choice of the field, because staging generates its
  rule from the candidate generation, and it is chosen at once.
- **Labels (CA4-216).** Every label is derived from the schema; the panel holds no list of values.
  `name` below is the last segment of the field's pointer; the item at `""` takes its parent's
  name.
  - A field's label is `field.<name>`.
  - An object in an object list, and a Room in the goal list, is labeled by its `display_name`, or
    its id when it has none, like a `reference` value below (CA4-238).
  - A closed-vocabulary choice value is `choice.<name>.<value>`.
  - A variant is `variant.<name>.<variant>`; the generic variants `null`, `value`, `boolean`,
    `string` and `number` are `variant.<variant>`. A member named in a variant's `match` is fixed
    by that variant and is not shown: it has no control and no label.
  - A purpose template is `template.<template_id>`; its question is `question.<template_id>`, which
    the backend sends as the key, also in `suggestions/list` (§6.5).
  - A choice with a `reference` is not translated. `room`, `zone` and `opening` are `object_kind`s:
    a value is labeled by that object's `display_name`, or its id when it has none, from the active
    generation or the change set's pending `add` edits. `state_producer` values are the claims of
    Layer 2 producers (a Sensor's `fact_type` and `where`, a Fusion rule's `produces` and `where`),
    including pending `add` edits; a `FactRef` value is labeled by its `fact_type` and its
    `Location`'s label, followed by `choice.previous_cycle.true` when `previous_cycle` is true; a
    fact type value is labeled by itself. A value of a reference choice that names no object of
    that kind is a reserved value of the owning type (`Opening.other_side` `"outside"`, Layer 1)
    and is labeled `choice.<name>.<value>`.
  - A `Location`'s label is `scope.casa` for `casa`, the Room's or Zone's label for `room` and
    `zone`, and the Room labels joined by the viewer's locale list format for `rooms`.
  - **Environmental Location (CA4-221).** In the `/where` field of a Sensor draft that comes from
    an environmental candidate or a purpose template `layer2.environmental.<slot>` (Layer 2 §3.4),
    including the producer step of §6.6 "Producer fields", the `casa` variant is labeled
    `scope.casa.outdoor` ("Outdoor (whole house)") with help `scope.casa.outdoor.help` in place of
    `variant.where.casa` and its help: `casa` means an outdoor reading; an indoor reading belongs to
    its Room. Every other form keeps its labels. Presentation only: staging and the prefilled ids do
    not change.
  - When the current value of a reference choice is not among its choices (an existing
    `previous_cycle` input, Layer 2 §5.8), the panel adds it to the offered values with its label,
    so an edit never drops it unseen; staging still validates it.
  - `<key>.help` is the glossary explanation (§12). It is required for every variant that is not
    generic, every channel catalog row and every guard capability, and optional elsewhere.
  - A resource test fails unless every key reachable from `forms/schema` for every `object_kind`
    and from every template, other than a reference value, exists in every shipped locale.
- **Not presentation.** A schema never changes validation: the owning layer's staging validator
  still checks every field, and a value outside `choices` from a stale panel is a `StagingError`.

## 7. History and restore (L8-C4a)

System → History is one timeline built only from existing durable records:

| Entry | Source |
|---|---|
| Configuration commit | Layer 0 manifest and layer generation records (retained indefinitely, Layer 0 §4.7) |
| Governance action | Layer 5 authority, consent, consent-authority, adoption and proposal-review transitions; Layer 3 signal-artifact adoption and learning lifecycle transitions |
| System commit | Layer 0 bootstrap manifest after a code upgrade |

Each configuration entry shows who, when, the field-level diff against the previous generation and
the effects that were confirmed. Filters: section, object, person. History is an administrator
surface (System, `history/list`): an administrator who is also a resident sees the actor's HA display
name; a non-resident administrator sees only the actor's role ("a resident", "a guest", "an
administrator", "a device", §4.1). Guests and device accounts have no history. Every object page shows its own
slice.

**Restore** never applies anything. It loads into the session change set the edits that turn the
current configuration into the chosen generation (whole generation, or one object from its page),
and any entry can be removed before preview. The result is a new generation. Restore covers
configuration only: a restored Reaction returns as a new generation of the same Reaction root in
`notification_only` (Layer 5 never inherits promotion, consent or adoption), and learned artifacts,
facts and history are untouched. A removed object returns with its original identity when that
identity is free; a removed Reaction's id is never given to another Reaction (Layer 5 §4.2). The
current core validates the restored configuration; anything no longer valid is a preview error.

## 8. Explanations (L8-C5)

Every object (room, actuator, automation, notification) has a "Why?" view answering "why is it in
this state" or "why did it act, or not act, at time T".

```python
@dataclass(frozen=True)
class ExplanationNode:
    kind: Literal["effect", "decision", "trigger", "semantic_conclusion", "observation",
                  "configuration", "authority", "data_unavailable"]
    reference: str                    # typed id of the fact, record or generation it renders
    at: EvidenceInstant | None
    summary_key: str                  # translation key of the rendered sentence (§12)
    summary_args: CanonicalJsonObject # closed values and resolved names only
```

The chain is built on demand, by a slow-path query, from:

- `ApplyStep` sources, `actuator.target_lifecycle` and follow-up facts for an effect;
- the Reaction's `reaction.decision.<digest>` state at that time (outcome, reasons, failed guard
  capabilities, admission), reconstructed as of T like any state fact (Layer 5 §5.2, Layer 0 §4.0);
- the trigger's own state history, to detail a `not_triggered` decision ("nothing fired");
- semantic facts with their evidence and the `correlation_id` of the same cycle for conclusions
  and their inputs;
- the configuration generation active at that time (Layer 0 §4.7) for thresholds and bindings;
- the history timeline for authority (disabled, in trial, awaiting consent).

When the needed facts are beyond retention, the chain ends with a `data_unavailable` node; it
never guesses. An unavailable `ext.*` input is also a `data_unavailable` node, naming the extension
instance and why (`faulted`, result expired, not admitted) for administrators; residents see only
that a data source is unavailable. Administrators see the full chain with codes and links; residents see the same chain
rendered in plain language, without identifiers.

A hold node says how the channel changed ("changed manually", "changed by another automation",
"changed by an integration", "changed for an unknown reason") from the hold's `origin`. For a
`manual` hold, administrators and residents also see who acted as the coarse `manual_actor` (Layer 0
§5): "by a resident", "by a guest", "from a device account" (for example the guest-room tablet), "by
an administrator", "from a wall switch". It is never a name or an HA user; a viewer without a role
never sees `manual_actor` (CA4-119).

## 9. House map (L8-C3a)

The Overview shows a native map, never a third-party card; the same map is also Heima's own
Lovelace card (§9.14). Initial V3 has one form of map: an
automatic schematic derived from the `Room` registry, `Topology` and the registered devices, which an
administrator can adjust. A real plan (an uploaded image or SVG) is not part of Initial V3 (CA4-103).

### 9.1 What the map shows

- **Floors.** One tab per distinct `Room.floor`, in ascending order, labelled from the floor number
  through translation keys.
- **Rooms.** Every `interior` room is a rectangular box of whole grid cells, from 1×1 to 4×3. An
  `exterior` room (terrace, garden) is a visually distinct strip outside the interior boxes (§9.3).
- **Openings.** Every `Opening` is a glyph on one side of its owner room's box: distinct glyphs for
  `door`, `window`, `door_window` and `passage` (a gap in the wall, without a leaf). Its side and
  position are derived (§9.5), never stored.
- **Connections between floors.** A `door` or `passage` to a room on another floor carries a floor
  badge (up or down, with the floor label). Tapping it switches to that floor and highlights the
  connected room.
- **Devices.** An `Actuator` with `opening_id` and a `Sensor` with `related_opening_id` are drawn on
  their opening. Other registered Actuators and Sensors are drawn inside their room's box, grouped by
  rendering kind with a count. Only Heima-registered devices appear; nothing else from HA.
- **Orientation.** One direction is at the top of the map for the whole installation (§9.4). A
  compass shows north; all text stays upright.

### 9.2 Layout data

```python
@dataclass(frozen=True)
class MapRoomPlacement:
    room_id: str          # an interior Room; its floor is Room.floor, never stored here
    x: int                # grid cell of the box's top-left corner, in map coordinates
    y: int                #   (x to the right, y downward)
    w: int                # 1..4 cells
    h: int                # 1..3 cells

@dataclass(frozen=True)
class HouseMapLayout:
    revision: int                                 # incremented by every save
    up: CompassOrientation | None                 # direction at the top; None follows §9.4's suggestion
    placements: tuple[MapRoomPlacement, ...]      # pinned rooms only, unique room_id
    unconnected_ok: tuple[str, ...] = ()          # room_ids whose "Not connected" check is dismissed
```

`CompassOrientation` is Layer 1's closed vocabulary. The layout is Layer-8 presentation data stored
with HA's storage helper. It is not `Topology`, not part of the composed generation, and drives no
behavior outside the panel. Openings and devices have no stored position. A placement whose room no
longer exists, is now `exterior`, or overlaps an earlier placement on the same floor (in `room_id`
code-point order) is ignored, listed as a map check (§9.6) and dropped at the next save. A room that
changes floor keeps its placement on the new floor under the same rule. A rename changes only the
label. An `unconnected_ok` entry for a room that no longer exists is dropped at the next save.

### 9.3 Automatic proposal

Every unpinned interior room receives a position from one deterministic rule. The same layout, up
direction, rooms, openings and enclosures always give the same map, independent of registry order.

1. **Map frame.** An opening's map orientation is its `orientation` rotated by the up direction in
   45° steps. Map sides are top, right, bottom and left.
2. **Preferred direction.** A room's preferred direction is the sum of the unit vectors of the map
   orientations of its openings for which Layer 1's `opening_faces_exterior` is true. A zero sum
   means no preference (a hallway, a windowless bathroom).
3. **Connections and width.** A room's degree is the number of distinct interior rooms on the same
   floor reached through its passable openings. A room of degree 5 or more is proposed
   `min(3, ceil(degree / 2))` cells wide, so that a hallway can touch its rooms; every other room is
   1×1.
4. **Floors.** Floors are proposed in ascending order, so every lower floor is already laid out when
   a higher one is proposed.
5. **Groups.** A floor's interior rooms form groups: rooms joined, directly or through other rooms,
   by passable openings on that floor. A room with no such opening is a group of its own (a garage
   reached only from outside). Groups are laid out one at a time: groups with a pinned room first,
   then by descending number of rooms, then by smallest `room_id`.
6. **Start.** In a group with pinned rooms, they keep their stored positions and the starting room is
   the pinned room of highest degree (ties by `room_id`). Otherwise the starting room is the group's
   room of highest degree (ties by `room_id`), placed at the origin.
7. **Order.** A group's unplaced rooms are taken breadth-first from its placed rooms (pinned ones in
   `room_id` order). A room's neighbors are visited by descending degree, then `room_id`.
8. **Position.** A candidate is any box touching an already placed box of the same group without
   overlapping any box of the floor. The candidate with the lowest cost wins. The cost increases
   with: the distance to each connected room on the same floor it does not touch; the distance from
   the cells of connected rooms on lower floors, so a staircase lines up across floors; the angle
   between its direction from the group's starting room and the room's preferred direction; its
   distance from that starting room; and the growth of the group's bounding box. Ties go to the
   smaller `y`, then the smaller `x`. The weights are core constants, frozen per core version and
   covered by fixture tests (§16).
9. **Separate groups.** A group without pinned rooms, other than the floor's first, is laid out on
   its own and then moved as one block beside the boxes already on the floor, with one empty cell
   between them. It goes on the side of the group's preferred direction (the sum of its rooms'
   preferred directions, by its dominant axis), or below when that sum is zero or the axes tie. It
   is aligned with the left edge (above or below) or the top edge (left or right) of the boxes
   already placed. Separation shows that no passage joins the groups; an administrator may still
   drag a box against another, which is an ordinary shared wall.
10. **Exterior rooms.** An exterior room is a strip outside the bounding box of the interior boxes,
   on the side most of its connecting openings face. A diagonal orientation counts for its top/bottom
   component, and ties go bottom, top, right, left. The strip spans the connected rooms' extent. An
   exterior room with no connecting opening sits below the interior boxes. Several strips on one
   side are ordered along it by the position of their connected rooms (left to right, top to
   bottom; ties by `room_id`); a strip that would overlap an earlier one moves one band further from
   the house. An exterior room connected on several sides (a balcony around a corner) is one strip
   on the side with most of its openings. Exterior strips are never pinned or dragged.

The proposal never moves a pinned room.

### 9.4 Up direction

The suggested up direction is the one among the eight `CompassOrientation` values that puts the most
oriented openings on a full side (a non-diagonal map orientation). Ties go to `north`, then clockwise.
A house whose facades face NE/SE/SW/NW is therefore drawn with `northeast` at the top without any
input. With `up=None` the map follows the suggestion, which updates when openings change. An
administrator can choose another direction in 45° steps or return to the suggestion. Changing the up
direction clears the placements of every floor, after a warning in the editor, because the
direction is installation-wide and every opening changes side. The compass and the sun direction rotate with it.

### 9.5 Opening placement

Derived at render time from the current boxes:

- A passable opening between two interior rooms whose boxes share a wall is centered on the shared
  segment.
- An opening to `outside` or to an exterior room, with an orientation, is placed on the side of its
  map orientation. For a diagonal, the side whose wall still has an exterior stretch is used,
  top/bottom first. It is placed on the longest stretch of that side not shared with another interior
  box. Without an orientation, it goes on the side with the longest exterior stretch (top, right,
  bottom, left on ties).
- A passable opening between rooms on the same floor whose boxes do not touch is placed on the side
  facing the other room, with a dashed connector to it.
- An opening to a room on another floor is placed on the side with the longest stretch not shared
  with another interior box (top, right, bottom, left on ties), with its floor badge and no
  connector.
- Several openings on the same stretch are spread evenly in `opening_id` order.

### 9.6 Map checks

Administrators see map checks in the editor and on the Overview. Map checks are presentation
diagnostics: they never change `Topology`, create a fact or block an apply.

- "Not adjacent": a passable opening drawn with a connector.
- "Faces another room": an oriented opening with an exterior side that has no exterior stretch.
- "Orientation missing": the floor has exterior-facing openings without `orientation`, so the map is
  approximate. It links to the opening in the House section, with the hint to read the direction on
  a phone compass while looking out, or on a north-up satellite map.
- "Placement ignored": a stored placement dropped by §9.2.
- "Not connected": an interior room with no passable opening to any other room, on any floor. It
  links to the room's openings in the House section. It is not an error (a garage reached only from
  outside is valid), so an administrator can dismiss it per room (`unconnected_ok`); it reappears
  if the room is recreated.

### 9.7 Overlays

Live state comes through Layer 0 committed-state observers (§10.3). The map never polls. Rendering
is keyed by an Actuator channel's `channel_kind` and a Sensor's `fact_type`, never by an HA domain
guessed from the entity. A kind with no map rendering shows HA's state icon for its entity. Colors
follow the HA theme, and animation stops under `prefers-reduced-motion`. Initial V3 renderings:

- **Room.** Occupancy fill from Layer 4 room occupancy (occupied, vacant, hatched when unavailable),
  activity badges. The header shows house occupancy to every viewer and household presence only to
  residents (CA4-120).
- **Light.** A glow in the light's color and brightness when those facets are registered, otherwise
  on/off. The glow is stronger after dark.
- **Cover on an opening.** A band on the opening proportional to the closed fraction, marked while
  moving. An awning extends outside the wall in proportion to its extension.
- **Opening state.** A door leaf or window sash drawn open from the registered opening Sensor or
  Actuator channel.
- **Climate.** Current temperature, with heating or cooling marked.
- **Fan and media.** Spinning blades and a playback indicator.
- **Sun.** When the core solar-geometry Sensors are staged (Layer 2 §3.6) and the sun is above the
  horizon: a light patch through each exterior-facing window or door-window whose orientation is
  within 80° of the solar azimuth, attenuated by its cover and awning, plus a sun marker in the
  azimuth's direction. Without those Sensors there is no sun overlay; the map never reads `sun.sun`
  itself.
- **Automations.** A badge per room: active, blocked or held with the reason. A tap opens §8.

### 9.8 Device control from the map

The map is also a convenient control surface, built on Home Assistant's own controls:

- **Tap** toggles a light, fan or media device, and opens or closes a cover on a `window` or
  `door_window` opening.
- **Long press, secondary click or the details button** opens HA's standard more-info dialog for the
  entity.
- **Never on tap:** locks, covers on a `door` opening (garage door, gate), climate and every other
  kind open the more-info dialog only.

The panel calls the HA service through the frontend's HA connection **as the signed-in HA user**,
with HA's own permissions. This is the one panel action that does not go through Heima's backend.
It is neither a `heima/v3/` command nor a Heima `ApplyStep`, and no Heima authority or consent check
applies. It is an ordinary use of HA controls, not a Heima action: the apply plan remains the only
channel through which Heima acts on HA. Heima observes the resulting state like any other control
use (Layer 0 §6). If it diverges from a current Reaction target, the hold follows Layer 0 §6, and
the map shows the held automation with its §8 explanation. That explanation states only the origin
Layer 0 verified and its coarse `manual_actor`; it never claims more about who acted. Device control is unavailable in edit mode.

### 9.8.1 Control scope (CA4-125)

Which rooms a viewer may control from the map is resolved per tap, from the most specific to the most
general:

1. the card's `control_rooms`, when set (§9.14);
2. otherwise the user's explicit `UserControlScope`, when an administrator set one;
3. otherwise, for a user whose Person is a `guest` or a device account with no Person, while
   `household.guest_stay` is active: the stay's `guest_room_ids` (Layer 2 §2.9);
4. otherwise every room.

```python
@dataclass(frozen=True)
class UserControlScope:
    ha_user_id: str
    room_ids: tuple[str, ...]        # canonical order; rooms this user may control from the map
    revision: int
```

`UserControlScope` is Layer-8 presentation data, saved at once with a revision check by an
administrator only (`map/set_user_scope`), outside the composed generation; a removed room is
dropped. A room outside the scope is shown but a tap or long press does nothing, as with
`control_rooms`. The scope is never a security boundary (§9.14): Home Assistant lets the same user
control the entity elsewhere.

### 9.9 Editing the layout

Administrators edit in an explicit edit mode:

- drag a box to another free position, snapped to the grid;
- resize a box from its right edge, bottom edge or corner, from 1×1 up to 4×3;
- rotate the up direction by 45°, or return to the suggested direction;
- reset the current floor to the automatic proposal (clears its placements);
- undo the previous edit (Ctrl/⌘+Z included), at least 50 steps, for the current edit session;
- save or cancel.

A selected box also has buttons that move it by one cell and change its width or height by one
cell, so that every edit has a single-pointer alternative to dragging (§9.13).

A move or resize onto another box is refused. Edits stay local until **Save**, which sends the whole
layout in one `map/save_layout` command carrying the `revision` it was based on. Every room box
present at save becomes a placement. A save based on a stale revision is rejected without change,
and the editor reloads the current layout. Saving is an immediate action without a consequence
dialog, because it changes presentation only (§6.1). It never enters the change set and has no
impact preview. Undo is client-side and ends with the edit session.

### 9.10 Roles

Residents see the same map and overlays and may use §9.8 within their HA permissions. Text is in
plain language, without identifiers or reason codes, and with no edit mode and no map checks. A user
with no role (§4) sees the map in public text (§4.1); tapping an automation badge shows its short
public reason but opens no explanation.
Administrators additionally see entity ids and reason codes in details, map checks and the editor.

### 9.11 Rationale and deferred refinements (non-normative)

Why the main choices were made (CA4-103/104/105):

- **Schematic, not a plan.** No smart-home product derives a map from a room graph; all start from
  a supplied or scanned plan. An uploaded plan costs asset storage and SVG sanitization and still
  needs every room placed by hand, while editable boxes reach a recognizable map with less work.
- **Grid boxes, not a generated floor plan.** Floor-plan generation (rectangular duals) needs a
  triangulated planar adjacency graph; a door graph is nearly a tree and says nothing about shared
  walls. A coarse grid is deterministic, testable and easy to correct by hand.
- **Orientation as a preference, up direction in 45° steps.** Houses are rarely aligned to north,
  and opening orientations are 45° steps anyway. Arbitrary angles would skew boxes and text.
- **Exterior rooms as strips.** They are not enclosed; keeping them outside the boxes keeps the
  interior perimeter readable.
- **Separate groups with a gap.** Touching boxes read as connected rooms; a gap avoids a false
  contiguity without forbidding the administrator from closing it.
- **Device control through HA.** The apply plan stays Heima's only channel; HA's services,
  permissions and more-info dialog already exist. Security-relevant kinds never act on a tap.
- **Explicit save and local undo.** The layout is presentation only, so it needs no change set or
  impact preview; the revision check covers two administrators editing at once.
- **Overlays by channel kind and fact type; sun only from the core solar Sensors.** The panel shows
  what the owning layers hold and never guesses from an HA domain or reads HA state outside them.
- **`passage` instead of `stairs`/`elevator`.** No consumer distinguishes them; one doorless
  passable type covers archways, open plans and open staircases. One floor per room for the same
  reason: a floor span would serve only the map.

Deferred refinements, to reconsider after Initial V3 or when real houses show the need:

- half-cell granularity and resizing from the left or top edge;
- L-shaped or other non-rectangular rooms, and exterior strips that wrap a corner;
- rooms spanning several floors (stairwells, double-height spaces);
- an administrator override of an opening's position along its wall;
- an uploaded real plan as an optional background;
- tuning the proposal weights against a corpus of real topologies;
- no map topic remains under discussion: the accessible list alternative is §9.12 (CA4-111), pan
  and zoom are §9.13 (CA4-112), the Lovelace card is §9.14 (CA4-113) and the map check in the guided
  first start is §11 (CA4-114).


### 9.12 List view (CA4-111)

A button, reachable by keyboard, switches the map to an equivalent list: per floor, each room with
its occupancy, activities, devices with their state, openings with their state and automations with
their badge reason. The same §9.8 controls are available on each device, with the same rules (tap
toggles only the allowed kinds; locks, door covers and climate open HA's more-info). The list is the
screen-reader and keyboard path for the map. It is also offered on very narrow screens. It has no
layout editor; editing stays in the map (§9.9).

### 9.13 Pan and zoom (CA4-112)

The map scrolls and zooms inside its own frame (§5.3):

- **Initial view.** The current floor fits the frame's width. The scale never drops below the one
  that keeps device targets inside boxes at 44×44 CSS pixels; a floor that fits only at a smaller
  scale stays at that minimum and pans inside the frame.
- **Gestures.** A pinch zooms. One finger pans only when the map is zoomed beyond its initial view;
  at the initial view the gesture scrolls the page, so the map never traps page scrolling. Double tap
  does not zoom, so the §9.8 tap is not delayed.
- **Buttons and keyboard.** Zoom in, zoom out and fit buttons are always visible. With focus on the
  map, arrow keys pan and +/− zoom. With a mouse, Ctrl/⌘+wheel or a trackpad pinch zooms; the wheel
  alone scrolls the page.
- **Range.** From the fitted view to 3×. Below a threshold scale, device groups show only their glyph
  and count. Text stays upright at every scale.
- **Edit mode.** Dragging a selected box moves it; dragging empty space pans. A selected box has
  44-pixel resize handles and the §9.9 move and size buttons.
- **View state.** Zoom and pan are local to the client: not part of `HouseMapLayout`, the address
  (§5.1) or the revision. Switching floor returns to the fitted view. A floor badge (§9.1) or an
  address that names a room centers the view on that room.
- **Motion.** Under `prefers-reduced-motion`, pan and zoom changes jump without animation.

### 9.14 Lovelace card (CA4-113)

The map is also a Lovelace card, `custom:heima-map-card`, for dashboards and wall tablets. It is
shipped in the integration's frontend build and registered by the integration as a frontend module,
so no manual resource step is needed. It is the same component as the Overview map, not a second
map: rendering, overlays (§9.7), floor badges, pan and zoom (§9.13), the list view (§9.12) and
device control (§9.8) are identical.

- **Access.** Any authenticated HA user, as for the map in the panel (§4).
- **Content.** The map only: no editor, map checks, items to do, notifications or identifiers, except
  the house banner below. An automation badge shows its short plain-language reason; its full "Why?"
  link opens the panel address (§5.1) and works only for a viewer with a role.
- **House banner (CA4-124).** The card shows the open items of the Layer-6 `house` audience (Layer 6
  §5.2), for example "close the windows: it is warmer outside", to any viewer: their content is safe
  for anyone present. A banner has no answer buttons; closing it hides it on that card only, with no
  effect on Heima, and it disappears when its item closes. The panel's Overview shows the same items
  to viewers with a role.
- **Options**, set in HA's visual card editor:
  - `floor`: the floor shown at load and after an idle reset; the lowest floor by default. Floor
    tabs stay available.
  - `controls`: `true` by default; `false` makes the card view only.
  - `control_rooms`: optional list of `room_id`s chosen by name. When set, §9.8 control works only
    on devices drawn in those rooms or on their openings; everything else is shown but neither a
    tap nor a long press does anything.
  - `idle_reset`: seconds without interaction after which the card returns to `floor` and the
    fitted view; off by default.
- **Scope is not a security boundary.** HA has no per-entity permissions, so the card's HA user can
  control the same entities elsewhere in HA. `control_rooms` restricts only what the card offers; it
  is effective on a tablet locked to one dashboard, for example a guest-room tablet. It is
  configured by whoever edits the dashboard, an HA administrator.
- **Unknown references.** A `floor` or `control_rooms` entry that no longer exists is ignored, and
  the card editor flags it.
- **Size and accessibility.** The card fills its area and follows HA's sections grid; §5.3 applies.
- **Continuity.** On websocket reconnection the card re-reads `overview` and resubscribes. §5.2
  states show as one compact line inside the card, in public text (§4.1). A layout saved in the panel
  reaches open cards and panels through `subscribe` as a new `revision`.

## 10. HA entities published by Heima (L8-C6)

### 10.1 Contract

These are new entities created by Heima for its conclusions, distinct from the user's own entities
that Heima reads (Sensors) and commands (Actuators). They are read-only: Heima publishes no
`select`, `switch` or `number`.

| Entity | HA platform / class | Source | Default |
|---|---|---|---|
| House occupancy | `binary_sensor` / occupancy | Layer 4 `occupancy@casa` (anyone inside) | enabled |
| Household presence | `binary_sensor` / presence | Layer 4 `presence@casa` (any resident home) | enabled |
| Guest stay | `binary_sensor` (state from field `active`), attribute `guest_room_ids` | Layer 2 `household.guest_stay`, schema `household.guest_stay.v1` | enabled |
| Planned absence | `binary_sensor` (state from field `active`), attributes `end`, `end_beyond_horizon` | Layer 2 `household.planned_absence`, schema `household.planned_absence.v1` | enabled |
| Room occupancy (one per room with an occupancy resolver) | `binary_sensor` / occupancy | Layer 4 room occupancy | enabled |
| Activity (one per activity resolver: scope × `activity_id`) | `binary_sensor` | Layer 4 `activity.<activity_id>` | enabled |
| Automation state (one per Reaction) | `sensor` / enum: `automatic`, `trial`, `awaiting_consent`, `blocked`, `invalid` | Layer 5 mode and current block | diagnostic, disabled |
| Pending items | `sensor` / count, attributes `proposals`, `requests` | Layer 5 and Layer 0 (§10.3) | enabled |
| Heima health | `sensor` / enum: `ok`, `degraded`, `error` | Layer 0 health | enabled |

### 10.2 Rules

- Unique ids derive from Heima identities (room id, resolver id, reaction id); names are the
  effective names of Layer 2 §2.7 combined through translation keys, so renames propagate. An activity entity's name combines its
  scope name with the translated activity label.
- A fact-backed entity is `unavailable` whenever its Heima fact is unavailable, with one declared
  exception: an activity entity is `on` when its claim is `active` and `off` otherwise, including
  `available=False`. Activities are independent claims (Layer 4 §3.1), so each has its own entity
  and none is merged into a per-room value. A `positive_only` profile publishes `available=False`
  for "no positive evidence" (Layer 4 §9.4); `off` therefore means "not detected now", the HA
  convention for detection sensors, never "proven inactive". A future `bipolar` profile declares its
  own mapping when reviewed; a projection-backed
  entity (§10.3) is `unavailable` until its projection is rebuilt after start. None shows a stale
  value.
- Attributes contain closed fields only (for example the block reason code), never free text or a
  person's identity. States and attributes use HA entity translations (§12).
- An entity is created when its object is committed and removed from HA's entity registry when
  its object is removed.
- No per-person entity: HA's `person.*` exists and V3 has no per-person state.

### 10.3 Feeding

Entities and map overlays that mirror a state fact (presence, occupancy, activity, Actuator
channel and opening state) are fed by Layer 0 committed-state observers (§4.8), whose subscriptions
Layer 8 derives from the active composed generation and re-declares at each generation swap.
Updates are asynchronous after the cycle commit and coalesced; nothing polls and nothing runs in
the cycle.

Automation state, pending items and Heima health are not state facts. Layer 8 keeps them in
in-memory projections fed by typed changes their owners already produce off the hot path, handed
read-only to Layer 8 as an additional consumer:

| Projection | Inputs |
|---|---|
| Automation state | Layer 5 authority transitions (mode), the active composed generation (catalog entries, and `configuration_invalid` from each commit's invalidated dependents), Layer-6 availability tracker episodes (block and reason) |
| Pending items | Layer 5 proposal-review, consent and advisory occurrences, Layer 0 recovery-confirmation occurrences |
| Heima health | Layer 0 runtime-error occurrences (§10.1), health snapshots, degradation-diagnostic changes (Layer 0 §9 `DegradationCode`) and recovery-state changes (§5.2) |
| House banner | Layer 6 `house` item phases (Layer 6 §5.2): an opening phase adds the item, its closing phase removes it (§9.14) |

Health is `error` while Layer 0's runtime error condition holds (Layer 0 §10.1: no active manifest,
or failing durable writes), the same predicate as the `system.health` notification; `degraded` when any Layer 0 §9 degradation diagnostic is active, `ok` otherwise. The recovery state is not a degradation diagnostic: it drives its own panel states (§5.2) and never changes the health value (CA4-236). At process start every
projection is rebuilt from the owners' current state (authority projection, open proposals and
requests, current diagnostics), so nothing is persisted and nothing polls.

## 11. First start (L8-C8)

The config flow creates the integration only. On first opening, the panel runs a guided procedure:
rooms → topology → map check → goals → other devices → people and notifications, using the
configuration suggestions of §6.5 in the rooms, topology, goals and devices steps (CA4-229). The
administrator first says what Heima should do, then sees only the devices that this needs:

- **Goals.** For each Room, the step lists the goals offered for it (§6.5 "Goal device needs").
  Choosing one opens the goal flow (§5.6 V3, CA4-245) with the Room as subject; its need steps offer
  the suggestion cards of each need (`goals/list`, §13) and "Create from an HA entity" (§6.6), and its
  Conditions step the guard-profile bindings. "Add to changes" in its Review returns to this step. The
  devices, their Fusion rules and the Reaction are edits of one change set with one preview and
  one apply; nothing is created without apply. The administrator may stage several goals for
  several Rooms before applying, or skip the step.
- **Other devices.** Every other device suggestion is listed by Room, closed, with its count, its
  multiple selection and "Dismiss all" (§6.5 "Presentation by Room"); nothing in it is required.

Each step is an ordinary change set with its preview. Applied steps stay applied; on return the
procedure derives its progress from what is configured, so only the unapplied edits of the current step can be lost.
The goals step is passed once a Reaction is configured; before that, "Skip" moves to the next step
for the current visit only.
Progress per step (CA4-245 amendment 17): the rooms step is passed once a Room is configured; the
topology step once an Opening is configured; the map check as stated below. The other devices step
is passed once a Sensor, an Actuator or a Fusion rule is configured; before that, "Continue" moves
to the next step for the current visit only. The people and notifications step is passed once a
Person is configured; it also offers the notification recipient form, which is not required
(Layer 6 fallback delivery reaches administrators without a recipient). The procedure ends when
every step is passed.
No step asks for an occupancy rule or an occupancy resolver: the core generates each Room's rule
from its evidence Sensors (Layer 2 §2.6.1, CA4-196), the casa rule from Rooms, casa Sensors and People
(Layer 2 §2.8.2, CA4-194), and their `room_occupancy`/`casa_occupancy` resolvers (Layer 4 §9.1).
The Devices page lists each generated rule read-only, with its derived inputs, and only its `stability`
editable; a Room whose evidence Sensors cannot confirm occupancy shows that diagnostic there.
Understanding lists the generated resolvers read-only, with only a room resolver's optional indirect
binding editable. No step asks for a learning definition either: the core derives the Initial-V3
learning instances from Rooms and Actuators (Layer 3 §4.1.3, CA4-199). Learning lists each derived
instance read-only, with only its exposed parameters and enabled state editable.

**Map check (CA4-114).** After topology, the procedure shows the house map so the administrator can
see whether Heima understood the house before devices and automations depend on it:

- The map is the §9.3 proposal over the active generation, with the §9.4 suggested up direction,
  all floors available. Topology is already applied at this point; no staged composition is drawn.
- The §9.6 map checks are listed at the top. Each has a "Fix" link that opens the topology step's
  form inside the procedure; the fix is an ordinary change set, and the map redraws after its apply.
- Three plain-language prompts guide the look: whether the floors are right, whether connected rooms
  touch, and whether exterior windows are on the right sides. They are help text and record nothing.
- The layout editor (§9.9) is available but optional.
- The step never blocks: map checks block nothing (§9.6), and "Continue" and "Skip" are always
  available.
- The step has no configuration of its own. It is shown when topology is applied and no device is
  registered yet; once a device is registered, the procedure treats it as passed. After the first
  start the same view stays at `/heima/house/map`.

V2 cutover follows Layer 2 §1.1 unchanged: nothing is imported, and the panel never reads,
displays or interprets a V2 export.

## 12. Languages and terminology (L8-C7)

- No user-facing string in any language is hard-coded. Panel text, Layer-6 templates, HA entity
  names and states, explanation sentences and error messages use translation keys; a `StagingError`
  renders as `staging_error.<code>` with its `params` (CA4-180).
- English is the source locale. Each locale is a resource file; Initial V3 ships `en` and `it`.
  A missing locale or key falls back to `en`. A new country needs a resource file, not code.
- The panel follows the HA user's language; notifications follow §8.2 of Layer 6.
- Dates, times, numbers and units follow the viewer's locale and HA's unit system; instants are
  converted from UTC only here (Layer 0 §3).
- One core glossary defines each canonical term once as a translation key ("automation", "trial"
  for `notification_only`, "block" for a suppression, …), shared by panel, templates, entities and
  user documentation. Internal concepts (generation, binding, envelope) never appear in resident
  views and appear in administrator views only with their glossary explanation.
- Each closed-vocabulary `choice` value of §6.6, each variant and each purpose template has a
  translation key and, where it is an internal concept, a glossary explanation; the canonical value
  is never the visible label alone. A choice that references Heima objects is labeled by the
  objects' names instead (§6.6 "Labels", CA4-216).
- Extension names, descriptions, parameter labels and input-slot labels are translation keys in the
  Layer-8 resources, keyed by `extension_id`, slot id and parameter name; a blueprint carries no
  user-facing text (Layer 7 §3).
- Each registered Reaction descriptor's label is the key `reaction_descriptor.<reaction_descriptor_id>.label`
  in these core resources, versioned with the core (CA4-164). A resource test fails unless every
  registered descriptor has a non-empty label in every shipped locale and labels are unique within
  each locale, so distinct descriptors never render the same composed name.
- A test fails if a user-facing literal string exists outside the translation resources.

## 13. Backend contract

**Frontend technology (L8-C9).** The panel is a Lit web component, the same base as HA's own
frontend, registered as an HA custom panel and served by the integration with its build included
in the package. It loads no library from an external CDN and does not reuse the V2 panel code.
The integration also registers the map card (§9.14) from the same build.

- The panel talks to Heima through HA's websocket API with typed commands and queries; every
  message carries the authenticated HA user, which §4 resolves. Map device control (§9.8) instead
  calls HA services and opens HA's more-info dialog through the frontend's HA connection.
- Queries: current state from the in-memory current index; history, timelines, diffs and
  explanations as bounded slow-path queries with explicit time windows and pagination.
- Commands: configuration (§6) through Layer 0 §4.7; governance through Layer 5's common command
  surface (Layer 5 §4.2), whose typed `GovernanceCommandResult` and closed codes Layer 8 renders,
  and Layer 3's signal-adoption transitions (Layer 3 §4.9);
  answers through Layer 0's response ingress (§5.1.3) with the HA user, exactly like a button press;
  finding acknowledgement as Layer-8 view state (Layer 3 §6.1.1); house-map layout (§9).
- Every command carries an `operation_id`; exact retries return the first result.
- **Active generation in object queries (CA4-167).** Every `objects/list` and `objects/get` result
  carries `composed_generation_id: str | None`, the generation it was read from, or `None` when no
  manifest is active. The panel uses it as the change set's base. With no manifest, `objects/list`
  returns no objects and `objects/get` returns its ordinary "object not found" result; the null
  `composed_generation_id` alone distinguishes "not set up yet" from an object absent from an active
  generation. No new error code exists for this case.
- **Active generation in the session (CA4-178).** The `session` result also carries
  `composed_generation_id: str | None` with the same meaning, so a user with no role, who cannot
  call `objects/*`, still learns whether Heima is set up. At first start no Person exists, so no
  user is a `resident`: every non-administrator gets the §5.2 "not set up yet" notice in the
  public register, and administrators get "Start setup". It reveals only whether a configuration
  is active, which §5.2 already shows to everyone.
- **Served panel bundle in the session (CA4-206).** The `session` result also carries
  `panel_bundle_id: str`, the id of the panel bundle the integration serves (§14.2). It reveals
  only which panel build is served, which the served bundle itself already reveals to every HA user.

Message catalog (websocket type prefix `heima/v3/`); "admin" and "resident" are the §4 roles:

| Message | Kind | Roles | Owner path |
|---|---|---|---|
| `session` | query | any HA user | §4 principal and roles; active `composed_generation_id` (CA4-178); served `panel_bundle_id` (CA4-206) |
| `system/info` | query | admin | §14.2 build and runtime info (CA4-206) |
| `system/health` | query | admin | §14.3 health state, runtime error causes and active degradation codes (CA4-240) |
| `overview` | query | any HA user (map part only without a role) | map layout and derived proposal, automation state (CA4-184; administrator preconditions CA4-190), consent authority (admin, CA4-190), pending items (role-filtered), house avatar `{state, season}` filtered by §5.5 (CA4-189) |
| `objects/list`, `objects/get` | query | admin | active generation, per `object_kind`; definitions in the §6.2 encoding (CA4-193); `editable_fields` per object (CA4-203); `used_by` reaction ids for a guard profile (CA4-207) and for an Actuator, the Reactions whose current configuration generation names it in a member (CA4-245) |
| `extensions/catalog` | query | admin | Layer 7 §3 registered blueprints: roles, input slots, claims, parameter schema |
| `change_set/validate_edit` | query | admin | owning layer's staging validator; for a Reaction, `required_guard_capabilities` and `permitted_guard_capabilities` (§6.2, CA4-245) |
| `change_set/preview` | query | admin | Layer 0 §4.7 staging |
| `change_set/apply` | command | admin | Layer 0 §4.7 commit |
| `history/list`, `history/diff` | query | admin | Layer 0 manifests and generations, Layer 5 transitions, Layer 3 signal-artifact adoption and learning lifecycle transitions |
| `history/restore` | query | admin | builds a change set (§7), applies nothing |
| `explain` | query | admin, resident | §8 (resident rendering for residents) |
| `notifications/history` | query | admin, resident | Layer 6 facts, audience-filtered for residents |
| `notifications/set_preferences` | command | admin (any recipient), resident (own recipient only) | Layer 6 §5.4, rejected on a stale `revision` |
| `household/declare` | command | admin, resident | Layer 2 §2.9 `HouseholdDeclaration` (starts now; `end` required for a planned absence), saved at once |
| `household/end` | command | admin, resident | Layer 2 §2.9, ends one active declaration; rejected on a stale `revision` |
| `todo` | query | resident | pending-items projection for the resident's audiences; consent requests per CA4-183 |
| `requests/answer` | command | admin, resident (the owner's admitted actors and own checks apply: a non-resident administrator only where the owner admits `admin`, Layer 0 §5.1.3) | Layer 0 response ingress |
| `reactions/promote`, `reactions/disable`, `reactions/set_adoption_mode` | command | admin | Layer 5 §4.2 |
| `learning/adopt_serving_artifact`, `learning/set_serving_adoption_mode` | command | admin | Layer 3 §4.9 "Layer-2 serving roles" (CA4-222): initial adoption with mode and bounds, later `pinned` revision, mode change |
| `learning/promote_signal`, `learning/adopt_signal_artifact`, `learning/set_signal_adoption_mode` | command | admin | Layer 3 §4.9 (initial `live_signal_eligible` promotion, `adopt_pinned_signal_artifact`, `set_signal_artifact_adoption_mode`) |
| `learning/set_lifecycle_stage` | command | admin | Layer 3 §4.7 (`set_learning_lifecycle_stage`: enter shadow, promote to `proposal_eligible`, rollback, disable) |
| `reactions/set_consent` | command | resident with consent authority | Layer 5 §4.2 |
| `consent_authority/stage` | command | admin | Layer 5 §4.2 |
| `reactions/descriptors` | query | admin | Layer 5 registered descriptors with an `admin_direct` authoring mode (CA4-182) |
| `proposals/review` | command | admin | Layer 5 §4.2 |
| `findings/acknowledge` | command | admin | Layer-8 view state |
| `suggestions/list` | query | admin | §6.5, computed from the active generation and HA registries; each device suggestion carries its group `room_id` or `None` (CA4-229) |
| `goals/list` | query | admin | §6.5 the goals offered for one `room_id` over the active generation and an optional `change_set`, with their needs (CA4-229) |
| `forms/schema` | query | admin | §6.6 `FormSchema` for one `object_kind`, from the owning layers' contracts and core registries and the active generation's ids |
| `forms/template_prefill` | query | admin | §6.6 the prefill of one purpose template for one HA entity, or `template_not_applicable` (CA4-215) |
| `suggestions/dismiss`, `suggestions/restore` | command | admin | Layer-8 view state (§6.5) |
| `map/save_layout` | command | admin | §9.9, rejected on a stale `revision` |
| `map/set_user_scope` | command | admin | §9.8.1 `UserControlScope`, rejected on a stale `revision` |
| `diagnostics` | query | admin | §14; optional `window` (`24h`, `7d`) returns the §14.1 file |
| `subscribe` | subscription | any HA user (map overlays, layout revisions and open `house` items only without a role) | live updates of §10.3, map layout revisions and the house banner (§9.14), role-filtered |
- **Reaction descriptors (CA4-182).** `reactions/descriptors` returns, for each registered
  descriptor whose `authoring_modes` contain `admin_direct`, its `reaction_descriptor_id`,
  `version`, label key (§12), `requires_household_consent`, `direct_guard_contract`,
  `permitted_direct_envelope`, `optional_direct_axes` (CA4-247: each with its `slot_id`, its
  partition's buckets, their label keys, the legal subject scopes and its producer requirement),
  `legal_action_intents`, `delay_timer_paths` and
  `max_actuation_members` (Layer 5 §3 `RegisteredReactionDescriptor`). Admin-direct forms are built from it; the panel holds no
  copy of a descriptor. It also returns `single_member_timing_paths` (CA4-244): the
  `delay_timer_paths` keys whose path accepts one Actuator-channel member only (Initial V3:
  `room_vacancy_return_delay`, Layer 5 §7.0.4), derived from the descriptor version. Each descriptor also carries `member_channel_pairs` (CA4-231): one entry per
  `legal_action_intents` value, mapping the intent to the list of
  `{channel_kind, actuation_adapter_id}` pairs that the core translation table (Layer 5 §6.0)
  indexes for it, in `(channel_kind, actuation_adapter_id)` order, or to an empty list when the
  table has no entry for it. It is derived from the table at each request, the same source as the
  channel needs of `goals/list`; the panel holds no copy of the table (§6.6 "Actuator channel
  fields").
- **Goals (CA4-229).** `goals/list` (`room_id`, optional `change_set`) returns, in
  `reaction_descriptor_id` order, each goal offered for that Room by the §6.5 "Goal device needs"
  rule, over the active generation plus the change set's pending edits (§6.2 "Active or pending
  `add`", CA4-230): its
  `reaction_descriptor_id`, `version` and label key, its channel needs and its
  `required_guard_bindings` (§6.5 "Goal guard profile", CA4-239). It also returns, for
  each pending `add` of a Reaction in the change set whose subject is that Room, the needs of its
  current fields: one channel need per member intent and one generated-producer need per trigger or
  input on a core-generated fact. The query does not stage these Reactions, because their fields
  may still be empty decisions (CA4-230). It reads only the fields the needs derive from: a member
  whose `action_intent` is a string gives a channel need; a trigger or input that is an object
  whose `fact_type` a core-generated rule produces gives a generated-producer need; a Reaction whose
  `subject` is not an object naming that Room is not listed. A field that is `null`, absent or of
  another type gives no need, and the query reports no error for it: its staging errors come from
  `change_set/validate_edit` and preview (§6.2, §6.3). A need is
  `{kind: "channel" | "generated_producer", met, suggestion_keys, template_ids}`, with
  `actuation_adapter_ids` for a channel need and the produced `FactRef` for a generated-producer
  need; `met` is true when an active object or pending `add` meets it, and `suggestion_keys` and
  `template_ids` name the §6.5 suggestions and §6.6 purpose templates that offer it. Producer needs
  are not listed: they are the `ProducerRequirement`s of the form's fields and, when unmet, the
  change set's `producer_requirement` suggestions. A `room_id` that names
  no Room, active or pending `add`, returns the ordinary "not found" result, as `objects/get` does.
  The query is computed on demand and stores nothing.
- **Consent requests in `todo` (CA4-183).** For a resident whose Person is in
  `HouseholdConsentAuthority` (Layer 5 §7.1.1), `todo` lists each current Reaction whose
  authority projection is `authorized_awaiting_household_consent` as
  `{kind: "consent_request", reaction_id, display_name, configuration_generation_id,
  authority_transition_id}`, the exact preconditions of `reactions/set_consent`. A resident
  without consent authority gets none of these items.
- **Automations in `overview` (CA4-184).** The `overview` automations part lists each current
  Reaction as `{reaction_id, display_name, mode}` (`mode` from the Layer 5 authority projection) to
  administrators and residents. For a resident whose Person is in `HouseholdConsentAuthority`,
  each Reaction with `household_consent=True` also carries `configuration_generation_id` and
  `authority_transition_id`, the preconditions of a `reactions/set_consent` revocation. Every
  automations item also carries the Reaction's catalog `group_label` and `group_key`, the Layer 5
  §4.2 group comparison key (trimmed, Unicode NFC, case-folded; `None` when `group_label` is
  `None`), so the panel shows groups (§6.1) to every role that receives automations and never
  re-implements the comparison (CA4-219). A user with no role gets no automations part (only the
  map, §4).
- **Administrator preconditions in `overview` (CA4-190).** For an administrator, each automations
  item also carries `configuration_generation_id` and `authority_transition_id` (`None` as the
  empty-current sentinel when the Reaction has no authority transition yet), the exact
  preconditions of `reactions/promote` and `reactions/disable` (Layer 5 §4.2 commands 4 and 6). An
  administrator also gets a `consent_authority` part with the preconditions of
  `consent_authority/stage` (command 7): `authority_generation_id` (`None` before the first
  staging), the complete current `person_ids` list (`ha_person_id`s, Layer 5 §7.1.1) and
  `current_grants`, one `{reaction_id, configuration_generation_id, granted_by, granted_by_person_id}`
  per Reaction whose current authority projection has `household_consent=True`: `granted_by` is the
  granting transition's `actor_ref`, the key of a disposition, and `granted_by_person_id` the
  authority Person whose `ha_user_id` it is (`None` when no current authority Person has it). The
  panel derives the required dispositions of a removal from it; Layer 5 still validates them. A
  resident without the administrator role gets neither addition; a user with no role gets no
  automations or authority part. Updates come through `subscribe` (§10.3); no command is added.
- Live updates to an open panel come from committed-state observers and the in-memory projections
  of §10.3, pushed over an HA websocket subscription; never polling.

## 14. Diagnostics

The System section renders, read-only, the diagnostics every layer already exposes (Layer 0 §10
and each layer's own): timing, observation continuity, recovery, holds (no manual release exists),
retry queue, committed-state observers, generation and impact history, learning and artifact state,
extension instances (runtime state, failures, cost, class share, deferrals; Layer 7 §8, Layer 3
§5.3.1) with the health-baseline age and forced calibration windows (Layer 3 §5.3.2),
notification delivery, and the evidence Sensor health ratios with each Room's continued share
(Layer 2 §2.6.2, CA4-204). It also shows Layer 8's own counters: rejected commands by reason, preview
and apply outcomes, rebases and conflicts, published entities and their availability. System → Info
shows which code and configuration are running (§14.2).

### 14.1 Downloadable diagnostics (CA4-115)

An administrator can download the diagnostics as one JSON file, to inspect it or hand it to a
developer or a script.

- **Entry points.** A "Download" button in System and HA's standard "Download diagnostics" on the
  integration use the same builder. In the panel it is the `diagnostics` query with a `window`
  parameter; HA's download passes none and uses the default.
- **Content.** `schema: "heima_diagnostics_v1"`, `generated_at`, and one section per owner:
  - versions: the §14.2 `versions` section, from the same builder;
  - the active composed generation id, its manifest and the full active configuration;
  - everything System renders: Layer 0 §10 and each layer's own diagnostics;
  - the health projection (§10.3) and the recovery state;
  - the map layout (§9.2);
  - within the window: decisions, apply outcomes, holds, runtime errors, availability episodes and
    rejected commands.

  Raw fact history and learning datasets are not included.
- **Window.** 24 hours by default, or 7 days from the System button.
- **Redaction.** Person names, HA user ids, notification recipient targets (phone numbers, email
  addresses, notify targets), coordinates and every secret are replaced by a pseudonym that is
  stable within the file, so the same value always maps to the same token and correlations survive.
  Every identifier that denotes a person — a Layer-6 `recipient_id`, a Layer-2 `ha_person_id`,
  including its occurrence as a suffix in a fact type such as `occupancy.evidence.person.<id>` and
  in any reference — takes the same stable pseudonym as that person, since such ids are usually
  names. The `entity_id` of the HA person entity that a Layer-2 Person reads also denotes that
  person and takes its pseudonym, keeping its domain (`person.<token>`) (CA4-232). Other Heima ids
  and HA `entity_id`s stay, because debugging needs them; inside Heima every
  identifier keeps its configured value. Sources already redacted by
  their owners (Layer 0 `FactSource`/`ApplyStepSource`, Layer 5 redacted snapshots) are copied as
  they are.
- **Bounds.** At most 5 MB. Only the windowed record lists (decisions, apply outcomes, holds,
  runtime errors, availability episodes, rejected commands) are truncated; every other section is
  bounded by its owner and is always complete. The windowed lists share in equal parts what the
  other sections leave of the 5 MB, and the part a list does not use goes in equal parts to the
  lists that need more; a list over its final share keeps its newest records and reports
  `truncated: {kept, dropped}`. If the other sections alone exceed 5 MB, every windowed list keeps
  no record and the file exceeds the cap (CA4-233). A section whose builder fails reports
  `section_error` with its reason, and the rest of the file is still produced. If the pseudonym
  mapping cannot be built, every section except `versions` and the health projection reports
  `section_error`, so no personal data leaves unredacted (CA4-233).
- **Availability.** A slow-path query, never in a cycle, administrators only. It works with health
  `error`, during recovery and without an active manifest. When the integration is not loaded,
  only HA's own logs remain.
- **Stability.** The file is the input for scripts and snapshot comparisons. New keys may be added
  within `heima_diagnostics_v1`; a change of meaning requires a new schema version.

### 14.2 Build and runtime info (CA4-206)

System → Info (`/heima/system/info`, query `system/info`) answers "which code and which
configuration are running?" after an update, without access to the Home Assistant host.

- **Build identity.**
  - `build_fingerprint`: a content hash of the integration package as loaded (its code modules and
    bundled assets, without interpreter caches), computed once when the integration loads, outside
    any cycle. Two packages with the same content have the same fingerprint, whatever installed
    them.
  - `build record`: an optional file in the package, written when the package is built. It carries
    the `panel_bundle_id` and, when the build knows it, a `source_revision` (for example a version
    control revision). Without it, `source_revision` is shown as unknown; nothing else depends on it.
  - `panel_bundle_id`: an id fixed when the panel bundle is built, embedded in the bundle and in the
    build record. The integration reports the id of the bundle it serves (§13 `session`).
- **Restart required.** On each `system/info` query the backend recomputes the package hash from
  the files on disk. When it differs from `build_fingerprint`, Info shows `restart_required`: the
  files were updated but Home Assistant still runs the loaded code. The comparison is a slow-path
  read; it never runs in a cycle and changes no health state.
- **Content** (`versions` section, also the §14.1 `versions` section):
  - core version (the integration manifest version), `build_fingerprint`, `source_revision`,
    Home Assistant version and Python version;
  - the served `panel_bundle_id`; the panel shows its own built-in id beside it and whether they
    match (§5.2);
  - the process start instant and the uptime derived from it;
  - the last System commit (§7): its manifest id, instant and the number of invalidated dependents;
  - the active `composed_generation_id`, with its commit instant and actor role (§7 rendering);
  - every persisted schema version;
  - every version that can make a code upgrade (Layer 0 §4.7): each registered formula's
    `implementation_version`, each resolver kind, each Reaction descriptor and profile version and
    each Layer-7 extension `implementation_version`.

  It carries no personal data; the actor appears by role only.
- **Availability.** Administrators only. Like §14.1 it works with health `error`, during recovery
  and without an active manifest; a part that cannot be read shows its own error and the others
  still render.

### 14.3 Health page (CA4-240)

System → Health (`/heima/system/health`, query `system/health`, administrators only) answers "is
Heima healthy, and if not, why". The query returns the health section of §14.1 from the same
builder: the §10.3 state (`ok`, `degraded`, `error`), the runtime error causes and the active
degradation codes (Layer 0 §9 `DegradationCode`). The page shows the state, each cause and each
active code as one plain-language sentence (`degradation.<code>`, `runtime_error.<cause>`), and the
diagnostics download of §14.1. It reads only the health projection; nothing polls. The `degraded`
and `error` banners of §5.2 use the same query and sentences and link to this page, which is also
the target of the `system.health` notification (CA4-109).

## 15. Decisions taken on the draft (2026-10-13)

1. **Users with no role** see the Overview with the house map only (§4; CA4-113 replaced the
   earlier "Heima is not set up for you" page).
2. **House map** (CA4-103, 2026-10-15): automatic schematic only; no uploaded plan in Initial V3.
   Device control from the map uses HA's own services and more-info dialog as the signed-in user,
   outside Heima's backend (§9).
3. **History actor names:** see §7 as revised by CA4-125 (names only for resident viewers; roles
   otherwise).
4. **Goals at first start** (CA4-229, replacing "descriptors whose staged prerequisites are met"):
   after the map check the administrator chooses goals per Room, offered by the §6.5 "Goal device
   needs" rule; each opens an ordinary direct-staging form, its devices and the Reaction form one
   change set, and nothing is created without the administrator's apply (§11).
5. **Non-fact entities** are fed by owner-produced typed changes into in-memory projections
   (§10.3); the owners name Layer 8 as a consumer (CA4-82).

## 16. Initial acceptance criteria

- First start (CA4-167, CA4-178): before any apply, `objects/list` returns no objects and
  `composed_generation_id=None`, `objects/get` returns "not found" with
  `composed_generation_id=None`, and `session` returns `composed_generation_id=None` and no
  `resident` role to a non-administrator, whose panel shows the public "not set up yet" notice. Health is `error` with `no_active_manifest`. A rooms change set
  with base `None` previews with an empty impact and applies without confirmation. Then both
  queries return the new id, health leaves `error` when no other cause holds, and a second change
  set still based on `None` is rejected without mutation and rebased.
- Casa occupancy (CA4-194): the guided procedure never asks for a casa occupancy rule; after
  Rooms, Sensors and People are applied, Devices shows the generated `casa_occupancy` rule with its
  derived inputs read-only; editing its `stability` is accepted and editing anything else is
  rejected.
- Learned Reaction guard (CA4-201): accepting a routine entry proposal for the kitchen asks for a
  guard profile; a profile binding `occupancy` and `ambient_dark` for the kitchen is accepted and
  the new Reaction acts only when dark; a profile for another Room or without `occupancy` is
  rejected with `validation_failed`; later choosing another profile creates a successor
  configuration generation in `notification_only`; editing any other field of that Reaction is
  rejected.
- Goal-first onboarding (CA4-229): with Room `cucina` applied, two `light` entities and one
  `motion` `binary_sensor` in its HA area, a `sensor` illuminance and a `sensor` temperature in the
  same area, `goals/list` for `cucina` offers `routine.actuation_bundle` with one unmet channel need
  whose `suggestion_keys` are the two light suggestions, and does not offer
  `environment.air_extraction` or `safety.weather_protection`. Before any goal is staged the
  Devices view shows no open card for `cucina`, only "Other devices in this room" with count 5.
  Choosing the goal and creating a light in its channel step, an evidence Sensor in its presence
  step (admission chosen) and the lux Sensor and hysteresis in the Conditions step's
  `ambient_dark` condition (CA4-245) yields one change set whose preview lists the Actuator, Sensor, Fusion
  rule, guard profile and Reaction `add`s; apply
  commits them together. Then the cards of the staged goal's needs are gone (the entities are
  registered), and the closed group counts the remaining suggestions. In another Room, selecting a
  temperature and a humidity suggestion together asks the location once and creates two `add`s;
  selecting two motion entities shows one row each with an empty mandatory admission; a
  `device_sibling` is not selectable with them.
  "Dismiss all" on the group dismisses each key, and a light added to the area later appears in
  the group's count. `goals/list` for a Room id that does not exist returns "not found".
- Conditions for other automations (CA4-245 amendment 11): with `casa_guards` active and binding one
  capability, choosing `safety.weather_protection` for "Whole house" in "Other
  automations" opens Goal, `settings`, Conditions and Review; its contract permits no capability,
  so `casa_guards` is not reused and the change set gets `casa_guards_2` with no binding; the
  Conditions step lists no required condition and the preview has no `guard_profile_incompatible`.
  An `environment.external_exchange` draft with an `open_for_exchange` member and purpose
  `thermal` lists `opening_security`, `precipitation`, `wind` and `thermal_bounds` as required, each
  with its binding field (Layer 5 §3.2); the step is not done until each has a producer. Changing the
  member to `close_to_retain` requires none: the bound ones stay as checked optional conditions.
- Goals over pending edits (CA4-230): with a pending routine Reaction `add` whose `trigger` is
  `null` and whose bundle has one `light_state` member, `goals/list` returns its channel need and
  no generated-producer need, with no error; with an empty bundle it returns no channel need. With
  a pending `remove` of the Room's only light Actuator, the channel need is not `met`; with a
  pending `remove` of the Room, `goals/list` returns "not found".
- Actuator channel field (CA4-231): `reactions/descriptors` returns for `routine.actuation_bundle`
  `member_channel_pairs` `{"light_state": [{"channel_kind": "light", "actuation_adapter_id":
  "ha_light_v1"}, {"channel_kind": "light", "actuation_adapter_id": "ha_switch_v1"}]}`. In a
  routine form for Room `cucina`, a `light_state` member offers the light channels of the active
  and pending Actuators at `cucina` and no channel of an Actuator in another Room or of a
  zero-channel Actuator.
- Learning (CA4-199): after the Rooms, occupancy Sensors and lights of the first start are applied,
  Learning lists the derived survival and routine instances of each Room without any form;
  disabling one and changing an exposed parameter are accepted; editing its scope, bindings or
  trigger is rejected.
- Core-generated objects (CA4-203): a `replace` of `room_occupancy.<room_id>` that changes only
  `stability` is accepted and survives a later Sensor addition; a change of any other field is
  rejected `unsupported` at that field; `add` or `remove` of a generated object is rejected
  `conflict`; a `replace` with the default `stability` returns to it.
  `objects/list` and `objects/get` report `editable_fields=("/stability",)` for it and `None`
  for an authored Sensor; the panel shows its other fields read-only.
- Environmental Location (CA4-221): accepting the temperature suggestion of an entity in an HA
  area linked to Room `corridoio` opens the Sensor form with Location `corridoio`, ids
  `corridoio_temperature` and `room_signal.temperature.corridoio_temperature`, and the Location
  still marked for confirmation; the `casa` choice reads "Outdoor (whole house)" with its help;
  choosing it derives `outdoor_temperature`. An entity in an unlinked area gets no Location. The
  other `Location` fields keep their labels.
- Form presentation (CA4-198): the new-Sensor form offers the occupancy evidence template;
  choosing it filters the entity picker to `binary_sensor` with device class `motion`, `occupancy`
  or `presence`; choosing an entity fills the same values as its suggestion; admission is a visible,
  empty, mandatory choice; vacancy (`physical_evidence_vacancy`, CA4-204) is a visible choice
  filled with `required`; `reliability`, `correlation_group` and `recovery_observation` sit filled
  in the closed Advanced section; a stale value outside `choices` is rejected by staging next to its
  field and opens Advanced when the field is there. The Person form picks an HA person and fills
  `ha_user_id`. The Actuator channel is one choice per catalog row. No form shows free text for a
  closed vocabulary. The Actuator schema has a `list` field `/channels` whose `item_fields` hold
  the row choice (value `ha_switch_v1`, `choice_values` with the four channel fields) and
  `/hold_scope`; a second channel item gets the same presentation; the panel holds no catalog row
  (CA4-212). The Sensor schema presents `/binding`, `/interpretation`, `/unit_contract`,
  `/max_source_age`, `/where` and the mapping `/default` as `variant` fields and `/mapping` as a
  `map`; switching `/interpretation` from `mapping_interpretation` to `numeric_interpretation`
  leaves no `mapping` member in the payload (CA4-213). The Fusion rule schema offers the four
  non-Formula strategies and one variant per registered formula; choosing `numeric.hysteresis_condition.v1` shows
  `source_unit`, `direction`, `entry_threshold` and `exit_threshold` as required decisions;
  `weights` is a `list` of `key`/`value` items, and a key that is not one of the rule's `inputs` is
  a staging error next to it (CA4-214). Choosing the template "temperature" and a `sensor` entity with
  device class `temperature` and unit `°C` returns the same prefill as that entity's suggestion;
  the same entity with unit `W` returns `template_not_applicable` next to the entity picker and no
  prefill; an entity already bound by a Sensor still gets its prefill (CA4-215). The Opening form
  labels `other_side` `outside` through `choice.other_side.outside` and each Room by its
  `display_name`, including a Room pending in the change set; the Fusion rule strategy offers
  `variant.strategy.numeric.difference.v1` with its `.help`, and its `formula_id` member has no
  control; a missing `it` key fails the resource test; a Fusion rule input
  `FactRef("occupancy.physical", room cucina, previous_cycle=True)` stays offered with the label of
  its fact type, "Cucina" and `choice.previous_cycle.true` (CA4-216).
- Actuator suggestions (CA4-197, CA4-220): with three `light` entities and the Shelly `switch` in the
  living room's HA area, Devices shows three light suggestions, selectable together, and no switch
  suggestion; accepting the three lights with one Room answer
  creates three `add` edits; the switch purpose template asks whether it controls a light, and
  answering "yes" creates an Actuator with the `ha_switch_v1` channel; nothing exists before apply.
  A Hue room group whose two lamps are Actuators yields no suggestion; choosing it in the Actuator
  form states the overlap with both lamp Actuators.
- Suggestion cards (CA4-217): with Rooms `cucina` and `soggiorno` on floor 0 and no HA floor name,
  the House section shows a Zone card titled with `suggestion.floor_zone` and level 0, listing
  "Cucina e Soggiorno" and the decision `field.display_name`; a light suggestion shows the entity's
  HA name, `template.layer2.channel.ha_light_v1` and its Room.
- Eligible entities (CA4-218): of 150 HA `switch` entities, the 86 with entity category `config`
  and the 49 disabled ones are not eligible; the 15 enabled, visible, uncategorized ones are
  eligible but yield no suggestion either, because the switch row is `review_required` (CA4-220);
  the switch template still accepts any `switch`.
- Room occupancy (CA4-196): accepting the occupancy evidence suggestion of a PIR in "Bagno piccolo"
  with a Room, `<kind>` and admission, then applying, makes Devices show the generated
  `room_occupancy.bagno_piccolo` rule and Understanding the `room_occupancy:bagno_piccolo` resolver,
  both without a further form; a lone corroborating Sensor shows the missing-confirmation diagnostic
  instead.

- A resident cannot call any administrator command even by crafting a request; an administrator
  without consent authority cannot grant consent; both are rejected before the owning layer.
- People and roles (CA4-118): an HA user linked to a `Person(resident)` gets `resident`; the same
  user as HA administrator gets both roles; an installer administrator with no `Person` gets only
  `administrator`; a user linked to a `Person(guest)` and a tablet user with no `Person` get no role
  and see only the Overview map, unless the HA user is an HA administrator, which gives only
  `administrator`; a recipient with no `Person` grants no role. A non-resident
  administrator answering a recovery confirmation from To do within 2 hours of opening is rejected
  with `awaiting_resident_answer` while a resident recipient exists, and accepted afterwards.
  Classifying persons and editing consent authority live in the People section.
- Visibility and scope (CA4-125): a guest tapping an automation badge sees its public reason without
  names or resident times; an active presence simulation shows on the tablet only as "automation
  active"; an installer administrator opening notification history sees kind, audience and phase but
  no text, sees no household presence in the Overview header, and sees "a resident" instead of names;
  an administrator who is also a resident sees names. With a stay active in room 2 and no
  `control_rooms`, the guest-room tablet controls only room 2, and every room after the stay ends; an
  administrator's `UserControlScope` for the tablet overrides the stay rooms, and a card
  `control_rooms` overrides both.
- House banner (CA4-124): with an open on-site advisory, the map card on the guest-room tablet (no
  role) shows the banner without buttons; closing it hides it on that card only; it disappears when
  the advisory closes; a recovery confirmation never appears on the card.
- Declared context (CA4-121): a resident declares "Guests are staying" from the Overview and
  `household.guest_stay` becomes active in the next cycle; a guest account or the guest-room tablet
  calling `household/declare` is rejected before Layer 2; "We are away until…" without an end is
  rejected; the published guest-stay and planned-absence entities are read-only, and no HA `switch`
  exists for either.
- Replacing a sensor used by an automatic Reaction in one change set (remove, add, rebind) applies
  with no breaking effect and keeps the Reaction automatic; applying the removal alone shows a
  breaking effect that would invalidate the Reaction, losing promotion and consent.
- A change set based on generation N applied after another commit made N+1 is rejected without
  mutation, rebased, re-previewed; a conflicting field edit is shown for resolution.
- Restoring a generation that contained a since-removed Reaction proposes recreating it in
  `notification_only`; removing that entry from the set leaves the Reaction absent.
- "Why did the awning not lower at 15:00?" returns the Reaction's decision state as of 15:00, with
  the trigger's state history when it was `not_triggered`, the generation thresholds of that time,
  and `data_unavailable` beyond retention.
- The house map shows occupancy within one committed cycle of a change, with no polling; a room
  removed from configuration disappears from the map and its entity from HA.
- House-map proposal fixture: one floor with a hallway connected by doors to living room, kitchen,
  study, bedroom, small bathroom and entrance; a large bathroom reached only from the bedroom; a
  terrace reached by south door-windows of living room, kitchen and study; windows N (bedroom, large
  bathroom), E (small bathroom, study), W (living room); entrance door W. With `up=None` the
  suggested direction is north. The hallway is 3×1, living room, kitchen and study lie along its
  bottom edge, the terrace is a strip below them, and bedroom, small bathroom and entrance lie above
  it. Permuting registry order gives the same layout. Rotating every orientation by 45° suggests
  `northeast` and gives the same layout; forcing `north` on the rotated house gives a different one.
- A pinned room never moves when another room is added; the new room touches a connected room when
  a free touching cell exists. A window whose map side is fully shared with another interior box
  produces "Faces another room"; a door between non-touching boxes produces "Not adjacent". Neither
  changes `Topology`.
- Moving or resizing a box onto another is refused; undo restores the previous layout; a save on a
  stale revision is rejected without change. Changing the up direction clears the placements of
  every floor, in a two-floor house both, only after the editor's warning.
- A tap on a light calls the HA toggle service as the signed-in user and sends no `heima/v3/`
  message; a tap on a lock or a garage-door cover opens HA's more-info dialog and calls no service.
  When the light is a current Reaction target, the resulting divergence follows Layer 0 §6 and the
  map shows the held automation with its explanation.
- With no core solar-geometry Sensors staged, the map draws no sun overlay and reads no `sun.sun`.
- A staircase room on floor 0 with a `door` to the entrance and a `passage` to a landing on floor 1:
  the passage is drawn on floor 0 with a badge to floor 1 and on floor 1 with a badge to floor 0;
  the landing is proposed in the staircase's cell when that cell is free; an archway `passage`
  between kitchen and living room is a gap without a leaf and has no opening state (CA4-104).
- A garage on the apartment's floor with only a door to `outside` and an east window forms its own
  group: it is placed beside the apartment block with one empty cell between, on the east side, and
  produces "Not connected"; dismissing it hides the check, and dragging the garage against the
  apartment is accepted (CA4-105).
- Every published entity is read-only, `unavailable` when its fact is unavailable (an activity
  entity is `off` instead), translated, and carries no free text or person identity. A room where
  `relax` and `working` are both active shows two activity entities `on`; a cooking entity is `off`,
  never `unavailable`, while the hob is off or unreadable.
- Phones and accessibility (CA4-111): an automated accessibility check (axe-core) of every section,
  in both roles and in light and dark themes, reports no WCAG 2.2 AA violation; keyboard-only
  scenarios answer a request, apply a change set and save the map layout; at 360 CSS pixels no
  section scrolls horizontally; the back gesture after opening a Reaction from a notification
  returns to the previous view; the map's list view offers the same states and controls, and a tap
  on a lock in it opens more-info.
- Downloadable diagnostics (CA4-115): the System download and HA's "Download diagnostics" produce
  the same sections for the same window; a recipient's phone number and a person's name appear only
  as pseudonyms, the same value with the same token throughout the file; `recipient_id="stefano"`
  and an `ha_person_id` in a fact-type suffix take that person's token, and so does that Person's
  HA person `entity_id` (`person.<token>`, CA4-232), while other `entity_id`s stay;
  with health `error` and no active manifest the file is still produced, with the runtime error
  section filled; a section whose builder raises reports `section_error` and the others are
  complete; a 7-day window over a busy house stays within 5 MB, the configuration complete and the
  oldest apply outcomes dropped with `truncated` markers (CA4-233); when the pseudonym mapping
  fails only `versions` and the health projection are filled (CA4-233); a resident
  calling `diagnostics` is rejected.
- Dependent Reaction adoption (CA4-207): replacing a guard profile used by two Reactions previews
  two `breaking` entries, never an error without an object reference; applying it alone makes both
  `configuration_invalid`; "Adopt in all" adds two revalidation `replace` edits, the re-staged preview
  has no `breaking` entry and two Reactions returning to trial, and one commit leaves both
  `notification_only` without passing through `configuration_invalid`; a Reaction whose
  revalidation fails shows its bound error and the others still adopt; `objects/get` of the profile
  lists both in `used_by`.
- Build and runtime info (CA4-206): after a package update and an HA restart, Info shows a new
  `build_fingerprint`, the System commit of the bootstrap and no `restart_required`; with the files
  replaced and HA not restarted, Info shows `restart_required`; a panel page loaded before the
  update shows "reload the page" after reconnection, and the banner disappears after the reload;
  the §14.1 file carries the same `versions` section; a resident calling `system/info` is rejected;
  without a build record `source_revision` is unknown and the rest renders.
- Generated-producer step (CA4-252): for an entry light goal in a Room with a motion and a
  presence-radar suggestion, checking both and "Use selection (2)" opens one Sensor form with two
  rows and the Room once; "Add to the automation" stages two `add` edits and moves to the next
  step; going Back shows both Sensors and "Add another sensor".
- Reload of the page (CA4-251): with two staged edits and a goal draft open at its Conditions step,
  a browser-started reload shows "Review changes (2)" and the draft at Conditions; after another
  administrator applies a change, the restored set is rebased (§6.4); after a Heima update the
  record is removed and the panel states that the unapplied changes were discarded; a different HA
  user in the same tab sees an empty change set; a reload with a nested level open reopens its step;
  after a successful apply a reload shows no change set.
- First-start map check (CA4-114): after the topology step is applied, the map step shows the
  proposal with its map checks; "Fix" on "Orientation missing" opens the topology form inside the
  procedure, and after its apply the map redraws without the check; "Continue" with open checks
  moves to devices; returning to the procedure with a device already registered skips the step;
  without devices and with topology applied, the step is shown again.
- Governance surface (CA4-144): the Learning section moves a proposal learner to shadow and to
  `proposal_eligible` through `learning/set_lifecycle_stage`; restoring a removed learner-origin
  Reaction from History enters the change set as a `reaction` restore; a weather-protection action
  notice with `house_delivery=True` appears on the guest-room card banner from the house-banner
  projection and disappears at its closing phase.
- Map card and access (CA4-113): an HA user with no role opens the panel and sees only the Overview
  map in public text, and `objects/list` from that user is rejected; a card added to a
  dashboard renders without any resource step; with `control_rooms: [guest_room]` a tap on the
  guest-room light toggles it, while a tap or long press on the living-room light does nothing; with
  `controls: false` no tap acts; after `idle_reset` the card returns to its `floor` and fitted view;
  a layout saved in the panel redraws an open card; after a websocket drop the card shows the
  interrupted state and resynchronizes; a removed room in `control_rooms` is ignored and flagged.
- Map pan and zoom (CA4-112): at 360 CSS pixels a floor wider than the frame opens at the minimum
  scale with 44-pixel device targets and pans inside the frame; at the fitted view a one-finger swipe
  scrolls the page, and after a pinch it pans the map; a single tap on a light toggles it without
  delay; the zoom buttons and arrow/+/− keys reach every room; in edit mode a box is moved and
  resized with buttons only; a save leaves the layout revision unaffected by zoom and pan; a floor
  badge switches floor and centers the connected room.
- Panel states (CA4-108): during `startup_recovery` both roles see "Heima is starting" and a map
  without live overlays; with health `degraded` an administrator sees a banner linked to System and a
  resident sees none; with health `error` and a pending power-recovery confirmation, only the error
  banner shows; a dropped live subscription dims the last values with their update time and
  resynchronizes on reconnection without a page reload.
- No user-facing literal string exists outside translation resources; switching the HA user's
  language to an unshipped locale shows English.
- With an HA area "Studio" on HA floor level 1 and no linked room, House suggests a room "Studio" on
  floor 1; accepting adds an `add` edit with `enclosure` to confirm, and nothing exists until apply.
  Dismissing it hides it for every administrator until restored; linking the area to a room removes
  the suggestion. A weather entity yields one Sensor suggestion per usable attribute, each requiring
  its outdoor meaning before the edit validates (CA4-107).
- `/heima/automations/reaction/<id>?at=<T>` opens that Reaction's "Why?" at T; after the Reaction is
  removed the same address opens Automations with "This item is no longer available". A resident
  opening an administrator-only object address sees that same notice, byte-identical to the one for
  a missing object (§5.1).
- No panel query or command delays an evaluation cycle.
- Consent authority (CA4-136): reclassifying a resident who holds consent authority shows a blocking
  error naming the authority step; after the administrator removes the authority with a disposition
  for each consent that person granted, the same Person edit applies.
- House endpoints (CA4-135): an administrator adds the guest-room tablet as a `house_endpoint` edit
  with an empty impact record; a duplicate id or service, or an unknown `notify.*` service, is
  rejected at validation (Layer 6 §10); removing it stops `house` delivery to it from the next
  generation.
- Extensions (CA4-131): a dual-role instance is created, edited and removed as one entity; an
  unpaired producer or analyzer edit is rejected at change-set validation. An instance whose slot key
  has no producer shows a `producer_requirement` suggestion that opens a prefilled Sensor form and
  disappears once the key is produced. Removing an instance previews its breaking consumers and the
  proposals that become not approvable. A `faulted` instance has no restart action. A resident
  explanation with an unavailable `ext.*` input names no extension; residents cannot reach the
  Extensions section or `extensions/catalog`.
- Administrator preconditions (CA4-190): an administrator promotes a `notification_only`
  Reaction using the `configuration_generation_id` and `authority_transition_id` from `overview`;
  after another administrator's promotion the same ids are stale and the command is rejected without
  mutation. Removing a resident from consent authority who granted two consents shows two required
  dispositions from `current_grants`; submitting one is rejected. A resident without the
  administrator role sees no `consent_authority` part.
- House avatar (CA4-189): with a planned absence active and residents absent, a resident sees
  `vacation`; when the absence ends with residents home and the study's `activity.working` active,
  `home` (CA4-249); a non-resident administrator and a guest tablet see the season's `home` image in both cases. With
  no tracked resident and no declaration, every viewer sees `home`. A Southern-Hemisphere latitude in
  July selects winter. No `away_alarm` image is shipped or selected.
- Reaction rename (CA4-188): renaming an automatic Reaction applies as one `rename` edit; it keeps
  its configuration generation, authority mode, consent and future jobs, and its HA entity shows the
  new name. A `rename` of a Sensor, or a Reaction `rename` payload with a configuration field, is
  rejected at change-set validation.
- Producer requirements (CA4-209): a routine guard profile whose `quiet_hours.v1` binding has no
  producer offers "Create from an HA entity" listing `schedule.casa` and other boolean entities;
  choosing it adds a casa `quiet_hours.active` Sensor mapping on to `True` and off to `False`, chosen
  in the binding at once. An `ambient_dark` binding in a kitchen guard profile creates, in one flow,
  the kitchen lux Sensor (or reuses it) and a `below` hysteresis Fusion whose entry and exit
  thresholds stay empty and mandatory; when the kitchen has registered lights, its input is the
  preselected compensated fact and its `to_false` is prefilled with 120 s (CA4-222). A `thermal_bounds` binding lists the room's temperature
  sensors and `climate.termostato`'s `current_temperature`. No helper and no weather attribute
  appears among the Devices suggestions; a `producer_requirement` suggestion appears only for a
  consumer of the open change set whose input has no producer.
- Weather and opening guards (CA4-246): an `environment.external_exchange` draft with an
  `open_for_exchange` member lists `opening_security` as a fixed condition with no field; its
  `wind` field offers "Reading" (casa wind Sensors and `weather.home` `wind_speed`, with an empty
  `limit`) and "Hazard state" (an existing `environment.wind_hazard` producer, or creation of an
  `above` hysteresis or of a boolean Sensor); choosing `weather.home` opens the Sensor form from
  the `layer2.attribute.weather.wind_speed` template (`slot` `wind`), and choosing `casa` derives
  `outdoor_wind` / `external.wind.outdoor_wind` (CA4-248); its `precipitation` reading lists no
  `total_increasing` Sensor. No Conditions step offers `privacy` as a condition; it is a "When"
  choice (CA4-247).
- Scenario variants (CA4-247): "Add variant" on a kitchen entry routine (light 100 %, no axis)
  with "Only during quiet hours" and the light at 20 % adds one `add` (the variant, `quiet_hours`
  `true`) and the source's `replace` (`quiet_hours` `false`, with the group label, since the source
  had no group; one edit, §6.2); both use the kitchen guard profile, unchanged. Unchecking the
  source's `replace` stages both with the non-blocking overlap warning. With no casa
  `quiet_hours.active` producer, "When" shows the producer field and offers `schedule.casa`. A
  bathroom window `open_for_exchange` draft offers "Only while the room is not private"; a
  `casa_guards` automation offers no privacy choice.
- Reaction groups (CA4-219): a group of two kitchen vacancy power-off Reactions (one light each,
  delay 120 s) is created from one form as two `add` edits with one `group_label`; setting the delay
  to 180 s in the group form applies as two `replace` edits in one commit and returns both to
  `notification_only`; a manual hold on one light blocks only its own Reaction; renaming the group
  keeps both configuration generations, authority modes and jobs; editing one member alone keeps it
  in the group and the group form shows the delay as "different values".
- Definition encoding (CA4-193): an `objects/get` definition submitted unchanged as a `replace`
  payload stages as a revalidation with the same canonical definition and fingerprint; a quantitative
  Sensor carries `interpretation.kind="numeric_interpretation"` and a mapping Sensor
  `"mapping_interpretation"`; a payload with a missing optional field, an extra field, or a union
  member without `kind` is rejected with a `StagingError` whose `field_path` points into the payload.
  A `guard_profile` or `reaction` payload carrying a staging-assigned field (for example
  `definition_fingerprint`) is rejected; its binding is `{capability, canonical_binding}`.
