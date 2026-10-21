# Riconciliazione specifiche V3 — 2026-10-21

Planning `e92234c..23d3e9d`, Layer 0–2 e backlog CA4-133–150. Il planning è
pulito a `23d3e9d` e resta di sola lettura. Implementazione pulita a
`f090342` prima della review. La tabella distingue regole già realizzate da
contratti che avranno un owner nelle fasi successive. Nessun test runtime è
una prova delle nuove specifiche finché non è collegato al nuovo contratto.

| Cambio di contratto | Codice/test già presenti toccati | Azione |
|---|---|---|
| L0 §4.1: clean restart può pre-idratare `previous_cycle`; senza marker o chiave, predecessore assente, mai fatto sintetico unavailable (CA4-138/145) | `runtime/state_buffer.py` conserva solo memoria; non esiste owner di pre-idratazione o bridge Layer 4 | **Futura A4**: implementare clean marker e valore `None`; nessuna correzione a un comportamento già attivo. |
| L0/L1 §4.1: outbox, recovery snapshot e checkpoint sono envelope tipizzati ≤8 KiB; solo payload producer è `PersistedProjection`, facet value JSON canonico | `contracts/payloads.py` valida payload; nessuna tabella/validator outbox, recovery-target o checkpoint esiste | **Futura A4/D2**: schema/codec envelope e test di limite; payload validator attuale resta valido. |
| L0 §4.1: `FrozenHistoryView` dichiarata anche dall'emitter live Layer 3; retention pinnata fino a emissione e valutazione | `runtime/state_buffer.py` è solo buffer; nessun FrozenHistoryView/emitter implementato | **Futura C2/A4** secondo dipendenza; nessuna modifica attuale. |
| L0 §4.7: learning definitions producer, timing-model/extension binding consumer; extension `implementation_version`; lifecycle e installation profile fuori dalla generation | `contracts/generations.py`, `storage/sqlite_composed_generation.py` conservano manifest generico senza indice/validator di impatto o attivazione | **Futura C2/C3**; mantenere il confine generic SQL, aggiungere dipendenze nel vero staging. |
| L0 §5: household role da proiezione congelata HA-user→ruolo, lookup O(1); hold solo su edge qualificato | `contracts/fact_sources.py` modella `UserActor`; nessun ingress autenticato né hold owner completo | **Futura A4/B/C/D**; nessun lookup live attuale da correggere. |
| L0 §5.1.3: `ResponseRequestDeclaration.expires_at` opzionale | Nessuna declaration/owner response attuale | **Futura D2**. |
| L0 §5.2/L1: extension run origin point di correlation id; `InferenceSignal` porta id del ciclo | `FactSource` ha `correlation_id`; nessun extension run/emitter Layer 3 attuale | **Futura C2/D2**; non creare id nel semplice decode di storage. |
| L0 §7.4/L2: snapshot scartato su canale mancante o `entity_id` cambiato; checkpoint per canale con sostituzione facet | Nessun Actuator/recovery snapshot/checkpoint schema attuale | **Futura C1/A4/D2**. |
| L0 §9–10: process CPU time, engine CPU usage, diagnostica producer O(1) | `runtime/runtime_health.py` tratta solo transizioni; nessun `RuntimeHealthSnapshot` né owner producer diagnostics | **Futura A4/B1/D2**; non assimilare occurrence e snapshot. |
| L0 §4/L1 §3.1: `system.health` riservato a `layer6.system_health` | `runtime/producer_staging.py` manca il claim; test claim presenti | **Correzione immediata** con regressione e commit separato. |
| L0 §3.4.1/L2 §3.1: Sensor calendario registra horizon zero | `CalendarWindowReadBinding`/`sensor_staging.py` sono candidati, non esiste owner cache/registrazione | **Futura B1/C1**; nessuna query futura inventata. |
| L1: fusion unavailability riferita al candidato grezzo, salvo `unavailable_grace`; suffisso generico `occupancy.evidence.<kind>.<id>` | Nessuna FusionRule attiva; `sensor_staging.py` ammette già evidenza room/casa con suffisso sensor id e riserva `person` al core | **Futura C1** per fusion; nessuna correzione al namespace attuale. |
| L2 §3: un solo Sensor per readable signal path; persona tracciata riusa `occupancy.evidence.person.*` per `presence.household` (CA4-140) | `sensor_staging.py` e `test_sensor_staging.py` ammettono due Sensor sullo stesso `StateReadBinding`; nessuna Person/fusion attuale | **Correzione immediata** del candidato con regressione e commit separato; Person/fusion futura C1. |
| L2: `opening.open` unico stato apertura; Actuator fingerprint include entity id; solo dwell to_true/to_false learned; §5.3 unica formula config; risoluzione contro generazione candidata (CA4-138/141/146) | `topology_staging.py` ha Opening, ma nessun producer opening/Actuator/Fusion/learner completo; `SensorDefinition.max_source_age` già richiede `Window` fisso | **Futura C1/C2**; verificare namespace e fingerprint nello staging reale. |

Le modifiche Layer 3–8 correlate di CA4-133–150 sono dipendenze per C2/D2,
non una modifica retroattiva ai reader A3: i contratti L0 §§4.4/4.6 di
watermark, queue loss, overflow globale e seed storico non sono cambiati nel
diff. A3 prosegue dopo le due correzioni concrete. Nessun push, merge o deploy.
