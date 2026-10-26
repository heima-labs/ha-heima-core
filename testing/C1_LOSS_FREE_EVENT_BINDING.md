# C1 exact event delivery into the loss-free cycle

Planning authority: read-only `b74eb49b`, Layer 0 §4/§4.7 and §10.
`LossFreeCycleOwner.bind_event_ingress` binds one active coordinator cycle to
the same loss-free queue/accounting owner. The generated `EventCycleIngress`
checks the generation's exact event inventory before allocating order,
appends its exact short-term buffer record, and forwards the prepared item to
`LossFreeCycleOwner.admit_prepared_event` synchronously. This bridge grants
neither source/actor trust nor complete-observation proof. If forwarding
fails, the caller must record an incomplete interval before publishing
history or a continuity watermark.

## Decision table

| Cycle/owner | Claim | Result |
| --- | --- | --- |
| Same cycle, open owner | exact | ordered buffer, queue and SQL cycle write |
| Same cycle, open owner | undeclared Location | diagnostic; no order, buffer or queue item |
| Different cycle id | any | reject binding before an event port exists |
| Same cycle, blocked owner | any | reject binding before an event port exists |

## Five techniques

- **Decision table:** four rows above are covered by the focused tests. The
  exact-key case includes two identical-value occurrences that remain two
  durable rows, as required for ordinary events.
- **Boundary values:** first and second append ordinals; zero and one queue
  item after undeclared/declared emission; same versus next cycle id; owner
  open versus blocked.
- **MC/DC:** binding succeeds for same id and open owner, then changes only
  cycle id or only owner blocked status to reject. Within an open binding,
  changing only the exact Location toggles claim admission and order.
- **Property based:** seeded Hypothesis generates 1–6 equal-payload event
  occurrences and asserts one ascending queue order and buffer record per
  occurrence, without imposing a general event-payload deduplication rule.
- **Mutation testing:** temporary edits with guaranteed restore reversed
  cycle equality (5 focused failures), removed concrete delivery (3 failures),
  and bypassed the blocked-owner guard (1 failure). All three selected
  mutants were killed.

Five focused and 4,323 full V3 tests passed at seed 3145. Ruff lint and
changed-file format, mypy 228 sources and diff check passed. The valid case dispatches through
the real queue, accounting inventory, SQLite writer host and cycle batch,
then checks two durable event rows. Full V3/static gates are in the final
WORKING_CONTEXT checkpoint. HA intake and live instance verification remain
future integration work.
