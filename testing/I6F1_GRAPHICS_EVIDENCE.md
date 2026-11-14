# I6f (1) — panel graphics pass against the "Mappa Heima" mockup

Mockup: `docs/v3/reference/mappa_heima_mockup.html` (CA4-103, non-normative), decision D-I6-5.
Frontend only: no backend, websocket or contract change. Lab: 18824 (`heima-v3-i6e`), bundle
copied into the lab mount and the container restarted.

## Section-by-section comparison

Status: closed — developer visual check in lab 18824 accepted all sections (2026-11-14); the intended differences below stay.

| # | Section | Mockup | Panel after I6f (1) | Status |
|---|---|---|---|---|
| 1 | Page frame | `.app` max 1280 px, 16 px gutter, 14 px vertical gap | Same values | closed |
| 2 | Header | Uppercase title, status chips with a dot | Avatar, uppercase title, health chip (dot ok/warning/error), admin chip "N active, M stopped", resident chip "To do: N" | closed |
| 3 | Section tabs | Underlined uppercase tabs, accent bar on the selected tab | Same; `role=tablist`/`tab`, `aria-selected` | closed |
| 4 | Main area + inspector | Grid `1fr 320px`, gap 16, stacks under 900 px | Same; under 900 px the inspector has no height cap | closed |
| 5 | Automation card | Pill status, name, plain "why", admin-only mono technical line | Pill from `mode` (on / held / bad / off), name, plain "why" per `mode`, admin-only line `reaction_id · mode`, actions right-aligned | closed |
| 6 | Text hierarchy | h2 section titles; h3 small uppercase muted labels; hints muted 13 px | Same scale with HA font | closed |
| 7 | Empty states | Muted hint text | `.hint` for no automations, no requests, no effects, select item, loading | closed |
| 8 | Error and warning states | `warn-item` / `ok-item` with a left border | `role=alert` blocks use the error left border; banners use the warning border; "no errors" uses `ok-item` | closed |
| 9 | Buttons | 8 px radius, `primary` filled with accent | Same; primary on continue/stage/apply/confirm/grant | closed |
| 10 | Confirmation dialog | Scrim, 420 px card, radius 14, header, actions | Same layout; Cancel then Confirm (primary) | closed |
| 11 | Toast | Bottom-centre, inverted colours, 2.8 s | Shown after a confirmed action or an applied change set | closed |
| 12 | Theme | Light and dark tokens | Colours from HA variables (`--primary-color`, `--divider-color`, `--card-background-color`, `--warning-color`, `--error-color`, `--success-color`, `--code-font-family`) | closed |

## Intended differences (not to close)

- No map, compass, time bar, legend, room inspector or device rows: map-only (P-13), they wait for the map.
- HA font instead of Barlow / Barlow Condensed / JetBrains Mono (D-I6-5).
- No role switch or layout edit buttons in the header: mockup demo controls.
- The plain "why" is the mode-level reason; per-event reasons come with the "Why?" view (Layer 8 §8).

## Gates

`scripts/v3_gates.sh` (no CA4 ids): 5,447 passed, Ruff format/check, mypy (319 files), economy,
diff passed. Node: 33 passed.
