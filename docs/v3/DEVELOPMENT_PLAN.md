# Heima V3 — piano di sviluppo per dipendenze

## Riordino 2026-10-28 — integrare prima di estendere (P-16)

**Questa sezione prevale sull'ordine C1→C2→C3→D1 descritto più sotto.** Le sezioni
A–D restano il riferimento per contenuti e criteri di accettazione dei meccanismi,
ma non per l'ordine di lavoro. Motivo: al 2026-10-28, 139 moduli V3 su 266 erano
raggiungibili solo dai test (`scripts/v3_code_economy.py`;
`testing/CODE_ECONOMY_CLASSIFICATION_20261028.md`). La spec Layer 8 §11 rende
valida una generazione composta con Layer 3–6 reali ma vuoti: è lo stato di una casa
appena configurata, non una definizione fittizia (R-14 resta valida). Quindi C2 non
precede C3: ogni layer viene staged quando un passo ne consuma la definizione.

Regole per ogni passo:
- un modulo nuovo entra solo con il suo consumatore di produzione (P-13);
- si integrano prima i moduli esistenti; una loro interfaccia che non corrisponde al
  consumatore reale si corregge, non si aggira con un adattatore;
- indicatore: il numero di moduli raggiungibili solo dai test deve scendere; ogni
  passo riporta il valore prima e dopo;
- ogni passo si chiude con una prova sull'istanza HA V3 isolata (P-10), oltre a suite,
  Ruff e mypy;
- un comportamento non specificato si ferma con una clarification (P-06).

### I1. Primo avvio composto via websocket (nucleo di C3)

- **Spec:** Layer 0 §4.7; Layer 8 §4, §6.2–6.4, §11, §13 (catalogo `heima/v3/`); Layer 2 §2.5.
- **Risultato:** comandi websocket admin `heima/v3/session`, `objects/list`, `objects/get`,
  `change_set/validate_edit`, `change_set/preview`, `change_set/apply`, con utente HA
  autenticato e ruolo admin risolto secondo §4. Nessuna UI del pannello. Un change set
  di oggetti Layer 2 (stanze, topologia, Sensor, Actuator) passa dagli stager reali; i
  Layer 3–6 sono generazioni reali con insieme di definizioni vuoto, validate dai loro
  stager e con fingerprint vero. L'anteprima produce l'impact record. L'apply verifica
  la base e l'`impact_fingerprint`, scrive il manifest in una transazione SQLite atomica e
  attiva al cycle boundary. Al restart il manifest viene ricaricato e il Layer 2 ricostruito.
- **Accettazione in laboratorio:** con uno script websocket sull'HA V3 isolato, creare una
  stanza, un Sensor di movimento (binary_sensor) e un Actuator luce, fare preview e apply,
  riavviare HA e ottenere da `objects/get` la stessa generazione. Un apply con base vecchia
  o fingerprint diverso non modifica nulla. Un utente non admin viene rifiutato.
- **Fuori ambito:** UI, history/restore, suggestions, contenuti dei Layer 3–6.

### I2. Ciclo attivo su HA (D1)

- **Spec:** Layer 0 §§4.1, 4.4, 4.6, 5.1.1.1, 8; Layer 2 Sensor, Fusion e Actuator.
- **Risultato:** i binding della generazione attiva alimentano il ciclo: intake HA di Sensor
  e Actuator, clock, Fusion, persistenza durevole, contabilizzazione di gap e overflow, restart.
- **Accettazione in laboratorio:** il movimento produce i fatti Sensor persistiti; il cambio
  della luce produce `actuator.channel_state.*` con la provenienza CA4-166; dopo un restart
  il gap di processo viene aperto e chiuso secondo §4.4.

### I3. Semantica core di occupazione (Layer 4)

- **Spec:** Layer 4 (occupazione della stanza e `occupancy` di casa, §9.2), Layer 0 §4.7.
- **Risultato:** la generazione Layer 4 derivata dalla configurazione I1 calcola
  l'occupazione della stanza e della casa nel ciclo attivo.
- **Accettazione in laboratorio:** entrare e uscire dalla stanza cambia i due fatti
  semantici con la stabilità prevista.

### I4. Prima Reaction end to end: luce per occupazione della stanza

- **Spec:** Layer 5 §7 `routine.actuation_bundle` (direct, `admin_direct`), §3.2 guard
  `routine.actuation_bundle.guards.v1`, percorso di stanza vuota con
  `elapsed_if_requalified`, §4.2 comandi di governance, gate di abilitazione
  amministrativa e consenso; Layer 0 §6 hold; Layer 8 §13 comandi `reactions/*` e
  `consent_authority/stage`.
- **Risultato:** due Reaction dirette sulla stanza e sullo stesso canale luce, perché
  Layer 5 §7.0.4 ammette un solo trigger per Reaction (correzione 2026-11-01): (A) trigger
  `state_transition` dell'occupazione da libera a occupata, membro `light_state`
  `power=True`, immediata; (B) trigger da occupata a libera, membro `light_state`
  `power=False`, percorso `room_vacancy_return_delay` con il seed. Entrambe con la guard
  `occupancy`. Se la spec non basta, Codex scrive una clarification
  invece di scegliere. Staging del Layer 5 solo per quanto serve a queste Reaction;
  apply verso HA con conferma fisica.
- **Accettazione in laboratorio:** si entra e la luce si accende; si esce e si spegne dopo
  il ritardo; un comando manuale apre l'hold e Heima non lo sovrascrive; senza consenso o
  abilitazione non succede nulla.

### I4r. Refactor di `active_cycle.py` (dopo I4f, prima di I4g)

- **Motivo:** `adapters/ha/active_cycle.py` (1.277 righe al 2026-10-31) e il suo test (2.015 righe)
  concentrano logica che non dipende da HA: proprietà della coda e del batch, overflow e baseline
  progressivi, retry dello writer, orchestrazione di Fusion e semantica, e da I4e/I4f valutazione
  e admission. Ogni slice I4 li tocca e li rilegge; l'adapter sta diventando un god object.
- **Risultato:** refactor senza cambi di comportamento. La logica non-HA passa in moduli
  `runtime/` con interfacce tipizzate; `active_cycle.py` resta un adapter sottile: sottoscrizione
  agli eventi HA, letture di stato, chiamate di servizio, scheduling sul loop HA e traduzione
  verso i tipi runtime. Nessun nuovo meccanismo e nessun adattatore di compatibilità (P-13): i
  moduli nuovi sono consumati dall'adapter nello stesso commit. Se un modulo `runtime/` esistente
  copre già una responsabilità, si usa quello invece di crearne uno nuovo.
- **Test:** i test di logica si spostano sui moduli `runtime/` senza HA; `test_active_cycle.py`
  conserva solo i test di integrazione dell'adapter. Esenzione mutmut C-05 per rilocazione senza
  nuove regole decisionali, dichiarata nel messaggio di commit.
- **Accettazione:** suite completa, Ruff e mypy verdi; nessun test cancellato senza un equivalente
  spostato; guard count e moduli raggiungibili solo dai test non salgono; `active_cycle.py` sotto
  circa 400 righe; smoke nel laboratorio isolato (restart, movimento e luce persistiti).
- **Estensione (2026-11-01):** I4r include anche `adapters/ha/startup.py` (791 righe: first start,
  composizione, governance, authority), con lo stesso criterio — wiring HA nell'adapter, il resto in
  `runtime/` — in un commit separato da quello di `active_cycle.py`. Include inoltre: rilancio della
  `CancelledError` assorbita in `_WriterExclusive.__aexit__` dopo il settle, con test; rimozione del
  flag `require_exclusive` (lease sempre obbligatorio, i test usano `exclusive()`).
- Approvato dallo sviluppatore il 2026-10-31; estensione approvata il 2026-11-01.

### I4i. Entità Heima visibili in HA (primo slice di Layer 8 §10)

- **Spec:** Layer 8 §10.1–10.3 (L8-C6), §12 (traduzioni delle entità); Layer 0 §4.8
  (committed-state observers), §10.1 (health); Layer 2 §2.7 (nomi effettivi).
- **Risultato:** entità HA read-only derivate dalla generazione composta attiva:
  `binary_sensor` di occupazione per ogni stanza con resolver, `binary_sensor` di occupazione
  della casa, `sensor` di salute di Heima (`ok | degraded | error`) e `sensor` di stato per ogni
  Reaction (diagnostico, disabilitato di default). Le entità di stato sono alimentate dai
  committed-state observers di Layer 0 dopo il commit del ciclo (asincrone, coalescenti, nessun
  polling, niente nel ciclo); salute e stato delle Reaction vengono da proiezioni in memoria
  ricostruite all'avvio. Unique id dalle identità Heima; nomi dai nomi effettivi tramite
  translation key; `unavailable` quando il fatto non è disponibile, mai un valore vecchio.
  Entità create al commit e rimosse dal registry quando l'oggetto viene rimosso; sottoscrizioni
  ridichiarate a ogni cambio di generazione. Fuori ambito: presenza, guest stay, planned absence,
  activity, pending items (senza produttore), UI del pannello.
- **Moduli nuovi:** il meccanismo dei committed-state observers (oggi non esiste) e la piattaforma
  di entità HA, entrambi consumati dal percorso di produzione di questo passo (P-13).
- **Accettazione in laboratorio:** entrare e uscire dalla stanza cambia le entità di occupazione
  della stanza e della casa in HA (stato e storico); dopo un restart sono `unavailable` fino al
  primo valore committato, poi quello corrente; rinominare la stanza in un change set rinomina
  l'entità senza cambiarne l'unique id; rimuoverla rimuove l'entità; la salute è `ok`, ed `error`
  senza manifest.
- Approvato dallo sviluppatore il 2026-10-30. Non si implementa prima dell'accettazione di I4h.

### Ordine dopo I4 (P-17, approvato 2026-11-02)

I4 è chiuso (I4a–I4i accettati). Vincoli: il learning richiede settimane di dati reali (warm-up
Layer 0 §3.3); le sue proposte sono invisibili senza pannello e notifiche; l'ingresso manuale
(CA4-171/172) è il suo prerequisito; senza pannello V3 non si installa a casa.

### I5. Ingresso manuale e fisico

- **Spec:** Layer 0 §5.1.1 (CA4-171 prova del comando diretto, CA4-172 tabella di precedenza e
  controllo fisico originato dal dispositivo), §5.1.1.1, §6; Layer 5 §6.1.
- **Risultato:** listener `call_service` limitato alle entità Actuator registrate; contesto proprio per
  ogni `ApplyCall` di Heima; classificazione di ogni cambio di `power` con le cinque regole;
  `actuator.manual_control` con `ControlActor` corretto; autocontrollo che disattiva l'ingresso se
  una chiamata di Heima non compare come `call_service`. Uccidere i due mutanti I2b rimandati.
- **Accettazione in laboratorio:** estendere `tests/v3/live_ha/manual_origin_probe.py` con un
  componente di test che simula un aggiornamento originato dal dispositivo (entro e oltre i 5 s del
  core HA); dashboard e Assist → manuale residente; script, scena, automazione → non manuale;
  aggiornamento del dispositivo → `physical`; conferma tardiva di un'automazione → automazione.

Slice approvate (2026-11-02; decisioni CA4-173 nel planning `96a25d69`, D-I5-1/2 in
`IMPLEMENTATION_DECISIONS.md`):

- **I5a — contesto di Heima e autocontrollo.** Ingresso `call_service` di processo
  (`adapters/ha/control_context_ingress.py`); ogni `ApplyCall` con il proprio `Context`;
  autocontrollo dopo una chiamata completata e diagnostica
  `(layer0.manual_control_ingress, call_service_not_observed)`; regola 1 → `heima`
  (contesto di Heima o match del pending apply).
- **I5b — classificazione a cinque regole.** Funzione pura in `runtime/`; memoria della prima
  chiamata per contesto (120 s) e delle chiamate con target esplicito; `time_fired` contro
  `last_changed`; `UserActor` da Person + `is_admin`, utenti `system_generated` esclusi;
  `HoldOrigin` dall'edge; `actuator.manual_control` dalla pipeline esistente; uccidere i due
  mutanti I2b; mutmut sul classificatore.
- **I5c — laboratorio.** Prova descritta sotto con `lab_session`.
- **Fuori da I5:** `actuator.correction` (Layer 5 §6.1) non ha consumatori prima del
  learning delle correzioni (P-13); le correzioni della settimana I7 non saranno registrate.

### I6. Pannello admin minimo (Layer 8, senza mappa)

- **Spec:** Layer 8 §4–§6 (ruoli, navigazione, change set, preview, apply), §11 (primo avvio), §12,
  §13; Layer 5 §4.2 (promozione e consenso). Fuori ambito: mappa (§9), storia e ripristino (§7),
  spiegazioni (§8), suggerimenti (§6.5).
- **Risultato:** pannello HA con elenchi e moduli per stanze, sensori, luci, Fusion, Person e
  Reaction; change set con preview, impact e apply; promozione admin e consenso del residente.
  Consuma i comandi websocket esistenti.
- **Accettazione in laboratorio:** configurare da pannello, senza script, la stessa casa del
  laboratorio I4h e ottenere lo stesso comportamento.

Slice approvate (2026-11-03; decisioni D-I6-1..5 in `IMPLEMENTATION_DECISIONS.md`):

- **I6a — scheletro del pannello.** Web component Lit compilato nel pacchetto e registrato come
  pannello custom HA visibile a tutti; ruoli da `session` (§4); indirizzi §5.1 delle sezioni di I6;
  stati §5.2 ridotti (backend irraggiungibile, nessuna configurazione, banner di salute
  dall'entità `heima_v3_health`); risorse `en`/`it` (§12) con test sulle stringhe letterali;
  struttura e componenti del mockup "Mappa Heima" (D-I6-5).
- **I6b — elenchi e moduli.** House (stanze), Devices (sensori, luci, Fusion), People (Person),
  Automations (`routine.actuation_bundle` e guard profile); `objects/list|get` (anche Fusion e
  Person), `reactions/descriptors` (CA4-182) ed errori tipizzati `StagingError` (CA4-180) accanto
  al campo (§6.2).
- **S1 — change set successiva, Layer 2** (approvata 2026-11-04). `add`/`replace`/`remove` dopo
  il primo avvio per Room, Sensor, Fusion, Actuator e Person (Layer 8 §6.2), riusando i decoder del
  primo avvio, con `expected_fingerprint` ed errori tipizzati (CA4-180); test offline della
  sequenza a passi di §11 con `commit_successor`; mutmut.
  Divisa il 2026-11-04 (15 coppie kind/operazione, 4 già supportate):
  - **S1a — aggiunte** (5 coppie): `add` per Room, Sensor, Fusion, Actuator e Person, con gli
    inventari Actuator/Person della base; test offline della sequenza §11 stanze → dispositivi →
    persone con `commit_successor`.
  - **S1b — sostituzioni e rimozioni** (4 coppie, divisa il 2026-11-04): `replace` per Sensor,
    Fusion e Actuator, `remove` per Actuator; `expected_fingerprint` scaduto. Un dipendente di
    Layer 2 rifiuta il candidato (Layer 2 §2.5); un dipendente di Layer 5 resta rifiutato dal
    restage finché IM non esiste.
  - **S1c — Person** (2 coppie): `replace` e `remove` per Person con il rifiuto CA4-136 di una
    Person in `HouseholdConsentAuthority` (D-S1-1), letto da `consent_authority_person_ids` nei
    tre adapter e ricontrollato al commit.
- **S2a — change set successiva, Layer 5: aggiunte.** Reaction e guard profile aggiunti dopo
  l'installazione: generazione zero, `notification_only` (Layer 5 §4.2).
- **LSa — sostituzione della composizione al confine di ciclo** (approvata 2026-11-05; divisa il
  2026-11-05 in LSa-1/LSa-2/LSa-3 dopo la misura di 13 punti): oggi ogni
  commit chiude il proprietario del ciclo (`cancel_all`) e ne crea uno nuovo, contro Layer 0 §4.7
  e Layer 5 §4.2. Lo stesso proprietario cambia puntatore al confine di ciclo; i job delle
  generazioni di Reaction ancora correnti restano, quelli delle generazioni superate o rimosse
  sono cancellati.
  - **LSa-1 — contenitori di Layer 0 riconfigurabili** (5 punti): `FactRetryQueue`,
    `StateTransitionBuffer`, `EventOccurrenceBuffer`, `InProcessContinuity`,
    `DivergenceHoldManager`.
  - **LSa-2 — sostituzione al confine di ciclo** (4 punti): confine in `_drain`, configurazione e
    inventario, porte dei producer e delle decisioni, sottoscrizioni HA ed entità di controllo;
    provata sul proprietario, non ancora agganciata (consumatore: LSa-3).
  - **LSa-3 — job, ricostruzioni e aggancio** (4 punti): owner delle Fusion e scadenze,
    coordinatore/runner e memoria del ciclo precedente, `RoutineDelayOwner` con le cancellazioni per
    generazione e rimozione, aggancio in `on_active_composition`. L'aggancio è stato spostato da
    LSa-2 il 2026-11-05 perché le porte vecchie sollevano `InactiveProducerGeneration`; fino a
    LSa-3 resta temporaneamente la ricreazione del proprietario a ogni commit.
- **LSb — cutover di Layer 2 allo swap** (Layer 2 §2.5; divisa il 2026-11-05 in LSb-1/LSb-2):
  - **LSb-1 — conservazione** (4 punti): piano `plan_layer2_cutover` calcolato in
    `set_pending_composition` (D-LS-4); stabilità e grace delle Fusion non impattate conservate con
    `apply_fusion_stability_cutover` e `install_cutover_state`; memoria del ciclo precedente
    conservata con `PreviousCycleOwner.activate` tranne le chiavi invalidate; test.
  - **LSb-2 — scritture del cutover** (divisa il 2026-11-05 in LSb-2a/2b/2c, tutte decise):
    - **LSb-2a — scrittura forzata e presenza iniziale** (riunita il 2026-11-05; D-LS-5):
      riscrittura dei canali degli Actuator con fingerprint semantico cambiato, riasserendo la
      baseline al primo ciclo dopo lo swap (Layer 0 §5.1.1.1); test delle riscritture automatiche di
      Sensor e Fusion transitive (Layer 2 §2.5); presenza iniziale non disponibile all'avvio e allo
      swap con la sorgente `layer2.presence_household.untracked` (Layer 2 §2.8.1, CA4-158/165),
      registrata in horizon, `baseline_keys` e loss-stream binding; rimozione del builder; i test
      che contano i fatti del primo ciclo vedono il fatto di presenza.
    - **LSb-2b — fatti terminali** (dimensionata il 2026-11-06, 2 comportamenti; D-LS-6):
      `available=False` terminale dei claim rimossi o rilocati allo swap, inclusi i canali degli
      Actuator rimossi (CA4-186), e riconciliazione degli orfani all'avvio con una proiezione
      dell'ultimo record durevole che non richiede il decoder del valore (Layer 0 §4.7, CA4-187).
      Registrazioni nella stessa slice: `stream_ref` derivato dall'identità dello stream (D-LS-6);
      `Layer2CutoverPlan` trasporta `changed_actuators` e l'adapter usa il piano come unica fonte
      per gli Actuator cambiati e per `emit_initial_unavailable_presence` (review di `3ab6bb18`).
    - **LSb-2c — recovery ed episodi:** snapshot di recovery degli Actuator allo swap (Layer 2 §2.5,
      Layer 0 §7.4); episodi Casa conservati per i resolver non impattati (Layer 4 §8, §9.3).
    - **LSb-2d — correzioni dalla review di `ad894155`/`1171b0d1`** (approvata 2026-11-06, dopo
      S2b-1): (1) `stream_ref` senza famiglia del producer, come da D-LS-6 corretta;
      `terminal_loss_binding` usa la stessa funzione e non mappa più `FactSource` su una famiglia;
      test: aggiunta della prima Person tracciata con swap di `presence.household` da presenza non
      tracciata a Fusion, e riavvio con lo stesso store. (2) Una sola fonte per i fatti terminali:
      `Layer2CutoverPlan.terminal_unavailable_keys` calcolato una volta dagli state claim composti;
      rimossi il campo non letto di `compare_layer2_candidates` e i parametri opzionali con
      fallback; nessun default per `changed_actuators` e `latest_state_headers`. (3) Episodi Casa:
      conservati per resolver con stesso id e stesso execution fingerprint, senza filtro sugli
      input di Layer 2 (Layer 4 §8: una modifica upstream solo semantica mantiene il resolver;
      §9.3: il baseline si azzera solo al restart o a un reload impattato).
- **S2b — change set successiva, Layer 5: modifiche** (divisa il 2026-11-04, Layer 5 §4.2):
  - **S2b-1 — replace e rivalidazione:** generazione di configurazione successiva sulla stessa
    radice, ritorno in `notification_only`, job futuri cancellati, Reaction non toccate intatte.
  - **S2b-2 — rinomina:** `display_name` nel payload, nell'archivio e nel catalogo, escluso dai
    fingerprint, stessa generazione, unicità dei nomi effettivi (Layer 2 §2.7).
  - **S2b-3 — rimozione:** radice conservata; autorità disabilitata, job cancellati, avvisi e
    richieste di consenso chiusi (`authorization_disabled`), hold invalidati (`authority_revoked`),
    fatto finale `available=False`, entità HA tolta (Layer 8 §10.2). IMb riusa questi effetti.
    Nella stessa slice (review di `d9cdf8e8`, AGENTS.md principio 7): gli id delle Reaction
    sostituite e rimosse sono calcolati una sola volta dalle edit di Layer 5 e trasportati nella
    composizione; `active_cycle.py` (cancellazione job), `startup_runtime.py` (generazioni
    successive) e `restage_routine_reactions` li leggono da lì invece di rifiltrare le edit grezze.
- **IMa — indice d'impatto, classificazione** (approvata 2026-11-04, dopo S2b): indice delle
  dipendenze di Layer 0 §4.7 per i consumatori di Layer 4/5, voci `breaking`/`semantic_only`,
  record e fingerprint d'impatto, conferma; misura prima dell'avvio.
  Nella stessa slice (review di `a27ddb71`/`05788e6a`, registrazioni): (1) le label dei
  descriptor di Reaction sono caricate una volta nell'adapter e passate allo staging come
  parametro; `stage_routine_reactions` non legge file (AGENTS.md principi 4-5); (2) gli id
  sostituiti, rimossi e rinominati sono calcolati una volta in `stage_change_set_preview`;
  niente default sui campi di `ChangeSetPreview`, niente parametro opzionale con fallback in
  `restage_routine_reactions`, nessun rifiltro delle edit grezze (AGENTS.md principio 7); (3)
  CA4-188: `decode_successor_change_set` rifiuta `rename` per ogni kind diverso da `reaction`
  (oggi un `rename` di Layer 2 con payload null cade nel ramo `remove` e cancella l'oggetto);
  test con i marker `CA4-188/S1`–`S6`.
  (4) Review di `63dc21d2`: l'indice d'impatto delle Reaction usa le dichiarazioni già staged
  (Layer 0 §4.7 "from those declarations"): `RoutinePlan.trigger_key`/`guard_key` e i binding dei
  guard profile, invece di ricostruire le chiavi dal JSON di configurazione e di fissare
  `("occupancy", casa)`; `breaking` per un canale è il fallimento della validazione di staging
  esistente contro il candidato, non una copia delle sue regole (`where`, `hold_duration`) in
  `reaction_consumer_impact.py` (AGENTS.md principio 7).
- **IMb — `configuration_invalid`**: effetti di Layer 5 §4.2 su una Reaction `breaking`
  (transizione di autorità disabilitata, job futuri cancellati, fatto di decisione non
  disponibile), riusando gli effetti della rimozione di S2b.
  Persistenza dello stato (review di `9770c84a`; Layer 5 §4.2 righe 1764-1774: modo derivato, non
  memorizzato, finché un successore non valida): dopo un commit `breaking` la definizione resta
  nell'archivio; i change set successivi, `load_routine_plans` e l'indice d'impatto la riconoscono
  come non valida contro la composizione attiva e la saltano invece di fallire (oggi
  `restage_routine_reactions` solleva "Stored Layer-5 Reaction cannot be restaged" e l'indice
  solleva "Active Reaction has an undeclared fact binding"); un `replace` che valida la riattiva in
  `notification_only`. Riusare `invalidated_dependents` del manifest dove serve, nessun nuovo
  record. Test: commit breaking, poi un change set non correlato che applica, poi riavvio, poi
  rivalidazione.
- **IMb-r — correzioni dalla review di `651c1d70`** (approvata 2026-11-08, dopo I6c): (1)
  `ComposedGenerationManifest.invalidated_dependents` elenca solo i consumatori invalidati **da
  quel commit** (Layer 0 §4.7, riga 1655); oggi il set viene riportato in ogni manifest successivo.
  L'insieme corrente dei `configuration_invalid` si deriva dai manifest ("from each commit's
  invalidated dependents", Layer 8 riga 937): unione delle invalidazioni dopo che la configuration
  generation corrente della Reaction è diventata attiva, ricostruita all'avvio dalla storia dei
  manifest e aggiornata a ogni commit; un successore che valida la toglie (Layer 5 §4.2). Test:
  commit breaking, commit non correlato (il suo manifest non elenca la Reaction, che resta
  invalida), riavvio, rivalidazione. (2) Un solo punto che converte gli id `layer5:` /
  `layer5:guard_profile:` in insiemi tipizzati, al posto dei cinque filtri per prefisso; niente
  default `frozenset()` sui nuovi parametri `invalidated_ids` (AGENTS.md principio 7).
  (3) Laboratorio demo del 2026-11-09: HA segnala "Detected blocking call to read_text/open inside
  the event loop" in `reaction_resources.py:20` (label caricate in `async_setup`) e in
  `adapters/ha/panel.py` (`register_panel`); le letture di file all'avvio passano dall'executor di
  HA (`hass.async_add_executor_job`), una sola volta.
  (4) Review di `e474cb10`: un `replace` di Reaction senza `display_name` ha due regole diverse;
  la preview lo mostra come nome tolto (`successor_change_set.py`, normalizzazione a `None`),
  lo staging conserva il nome precedente (`routine_reaction_staging.py`, fallback a
  `definition.get("display_name")`). Il payload di `replace` è la definizione completa (Layer 8
  §6.2): `display_name` assente vale `None` anche nello staging; test con nome di base presente.
  (5) Un solo fingerprint di definizione per ogni kind (Layer 8 §6.2 "computed by Layer 8
  itself"): funzione pubblica usata da `object_websocket.py` e dai decoder, al posto
  dell'import di `_fingerprint` privato e dello SHA-256 ripetuto per i kind di Layer 5. (6)
  `object_diff`: i `field_path` seguono l'ordine di visita (chiavi ordinate, indici numerici)
  invece dell'ordinamento come stringhe (oggi `/bundle/10` precede `/bundle/2`); un cambio di tipo
  tra oggetto e valore semplice riporta entrambi i lati.
- **S3 — laboratorio della sequenza guidata.** Nell'HA isolato, via websocket: stanze → dispositivi
  → Person e Reaction → promozione e consenso → rinomina e rimozione, ogni passo applicato.
- **I6c — change set.** Barra delle modifiche, preview a tre blocchi con `ObjectDiff` (§6.3, CA4-181), apply con
  `operation_id` e rebase (§6.4), avviso all'uscita con modifiche non applicate.
- **I6d — azioni immediate e primo avvio.** Promozione, `consent_authority/stage`, consenso e revoca
  del residente con dialogo di conferma (§6.1), richieste di consenso da `todo` (CA4-183) e revoca dalla parte automazioni di `overview` (CA4-184); primo avvio (§11) ridotto agli stessi moduli in
  ordine stanze → dispositivi → persone → automazioni, senza mappa né suggerimenti.
- **I6e — laboratorio.** Il developer configura dal pannello la casa di I4h con una checklist;
  Claude verifica che la composizione salvata coincida con quella di I4h e ripete la prova di
  comportamento di I4h.
- **I6g — dettaglio e modifica degli oggetti** (approvata 2026-11-10, dopo I6e e prima di I6f):
  emersa in I6e, dove l'inspector mostra solo l'id e i moduli sono solo di aggiunta. Layer 8 §6.1
  ("Configuration edits": aggiungere, cambiare o rimuovere) e §6.2 (`replace`/`remove`/`rename`
  con `expected_fingerprint`); D-I6-4 limita i kind, non le operazioni. Per ogni kind di I6:
  (1) l'inspector mostra la definizione salvata in sola lettura da `objects/get`, con valori vuoti
  e `null` visibili; (2) "Modifica" apre il modulo esistente precompilato e mette in coda un
  `replace` con il fingerprint dell'oggetto; per le Reaction il solo nome resta `rename`
  (CA4-188); (3) "Rimuovi" mette in coda un `remove`, con la preview che mostra gli effetti
  (impatto IMa/IMb); (4) tutto passa dalla barra delle modifiche, dalla preview e dall'apply di
  I6c; nessun comando nuovo. Test Node dei moduli precompilati e prova nel laboratorio: modifica di
  `to_false` di una Fusion, rimozione di un sensore usato da una Reaction (breaking mostrato),
  rinomina di una Reaction.
- **I6g-r — correzioni Layer-5 dalla review di `f74307d4`** (approvata 2026-11-10):
  (1) re-add di Reaction e guard profile rimossi come generazioni successive delle radici
  esistenti, con Reaction `notification_only` senza autorità o consenso ereditati;
  (2) `replace` del guard profile con una nuova generazione append-only;
  (3) errori di validazione Layer-5 di Reaction salvate causati da modifiche del guard
  profile associati all'edit del guard profile;
  (4) drift check dei guard profile salvati contro la ricompilazione, salvo quelli
  sostituiti o rimossi;
  (5) inspector con definizione completa da `objects/get`, inclusi vuoti e `null`.
- **I6g-r2 — correzione F1 dalla review di `ca42d080`** (approvata 2026-11-12; D-I6-6,
  `testing/I6GR_CLAUDE_REVIEW.md`): (1) D-I6-6 per re-add e `replace`: l'id della generazione
  successiva non dipende più dall'id del layer5 salvato; (2) regressione re-add che fallisce su
  `ca42d080`: due cicli rimozione/ri-aggiunta con configurazione identica, indici 0, 1, 2, id
  distinti, apply riuscito; (3) promozione dopo il primo re-add: dopo il secondo
  `notification_only`, senza autorità né consenso; (4) `replace` X→Y→X→Y: indici contigui, id
  distinti; (5) restart dopo re-add e dopo `replace`: il restage riproduce l'archivio salvato;
  (6) nessun test ricalcola la formula dell'id (F2); (7) marker `CA4-191/S<k>` sui test esistenti
  che coprono gli scenari, motivazione nel commit per quelli scoperti (F3); (8) gate completi,
  C-08 sulle righe cambiate di staging e storage.
- **I6f — grafica del pannello e avatar** (approvata 2026-11-08, dopo I6e; il 2026-11-14 lo sviluppatore ha spostato la parte (1) dopo CF, a sistema stabilizzato; parte (2) avatar fatta in `4f227593`/`a1556371`):
  (1) passaggio grafico rispetto al mockup di D-I6-5: scheda automazione (stato, "perché" in
  linguaggio semplice, riga tecnica solo admin), spaziature, gerarchia del testo, stati vuoti e di
  errore, larghezza sotto 900 px, tema chiaro e scuro, colori dalle variabili del tema HA;
  (2) avatar della casa nell'header (Layer 8 §5.5, CA4-189): precedenza fissa, stagione dalla data
  locale e dall'emisfero, solo residenti (gli altri vedono `home`), `{state, season}` nel risultato
  di `overview`, 28 WebP 256×256 da `docs/assets/heima-avatar-kit/webp/` copiati nel pacchetto del
  frontend (esclusi `*_away_alarm*`), GIF dello stato solo senza `prefers-reduced-motion`, testo
  alternativo `en`/`it`; test con i marker `CA4-189/S1`–`S8`. Il kit resta non tracciato al suo
  posto. Accettazione: confronto in laboratorio sezione per sezione con il mockup, lista delle
  differenze chiusa (dopo CF, decisione 2026-11-14).

**CF — config flow minimo (prima di I7, approvato 2026-11-04).** Il config flow crea solo
l'integrazione (Layer 8 §2 L8-C1, §11); l'avvio passa da `async_setup` (YAML) a
`async_setup_entry`; laboratorio e script aggiornati.

**Ordine approvato (2026-11-04):** R2 → I6b-2 (moduli) → S1a → S1b → S1c → S2a → LSa-1 → LSa-2 → LSa-3 → LSb → S2b-1 → LSb-2d → S2b-2 → S2b-3 → IMa → IMb → S3 → I6c → IMb-r → I6d → I6e → I6g → I6g-r → I6g-r2 → I6f (2) avatar →
CF → I6f (1) grafica → AD → I7 (ordine CF/I6f (1) rivisto 2026-11-14; AD inserito 2026-11-15).

### AD. Guardia `ambient_dark` (CA4-192, prima di I7)

Approvata 2026-11-15 per la parità con la cucina V2 (`room_smart_lighting_assist`: accende solo se
la stanza è buia). Registro chiuso delle guard capability con `occupancy` e `ambient_dark`
(Layer 5 §3.2) al posto del binding `occupancy` fisso; validatore di staging (FusionRule
`numeric.hysteresis_condition.v1` `below` su Sensor `lx` o `external.solar_elevation`; Location
stanza del soggetto, Zone che la contiene o casa); valutatore all'ammissione; un binding opzionale
presente blocca come uno richiesto; binding nel guard profile dal pannello; Sensor lux e Fusion da
Devices (nessun preset). Accettazione: CA4-192/S1–S12 coperti, gate completi, prova nel laboratorio
isolato. **Stato:** completata 2026-11-15 (S10 senza codice shading/`quiet_hours.v1`;
cablaggio live dei Sensor solari aperto) — `testing/AD_AMBIENT_DARK_EVIDENCE.md`.

### AD-r. Codifica dei payload e delle definizioni canoniche (CA4-193, prima di I7)

Approvata 2026-11-15 (CA4-193 D1–D4, planning `25e6f517`). Ogni payload `add`/`replace`, la
definizione canonica dietro `expected_fingerprint` e la definizione di `objects/get` sono la parte
scritta dall'amministratore del dataclass proprietario dello spec, campo per campo (regola JSON
canonica di Layer 1, tutti i campi, `null`), con `kind` snake_case sui membri di unioni di
dataclass. L'archivio Layer-2 (`$type/$fields`, Layer 0) non cambia. Implementa Codex.

- **AD-r1 (Layer 2):** codifica/decodifica generica tra dataclass dello spec e JSON; proiezioni
  per `room`, `opening`, `sensor`, `fusion_rule`, `actuator`, `person`; decoder del change set
  (prima installazione e successor), definizione canonica e fingerprint, `objects/get`; form del
  pannello (scelta del `kind` per le unioni); fixture e script del laboratorio. Accettazione:
  CA4-193/S1–S8, S10; gate completi; prova nel laboratorio isolato (preview/apply e restart).
- **AD-r2 (Layer 5):** `guard_profile` `{guard_profile_id, subject, bindings}` con binding
  `{capability, canonical_binding}`; `reaction` con i campi di configurazione del descriptor in
  `canonical_descriptor_configuration`; definizione canonica, `objects/get`, pannello, fixture,
  laboratorio (incluso `ad_ambient_dark_acceptance.py`). Accettazione: CA4-193/S9, S11–S13, nessuna
  regressione CA4-192; gate completi; prova nel laboratorio isolato.

### I7. Installazione a casa e raccolta per il learning

- **Decisione:** sostituzione diretta di V2 (opzione C): si disinstalla V2, nessun dato V2 viene
  migrato (Layer 3 §2, "No V2 model migration"). Le due reaction V2 della cucina
  (`room_smart_lighting_assist` per l'accensione con lux basso, `room_vacancy_lighting_off` 120 s su
  `light.cucina` e `light.cucina_finestra_cucina`) si ricreano come Reaction V3 dal pannello:
  un bundle all'ingresso con binding `ambient_dark` (AD) e due Reaction di spegnimento per
  vacanza (percorso a membro singolo, Layer 5 §7.0.4). Person V3 legate solo a utenti e Person HA
  esistenti (2026-11-15).
- **Script di audit (2026-11-15):** script offline in sola lettura su una copia di
  `heima_v3.sqlite3` che decodifica i fatti con il codec esistente e riporta conteggi, continuità,
  `FactSource` e catene decisione→apply. Mini-spec da approvare prima del codice. I diagnostics
  scaricabili di Layer 8 §14.1 (esclusi da I7: non includono lo storico dei fatti e richiedono store
  nuovi in ~6 layer) diventano una fase dopo I8.
- **Risultato:** V3 in produzione a casa con la configurazione reale; Layer 3 raccoglie storia ed
  episodi senza ancora produrre proposte. Ogni installazione a casa richiede l'autorizzazione esplicita
  dello sviluppatore.
- **Accettazione:** una settimana di funzionamento senza errori di runtime; la Reaction della cucina
  si comporta come in V2 o meglio; fatti e provenienza verificati con gli script di audit.
- **Stato: ACCETTATO (2026-12-01, decisione dello sviluppatore).** Evidenza sulla copia del DB di
  produzione (deploy `36b58b1d`, finestra 2026-11-27 15:23Z → 2026-12-01 09:20Z): nessun `ERROR`
  Heima nei log HA; audit offline con integrità `ok`, 0 anomalie, 0 righe rifiutate, 0 gap, 56.440
  fatti, 256 catene decisione→apply tutte collegate e confermate fisicamente, interruzioni tutte
  chiuse. Cucina: 50 accensioni ammesse, 40 bloccate da `ambient_dark` (23 luce naturale ≥ 300 lx,
  10 luci già accese, 4 recuperate dalla continuazione CA4-202, 3 latch self-lit). Eccezione nota
  accettata: il latch self-lit di `ambient_dark` (CA4-222) resta con le soglie 180/300, senza
  tampone; si risolve in I9b. Note non bloccanti: warning HA di deprecazione
  `device_registry.devices`, setup dell'entry Heima ~60 s all'avvio di HA, dispatch seriale dei
  membri di un bundle (~1 s tra le luci).

### After I7 — admin form usability (developer decision 2026-11-17, mandatory)

The I7 home configuration showed that the panel forms are too hard to use. Do both items right
after I7 is accepted, before I8 work starts, unless the developer reorders them explicitly.

1. **Implement L8 §6.5 configuration suggestions (CA4-107)** as specified: Rooms from HA areas,
   Sensors from Layer 2 §3.4 discovery candidates, device siblings, the Person `ha_user_id` from the
   linked HA user, and their use in the §11 first start. Decided in the spec; not implemented
   (excluded from I6 above).
2. **Open a new CA4 on L8 form presentation** (not in the spec today): closed vocabularies as
   choice widgets instead of free text; HA references (`ha_person_id`, `entity_id`, areas) chosen
   from HA registries; purpose templates that prefill or hide technical fields (unit contract,
   reliability, correlation group, recovery role). Also fix the `unknown_reference` error without
   `reference_kind` on the Person form and audit `StagingFailure` paths without a field.
   Opened and specified as CA4-198 (Layer 8 §6.6).

### Post-I7 slice map (2026-11-20, planning `1f771f0d`)

Order and size of the work up to the next two home deployments. Each slice has at most five
intervention points (distinct behaviors). The final Codex prompt of a slice is written only when
the slice starts, after a fresh spec check and claim audit: line references drift with every
commit. Every home deployment needs the developer's explicit authorization.

**Block D1 — behavior fixes from the I7 home audit (then deployment D1).**
Microtasks: `docs/v3/D1_MICROTASKS.md`.

1. **CA4-200-B2** — Layer-5 restage mismatch at bootstrap (L0 §4.7 "Restage mismatch", §10.1).
   Prompt ready (2026-11-20). Points: move bootstrap staging out of `adapters/ha` into `runtime`;
   per-Reaction Layer-5 restage (rejected → breaking invalidation, S7; different plan → mismatch,
   S2); in-memory activation without write (S2, S8, S10); health cause (S2, S3, S10); successor
   commit rejection (S4). S5 is a test only. Gate: `--coverage-gate CA4-200`.
2. **CA4-202** — guard-vetoed `state_transition` continuation (L5 §5.1 "Guard-vetoed
   continuation"). The immediate routine path mints `reaction_activation_id` per snapshot
   (`active_cycle_execution.py` `_admit_evaluation`) and keeps no open activation; the delayed path
   already has `RoutineDelayOwner`. Points:
   - a. process-local open-activation owner per `(reaction_id, configuration_generation_id)`:
     activation id, last guard values; restart forgets it;
   - b. keep open on `guards_unsatisfied`, `action_guard_active` or `abstained` for an unavailable
     required input; retire on any other admission result (admitted, `already_satisfied`,
     `manual_hold_active`, notification-only, consent-awaiting);
   - c. while open and the trigger key's current value is `to_value`: a change of a bound guard
     value or recovery of a required input requests one evaluation with the trigger satisfied;
     no other cycle attempts admission; decision records keep the activation id;
   - d. retire on a valid trigger value other than `to_value`, on authority revocation and on
     configuration replacement (the same hooks that drive `RoutineDelayOwner.cancel_reactions`
     and `retain_automatic`);
     an unavailable trigger key keeps it open without an attempt; a physical change edge on a
     member channel whose `origin` is not `heima` retires it (planning correction `CA4-202`,
     2026-11-20).
   Tests: CA4-202 S1–S12, S15–S17. Expected exemptions: S13 (no routine `occurrence` trigger in code)
   and S14 (no cover member or other admission guard capability in the routine contract).
3. **CA4-194b** — editable `stability` of the core-generated occupancy rules (developer decision
   2026-11-20: in D1, so the kitchen exit dwell can be tuned after the deployment, for example
   after adding a presence Sensor). L2 §2.6.1/§2.8.2: only `stability` is editable and an input
   change keeps it; L8 §11 Devices view lists each generated rule read-only with its derived inputs
   and only `stability` editable. Edit encoding: L8 §6.2 "Core-generated objects" (CA4-203,
   planning `67210e01`): only `replace`, other fields `unsupported`, `add`/`remove` `conflict`,
   edited value stored with the generated rule and reapplied at re-derivation. Scenarios: CA4-194
   S13, S14; CA4-196 S12; CA4-203 S1–S8, S11 (S9, S10 need Layer 3: I9).
4. **Deployment D1** (after B2, CA4-202 and CA4-194b; authorization required). Brings: CA4-195,
   CA4-196 generated Room rule (kitchen stability 120 s, editable), CA4-197a, CA4-200 bootstrap
   upgrade, CA4-202, CA4-194b.
   Before it: rerun the opt-in home-copy restart test on a fresh copy. After it, in the panel:
   remove the casa `occupancy` binding from guard profile `cucina_spegnimento` (CA4-195; allowed
   only from this version).

**Post-D1 fix (first, before block D2).**

4a. **ADOPT-1** — CA4-207 dependent Reaction adoption (L8 §6.1, §6.3, §13; L0 §4.7; L5 §3.2,
    §4.2; planning `96477d6f`). Origin: after deployment D1 (2026-11-24) the replace of
    `cucina_spegnimento` (used by two Reactions) answered "validation unavailable". Points:
    - a. defect: a guard-profile replace used by a retained Reaction stages as a `breaking` impact
      entry for that Reaction (`configuration_invalid` at commit), never the unbound `conflict`
      "Stored Layer-5 Reaction differs from current core staging" (`routine_reaction_staging.py`);
      regression test first, failing on `f4fcccd0`;
    - b. preview: each `breaking` Reaction entry carries what the panel needs to add its
      revalidation `replace`; a failing revalidation is bound to that Reaction (CA4-180);
    - c. `objects/get` of a guard profile carries `used_by` (Reaction ids of current generations);
    - d. panel: "Adopt this change" / "Adopt in all" in the preview effects block, re-staged
      preview, trial/consent text; `used_by` list and consequence text on the guard-profile form.
    The result must not depend on the order of edits in the session (CA4-207 S9).
    Scenarios: CA4-207 S1–S9.

**Block D2 — "After I7" form usability (then deployment D2).** Suggestions first: the purpose
templates of the forms (L8 §6.6) are exactly the Layer 2 prefill rules that the suggestions use,
so they are built once, in the backend, in SUG-2.
Microtasks: `docs/v3/D2_MICROTASKS.md` (planning `849aba8f`; CA4-208 environmental prefill ids;
other `review_required` Sensor prefill is CA4-209, out of D2).

5. **SUG-1** — `suggestions/list` core (L8 §6.5). Admin-only websocket query; pure runtime
   function over the active generation and an adapter-read HA snapshot (area, floor, label,
   device, entity, person registries). Sources: `ha_area` (Room: name, floor from the HA floor
   level), `ha_label` and `floor` (Zone, Layer 1 §6, §7.1), `device_sibling`, `person_user`.
   `SuggestionKey`; a satisfied suggestion disappears (CA4-197 S8, CA4-196 S20).
6. **SUG-2** — Layer 2 prefill rules as one backend module, used by SUG and FORM: `discovery_entity`
   (`EnvironmentalDiscoveryCandidate`, L2 §3.4: `auto_compatible` slots and the occupancy
   evidence candidate with `<room_id>_<kind>` ids and suffixes, CA4-196 S16–S19) and
   `actuator_entity` (L2 §6.1 catalog rows with `auto`/`review_required`, `<room_id>_<channel_kind>`
   ids and suffixes, CA4-197 S1, S2, S6, S7, S9, S10).
7. **SUG-3** — dismissal: installation-wide `SuggestionKey` set in HA's storage helper, never in the
   composed generation; "show dismissed" and restore; keys whose source disappeared are dropped;
   recomputed on restart (CA4-197 S15).
8. **SUG-4** — panel surfaces: House (rooms, zones), Devices (Sensors under the suggested Room,
   Actuators, device siblings), People (`ha_user_id`). Accepting opens the prefilled add form with
   every required decision marked and mandatory; multiple selection for rooms from areas and for
   Actuators of one Room and one catalog row with shared decisions (CA4-197 S11, S12, S16). First
   start (L8 §11) uses the same list.
9. **FORM-1** — `forms/schema` (L8 §6.6): one `FormSchema` per `object_kind` derived from the
   owning dataclasses, core registries (channel catalog rows, formulas, resolver kinds) and active
   generation ids; admin-only; never changes validation (CA4-198 S4, S10, S11, S13).
10. **FORM-2** — purpose templates from the SUG-2 prefill rules; template choice and filtered entity
   picker produce exactly the suggestion prefill (CA4-198 S1, S3, S7).
11. **FORM-3** — panel renderer (`frontend/src/forms.js` today holds hard-coded templates):
    choice widgets with translation keys, HA picker components with the schema filter, the closed
    Advanced section that opens on a field error, required decisions, pending `add` ids in
    reference choices, HA person → `ha_user_id`, entity → `device_id` (CA4-198 S2, S5, S6, S8, S9,
    S12). Includes the audit of `StagingFailure` paths without a field. If it measures more than
    five points, split by object kind.
12. **INFO-1** — CA4-206 build and runtime info (L8 §14.2, §5.2, §13; planning `76bbf643`).
    Origin: deployment D1 (2026-11-24) could not be confirmed from the panel. Points:
    - a. build identity: `build_fingerprint` (content hash of the loaded package, once at load, in
      an executor); `frontend/build.js` embeds `panel_bundle_id` in the bundle and writes the build
      record (`panel_bundle_id`, optional `source_revision`);
    - b. `restart_required`: `system/info` rehashes the files on disk and compares;
    - c. `system/info` admin query with the `versions` section (core, HA, Python, process start,
      last System commit, active generation, persisted schemas, Layer 0 §4.7 code-upgrade
      versions); works with health `error`, in recovery and without a manifest;
    - d. `session` carries the served `panel_bundle_id`; the §5.2 "panel outdated" banner for
      every role, after the unreachable states;
    - e. panel System section with only the Info view at `/heima/system/info`.
    The §14.1 download is not implemented at HEAD (`8fb954dc`); when it lands it reuses the
    `versions` builder. Scenarios: CA4-206 S1–S7, S9–S11; S8 waits for §14.1.
13. **Deployment D2** (authorization required).

Out of these blocks, with the reason:
- `extension_requirement` suggestions: Layer 7 extensions are not implemented.
- CA4-199 derived learning instances and CA4-201 (learned-Reaction guard profile chosen at
  acceptance, specified 2026-11-20): Layer 3 has staging primitives only and an empty layer generation; both belong to I9.
  Fact retention keeps at least 14 days per `fact_type` (L0 §4.3), so I9 learns from the history
  of the last 14 days at its start.

### I8. Minimal notifications (Layer 6)

**Approved decomposition (2026-12-01, planning `cc35a440`).** I8 kinds: `system.health`
(L0 §10.1, L6 §4.2, §11) and `reaction.consent_request` (L5 §6.0 "Household consent request
notice"), with the generic shared Layer-6 infrastructure. Layer 6 has no code today. Already
present: `ResponseIngress` (not instantiated in production), `CommittedStateObservers`,
`RuntimeHealthTracker` (its occurrence is discarded in `HealthProjection._refresh` today), the
`FactTypeClaim`s of the eight kinds, the consent authority and the panel `set_consent`, and the
`todo` query with `consent_request`.

Out of I8, with the reason (developer decision 2026-12-01):
- `proposal.review_pending` and the §6.3 digest: no producer before I9 (P-13); they go to I9.
- `reaction.follow_up`: Layer-5 producer and the wait for the `prepared` intent (L0 §4.5.1);
  it goes to I8b.
- `automation.availability`, `reaction.advisory`, `reaction.action_notice`, the `house` audience
  and `HouseEndpoint`: no producer or registered descriptor; they come with their producers.
- Preferences §5.4 and `notifications/history`: a missing entry means default (L6 §5.4); a later
  slice.
- `recovery.confirmation_request`: the L0 §7.4.1 runtime is not wired in production
  (`compose_recovery_bootstrap` has no caller); the L6 kind comes with that wiring (D2).

Slices (at most five points each; the Codex prompt is written at the start of each slice):
1. **N1 — outbox and operational event** (L0 §4.5, L1 §3.1): `OperationalEventValue`; outbox
   store; `ready` and audit fact in one transaction; `delivered`/`retired` with exact retry and
   conflict; recovery read of `ready` records; write kind in `persistence_write_failing`; `ready`
   kept beyond retention; next-cycle admission of the pair and delivery before commit (CA4-224).
   Acceptance: L0 §14 outbox and append-path bullets; L6 §14 "Each Initial-V3 kind".
2. **N2 — L6 generation and recipients** (L6 §5.1, §5.2, §10; L8 §6.2 `layer6` objects):
   `recipient` and `family_options` (no house endpoints); §5.1 staging with `notify.*`
   validation; `residents`, `administrators` and `consent_authorities` audiences; empty impact;
   forms from `forms/schema`. Acceptance: L6 §14 CA4-118.
3. **N3 — kind registry, adapters and templates** (L6 §4, §6.1, §7.4, §7.6, §8): descriptors
   for `system.health` and `reaction.consent_request`; validation, fact, `notification_key`, tag;
   bootstrap check of the family tables; en/it templates within 120/600 bytes.
4. **N4a — delivery** (L6 §7.1, §7.2, §7.3 fallback, §7.8, §11): scheduler rebuilt from the
   outbox; `notify.*` with tag, url, actions and priority; `persistent_notification` fallback
   without content; `heima_notification` event; redelivery after restart.
5. **N4b — retries, clearing, retirement** (L6 §7.3, §7.4, §7.5): retries at 30 s / 2 min /
   10 min with `AtJob`; fallback after the last retry; a failed fallback stays `ready`;
   `clear_notification`; retirement counters.
6. **N5 — quiet hours** (L6 §6.2; L2 §3 casa `quiet_hours.active` producer): registration of the
   boolean producer; subscription; hold and release; silenced families; CA4-77 exemption; wait for
   the initial value after restart.
7. **N6 — health** (L6 §11 CA4-109): consumer of the tracker occurrence; delivery from memory with
   failing writes; fallback with no manifest; `causes_changed` audit only. Acceptance: L6 §14
   `system.health` bullet.
8. **N7 — consent end to end** (L5 §6.0, L0 §5.1.3, L6 §7.7, §9.3): process `ResponseIngress`
   with an HA authentication port; declaration on `opened`, withdrawal on `closed`, `reissued` at
   restart; `mobile_app_notification_action` listener to the ingress; `grant`/`decline` with the
   same authority rule as the panel command.
9. **N8 — L8 surfaces** (L8 §5, §5.1; L6 §12): addresses `/heima/todo/request/<id>` and
   `/heima/system/health`; todo items with `response_request_id`; admin Notifications section with
   recipients and family options; warning for an unreachable audience.
10. **Deployment** (authorization required). I8 acceptance: health and consent received on the
    phone at home, consent answered from the phone, no runtime errors.

**Spec question closed (CA4-224, planning `2d9ac6cb`).** A pair of audit fact and `ready` produced
outside a cycle is admitted by the next cycle (coordinator `AppendOrder`, buffer, queue) and
commits in its end-of-cycle batch; with no manifest it waits for the first cycle after
activation; when the batch fails or no manifest is active, it is delivered once from memory and
the committing batch records `ready` and `delivered` (L0 §4.5, L6 §11).

### I8b. Resident follow-up (after I8, decision 2026-12-01)

`reaction.follow_up` (L5 §6.0 "Resident follow-up operational event", L0 §4.5.1, L6 §9.1):
`prepared` intent with a bounded acknowledgement wait, occurrence, and `interrupted_before_outcome`
finalization at restart. Spec and acceptance to be broken down at the start of the step.

### I9. First learned proposal end to end

`ActuationRoutinePatternModel-v1` on the data collected since I7 → proposal → review in the
panel → consent → active Reaction. Spec and acceptance to be broken down at the start of the step.

### I9b. Light compensation for the room's lamps (CA4-222, decision 2026-12-01)

Right after I9, on the same foundations (derived L3 instances and the adoption chain). Spec closed
in planning `cc35a440` (review `docs/specs/v3/reviews/CA4-222.md`, 24 scenarios). Content: the L3
`light_contribution` profile of `EnvironmentalEpisodeLearner` with `StratifiedResponseModel` and
its calibration; the derived instance per lux Sensor; the adoption chain of L2 serving roles
(`pinned`/`bounded_adaptive`, an out-of-bound revision is rejected); the
`illuminance.light_compensation.v1` formula, channel inputs and serving roles in L2 §5.3; the core
derivation `light_compensation.<sensor_id>` (L2 §2.6.3); `ambient_dark` on the compensated fact
(L5 §3.2); the CA4-209 prefill and the non-blocking warning (L8 §6.6). The L2/L5/L8 parts have no
effect without the L3 part (seed = no compensation), so they are not done earlier. Until then the
kitchen uses the manual exit threshold (770 lx). To verify at the start: whether channel state is
already published when Fusions are evaluated in the same cycle. After I9b: CA4-223 (control toward
an illuminance setpoint, `TODO` in planning today), to be specified before any code.

### I9c. `presence`, `occupied_without_residents` and `activity` claims in the active cycle (decision 2026-12-01)

After I9b. Today the active cycle resolves only `room_occupancy` and `casa_occupancy`
(`semantic_occupancy_cycle.py`); `presence`, `occupied_without_residents` and the four `activity`
profiles exist only as staged definitions (validation, DAG, fingerprints).

- **Spec:** Layer 4 §9.2 (`presence`, CA4-120; `occupied_without_residents`, CA4-122), §9.3
  (`presence.departure/return` episodes), §9.4–§9.7 (`activity` kernel and the `cooking`,
  `sleeping`, `relax`, `working` profiles), §6 (signal gateway); Layer 8 §10 (`Household presence`
  and `Activity` entities), §5.5 (avatar, CA4-189).
- **Order:** `presence` → `occupied_without_residents` → `presence` episodes → `activity` kernel
  with the direct anchors (`cooking`: `appliance.cooking_heat_source_active.*`; `sleeping`:
  `sleep.session_active`) → HA entities → avatar. The `presence`/`occupied_without_residents`
  order is already fixed in the CA4-118–126 sequence below.
- **Known limit:** `relax` and `working` accept only `indirect.semantic_assist.v1` (L4 §9.6–§9.7,
  L3 §4.4 contracts `activity.<id>.indirect.v1`). Without the L3 learners that produce these
  signals they publish only `available=False`, as the `positive_only` mode requires; the learners
  are not in this slice.
- **Clarify in planning before the avatar part:** L8 §5.5 selects the avatar from a *casa-scoped*
  `activity.sleeping|working|relax` claim with value `True`, while L4 §9.5–§9.7 defines these
  profiles as *room-scoped* with value `active`. Open a CA4 or a clarification; do not resolve it
  in code.
- **Lab acceptance:** departure/return of the last resident changes `presence` and its HA entity
  and emits the episodes; a guest in the house with no resident home gives
  `occupied_without_residents = True`; a cooktop turned on gives an active `activity.cooking` in
  the kitchen; after a restart the entities are `unavailable` until the first committed value.
- Spec and microtasks to be broken down at the start of the step, after a fresh spec check.

### I10 e successivi

Ritardo di uscita appreso, altri descriptor Initial-V3, mappa, storia e spiegazioni, facet di colore
e luminosità della luce (con la decisione sul ripristino dopo un giro dell'interruttore). L'ordine si
decide alla chiusura di I9.

## Riconciliazione planning 23d3e9d — 2026-10-21

Prima di riprendere A3, correggere due violazioni del contratto ora autorevole:
il claim riservato `system.health` mancante e due Sensor candidati sullo
stesso readable signal path. Ciascuna correzione è un blocco separato con
regressione fallente, cinque tecniche, gate V3 completo e commit. Il resto
degli impatti CA4-133–150 è classificato in
`testing/SPEC_RECONCILIATION_20261021.md` per A4/B1/C1/C2/D2. Poi continuare
A3, A4, B1 e C1 nell'ordine di dipendenza già definito sotto.

## Integrazione CA4-118–126 — ordine delle dipendenze (2026-10-19)

Queste voci sono lavoro futuro, non sottosistemi implementati in questo blocco.
La [review delle specifiche](reviews/PEOPLE_MODEL_SPEC_REVIEW_20261019.md)
registra le decisioni ancora necessarie; non anticiparne l'esito nel codice.

1. **Base Layer 0/1 e ingressi autenticati:** completare A1–A4 sotto, poi
   l'assegnazione verificata di `UserActor` al confine HA, il controllo delle
   richieste e l'adapter manuale con prova non falsificabile. I tipi di
   provenienza e i claim staged sono allineati, ma non danno autorità.
2. **Registry Layer 2:** comporre `Person`, Sensors di persona e la fusione
   `presence.household` insieme alla casa `occupancy.physical`; aggiungere il
   produttore dichiarato `household.guest_stay`/`household.planned_absence`, i
   calendar requirement e le dichiarazioni persistenti. Chiudere prima i
   rilievi sulla namespace evidenza e sulla prova della classificazione.
3. **Semantica Layer 4 e apprendimento Layer 3:** risolvere in ordine
   `occupancy`, `presence`, `occupied_without_residents`; usare le due facts di
   contesto per censura storica ed astensione live, dopo la decisione sulla
   differenza tra slot e subject.
4. **Programmi Layer 5:** integrare consenso dei residenti, controllo manuale,
   pausa dei programmi di assenza, traiettoria comfort, simulazione presenza e
   `safety.posture_check` solo dopo le facts upstream. Risolvere il limite
   dei 14 giorni e dei parametri di recupero prima dell'attivazione.
5. **Delivery Layer 6 e UI Layer 8:** comporre recipients, audiences, endpoint
   di casa e registri di testo; quindi collegare la proiezione di
   raggiungibilità al last-resort Layer 0, i comandi di dichiarazione, le
   entità read-only e `UserControlScope`. Verificare restart e cambio
   generazione con la proiezione concordata.

Stato verificato il 2026-10-19: implementazione `feat/v3-implementation`
(HEAD da `git log`, blocco CA4-118–126 documentato qui); specifiche autorevoli in
`../ha-heima-component-v3-planning` a `bea1204`, working tree pulito. La
[review preliminare](testing/V3_FULL_REVIEW_20261019.md) conserva i rilievi
raccolti ma il suo ordine di sviluppo è superato. Le specifiche normative sono
il registro e i contratti Layer 0–6/8 del worktree di planning; un checkpoint o
una suite verde non sostituisce l'accettazione del contratto.

## Stato reale e regole di avanzamento

- Esistono primitive Layer 0/1, schema SQLite e un owner di ciclo limitato a
  batch di fact senza perdite. Sono candidati Room, Zone, Topology e Sensor.
  Il bootstrap HA apre prudentemente un gap di processo. Non esiste un manifest
  attivo; nessuna fonte HA alimenta ancora un ciclo completo e durevole.
- Lo schema delle tabelle per fact, clock, perdita e baseline è preparato al
  bootstrap, ma questo non prova che le rispettive obbligazioni siano composte
  e scritte. L'owner corrente ammette batch di eventi preparati e marker di
  cicli vuoti; audit indipendente e perdita non sono ancora composti.
- La collisione tra nomi espliciti di Opening è corretta. Resta aperta la
  verifica dei nomi effettivi composti con i fallback delle lingue distribuite.
- Una lettura HA isolata può verificare l'adapter prima dell'attivazione, ma
  **non** è una prova di ciclo attivo, intake completo o chiusura del gap.
- I candidati restano distinti dalla configurazione attiva. Nessun record
  fittizio sostituisce una definizione Layer 2–6 realmente staged e validata.
  Chiusura del gap e completezza storica richiedono inventario completo dei
  produttori attivi, fresh intake autentico, obbligazioni durabili e prova di
  generazione composta attiva.

Per ogni blocco comportamentale: ricostruire il requisito nel planning corrente,
scrivere prima una regressione che fallisce per i bug, applicare le cinque
tecniche secondo il rigore proporzionale (P-14) e le mutazioni con mutmut (C-05);
eseguire test mirati, suite V3 completa, Ruff lint e format, mypy, `git diff
--check`, review del diff e aggiornare `WORKING_CONTEXT.md` ed evidenze.
Completare un blocco verificato con commit DCO. Le prove live usano soltanto
l'istanza HA V3 isolata. Niente modifiche V2, push, merge o deployment impliciti.

## Fase A — completare la base Layer 0/1

### A1. Owner di ammissione e inventario completo — **in corso**

- **Dipende da:** owner fact-only, `StateAcceptanceCoordinator`,
  `CycleAppendAccounting`, `FactRetryQueue`, `SQLiteWriterHost`.
- **Motivo:** oggi un COMMIT di fact/marker include eventi già preparati e
  cicli vuoti, ma non audit indipendenti o l'intero set di produttori. Non può certificare
  una sorgente o un ciclo completo (Layer 0 §§4.1, 4.4, 4.6; Layer 1 §3).
- **Risultato:** un'unica ammissione coordinata assegna append order, registra
  l'obbligazione prima della coda e conserva errori e mancati produttori come
  impedimenti espliciti. L'inventario dei produttori è tipizzato e proviene
  solo da una generazione validata; in sua assenza la prova resta incompleta.
- **Accettazione:** nessun append/audit/evento ammesso è omesso; i cicli
  realmente vuoti hanno un confine verificabile; nessun successo fact-only
  concede `inventory_complete`, watermark o chiusura del gap.
- **Test necessari:** matrice state/event/empty/audit e ammissione fallita;
  confini ordine/zero/ultimo append; MC/DC della completezza; proprietà di
  conservazione delle obbligazioni; mutanti che omettono una registrazione o
  accettano un inventario parziale. SQLite reale per i receipt successivi.
- **Sblocca:** A2 e la prova di ciclo completo, ancora senza intake HA.

Primi sottoblocchi completati: il fact-only owner rifiuta un'obbligazione
indipendente registrata prima del seal o prima del dispatch e registra un
marker contabilizzato anche per un ciclo completato senza nuove fact;
evidenze in `testing/A1_INDEPENDENT_OBLIGATION.md` e
`testing/A1_EMPTY_CYCLE_MARKER.md`.

Il percorso storage per eventi già preparati è ora presente e verificato in
`testing/A1_EVENT_BATCH.md`. Resta l'ammissione autentica da un produttore
attivo, con deduplicazione specifica della famiglia, e la scrittura delle
obbligazioni di audit indipendenti; A1 non è concluso.

**Confine di dipendenza:** A2 usa il meccanismo A1 già verificato e continua a
fallire chiuso per audit e produttori non dimostrati. L'accettazione finale
dell'inventario A1 richiede C3 (generazione Layer 2–6 valida e attiva) e D1
(fresh intake e set completo dei produttori). Gli audit di outbox e hold
richiedono i rispettivi owner reali; non si costruiscono record segnaposto per
anticipare questa prova. Questo non anticipa lo sviluppo dei Layer 3–6: i
meccanismi di persistenza Layer 0/1 proseguono in A2–A4.

### A2. Persistenza atomica, overflow e receipt esatti

Primo sottoblocco completato: `QueueAttemptBatchWrite` compone SQL atomico
da uno snapshot originale della coda per bindings, loss stream/global, fact e
marker di ciclo, e seed di baseline. I test con writer trattenuto coprono
perdite sorte durante un write precedente; evidenza in
`testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`. Il secondo sottoblocco gestisce
lease con piu cicli e sonda il ciclo precedente nella transazione che dichiara
la perdita dopo un receipt incerto; rigetta risultati parziali o cambiati.
Un terzo sottoblocco, `OverflowCycleOwner`, contabilizza un singolo ciclo con
overflow precedente al dispatch: registra fact, perdita e marker, verifica la
lease originale e riconosce la coda soltanto dopo il settlement abbinato.
Evidenza in `testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`. Il quarto sottoblocco
collega due cicli fact-only quando il secondo scarta un fact del primo write
ancora in volo: probe exact/absent, disposizione originale e settlement
abbinato sono verificati in `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`.
Il receipt incerto del follow-up ora usa un probe exact/absent dell'intero batch
e riautentica la stessa lease nel settlement; prova nello stesso documento.
Anche l'evizione parziale del vecchio batch è riconciliata: retained fact nel
ciclo originale quando assente, probe dell'intero batch quando già durabile.
L'overflow globale sorto durante il vecchio write è ora composito con un ID
stabile di epoca e un probe exact/absent dell'epoca e dei cicli.
Il probe del batch ora include il seed di baseline e la generazione globale;
rigetta seed mancanti, invalidazioni cambiate e due seed della stessa chiave.
Prova in `testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`.
`OverflowCycleOwner` ora collega un seed fornito dal chiamante al riferimento
originale trattenuto, lo omette se quel fatto viene scartato e lo committa
atomicamente con fact, perdita e marker. L'autorità di freschezza resta al
produttore e l'owner in-flight non compone ancora i seed.
Un batch successivo può ora includere nella propria lease riferimenti del
predecessore dal receipt incerto: prova atomicamente il batch precedente come
durabile esatto e scrive solo i nuovi cicli. L'owner lo usa per ammettere
un ulteriore gruppo mentre riconcilia.
Il probe ora copre anche batch con soli fact/marker di ciclo, senza metadata
di perdita o baseline, e distingue assenza, esattezza e stato parziale.
L'owner in-flight ora compone piu cicli completati dietro il primo write, con
marker e obblighi distinti. L'ammissione durante un follow-up incerto è
possibile in un ulteriore gruppo di cicli, sia mentre il worker scrive sia
dopo un receipt fallito/incerto. Il gruppo precedente viene provato esatto o
assente prima della transazione successiva. Rimane la compattazione degli
obblighi durante un outage lungo.
`AccountingInventory` ora può rilasciare l'oggetto di un fact/audit scartato
lasciando la sequenza pending; solo il callback SQL abbinato può risolvere
un prefisso dimenticato come perdita dichiarata. Evidenza in
`testing/A2_COMPACT_PENDING_ACCOUNTING.md`. `OverflowCycleOwner` ora collega
le evizioni effettive a quel prefisso, trattiene solo i fact in coda e
accorpa gli obblighi di perdita per stream; il contatore degli append non
trattiene piu un set di ordinali. Resta da applicare la stessa disciplina
all'owner in-flight e da limitare i boundary di ciclo nella coda.
L'owner ora riusa lo stesso perimetro dopo un successo pulito, compresi cicli
senza perdita e receipt ordinari incerti; un nuovo ciclo senza perdita non
richiede che il marker precedente già riconosciuto rimanga nella coda.
L'owner in-flight ora compatta i fact scartati prima del tentativo follow-up,
con un obbligo di perdita per gruppo di ammissioni e un prefisso dimenticato
legato al callback SQL. Restano le coorti gia tentate e incerte durante retry
ripetuti, i boundary di ciclo nel budget e la baseline.
Quando un follow-up termina con successo mentre un nuovo ciclo e gia stato
ammesso, l'owner ora rilascia i record del gruppo confermato e conserva i
limiti di perdita tardivi per il gruppo successivo. Il callback usa il
prefisso dimenticato congelato al dispatch; test con worker trattenuto e
perdita nel ciclo successivo in
`testing/A2_COMPACT_PENDING_ACCOUNTING.md`.
Gli audit event hanno ora una registrazione esplicita sia in
`OverflowCycleOwner` sia nell'owner in-flight, con il medesimo receipt atomico
del fact/loss/marker; prova
in `testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`. Nessuno di questi sottoblocchi da autorita ai produttori o
completezza all'inventario A1.

Verifica A2 del 2026-10-20: i tre owner di ciclo ora usano boundary
canonici caricati nel budget condiviso; l'owner in-flight compone anche seed,
perdita globale e coorti successive. Un prefisso con receipt incerto ma SQL
esatto viene contabilizzato prima del ciclo successivo, senza trattenere una
catena crescente di prove. L'audit dei meccanismi contro Layer 0 §§4.2,
4.4 e 4.6 non ha trovato una difformità concreta; dettagli e limiti in
`testing/A2_CONTRACT_AUDIT.md`. Il wiring HA/health, il reader storico e lo
stop ordinato restano rispettivamente nei blocchi runtime A3/A4. Il finding
di specifica `F-L0-06` resta pendente per la decisione sul watermark A3.

- **Dipende da:** meccanismo di admission/accounting A1 già verificato e tabelle
  create al bootstrap; l'autorità completa dei produttori resta un gate D1.
- **Motivo:** perdite di coda, invalidazione delle baseline, audit e continuità
  devono restare coerenti con fact e marker anche se un write è in volo
  (Layer 0 §§4.1, 4.4, 4.6).
- **Risultato:** owner della transazione e dei retry compone le scritture
  richieste, tratta perdita originale e loss metadata separatamente, conferma
  soltanto il membership del callback SQL abbinato al COMMIT originale.
- **Accettazione:** errore, cancellazione, overflow protetto e COMMIT incerto
  non fanno avanzare queue ack o watermark; il replay usa gli stessi riferimenti
  ed è idempotente; un nuovo loss non viene cancellato da un write precedente.
- **Test necessari:** SQLite reale con writer trattenuto e failpoint
  prima/durante/dopo COMMIT; confini budget e ordini concorrenti; MC/DC dei
  gate receipt; proprietà di non-regressione e replay; mutanti su membership,
  ordine e loss. Misurare il costo della mass eviction nel laboratorio senza
  introdurre una soglia non approvata.
- **Sblocca:** A3, shutdown verificabile e continuità durabile.

### A3. Watermark, coverage e lettura storica Layer 0/1

- **Dipende da:** A1–A2.
- **Motivo:** gli SQL di processo, clock, stream e queue esistono in parte,
  ma nessun reader compone tutte le cause di incompletezza con i record
  trattenuti (Layer 0 §§4.1, 4.3–4.4).
- **Risultato:** watermark da prefisso contabilizzato completo; lettura
  storica unica per record, retention, process gap, clock gap, queue/global
  loss, stream validity e baseline. Il dato non dimostrato rimane `unknown`.
- **Accettazione:** nessuna query attraversa un gap dichiarando copertura
  completa; troncamento, limiti temporali e replay sono coerenti; un ciclo
  senza tutti i produttori non avanza il watermark.
- **Test necessari:** tabella di combinazioni di gap e retention; limiti
  inclusivi/esclusivi; MC/DC dei predicati completezza; proprietà di monotonia
  e di impossibilità di "resuscitare" record invalidati; mutanti di clipping,
  watermark e unione delle cause; SQLite su disco e riavvio.
- **Sblocca:** una verifica storica end to end quando esisterà intake attivo.

### A4. Ciclo runtime, clock, recovery e stop ordinato — **meccanismi completati**

- **Dipende da:** A1–A3; il collegamento a produttori reali segue B1/C3.
- **Motivo:** le primitive temporali e di interruzione non hanno ancora un
  owner lifecycle che controlli intake, valutazione, drain, chiusura e stop
  (Layer 0 §§3.5, 4.1, 4.4, 7–9).
- **Risultato:** runner Layer 0/1 con un solo cycle instant e generazione
  trattenuta per ciclo, `previous_cycle` e current view senza letture miste;
  restart/clock discontinuity conservativi; stop pulito soltanto dopo drain
  e prova di durabilità. Le funzioni dipendenti da Layer 5/6 rimangono
  esplicitamente non accettate fino alla fase D.
- **Accettazione:** nessun cambio di generazione a metà ciclo; nessun gap
  chiuso da un semplice marker; crash e stop incompleto riaprono/servono
  copertura incompleta; nessun I/O bloccante sull'event loop HA.
- **Test necessari:** matrice start/stop/crash/restart, clock forward/back,
  empty/busy cycle; limiti delle finestre e del drain; MC/DC di clean stop;
  proprietà di snapshot e idempotenza; mutanti dei fence; process kill reale
  attorno ai confini SQLite.
- **Sblocca:** collegamento al vero adapter HA e milestone M1.

Verifica dei meccanismi isolati: `testing/A4_MECHANISM_CLOSURE.md` (2026-10-23).
Il completamento di A4 non certifica ancora M1 nel suo complesso né il wiring
dei produttori B1/C3/D1 o le funzioni Layer 5/6 della fase D.

**Milestone M1:** meccanismi Layer 0/1 con invarianti e persistenza verificati
in isolamento. Non equivale ancora a "funzionanti con HA reale" e non chiude
nessun gap: manca una sorgente attiva validata.

## Fase B — attraversare il confine HA con il minimo Layer 2 necessario

### B1. Ingresso Sensor reale da HA V3 isolato

Primi sottoblocchi: assessment puro delle condizioni di disponibilità Sensor
(`testing/B1_SENSOR_ASSESSMENT.md`) e reader State/attribute/calendar in memoria
(`testing/B1_HA_SENSOR_READER.md`). Il ponte `testing/B1_SENSOR_ADMISSION.md`
costruisce un `HouseFact` con fonte e generazione trattenute; il probe nel lab
HA V3 ha verificato State reale, `last_reported`, deriva unità e fact. Restano
la sorgente calendario attiva e il collegamento alla coda/inventario D1. Il
primo meccanismo della timeline calendario è verificato in
`testing/B1_CALENDAR_TIMELINE.md`. La vista `active_now` congelata al confine
Sensor è verificata in `testing/B1_CALENDAR_SENSOR_VIEW.md`. Il fetch/parse
asincrono da `calendar.get_events` è verificato in
`testing/B1_HA_CALENDAR_PROVIDER.md`. La schedulazione per cambio/boundary e
il probe con un calendario reale nel lab sono verificati in
`testing/B1_CALENDAR_REFRESH_LIFECYCLE.md`; resta il collegamento alla
generazione valida e al ciclo attivo con inventario completo.

- **Dipende da:** M1; candidati Sensor/Room/Zone/Topology, senza attivarli.
- **Motivo:** Layer 0/1 non può provare fresh intake con porte di test inventate.
  Occorre un ingresso Layer 2 autentico prima del resto dei registry (Layer 2
  §§3.1–3.3, 4; Layer 1 §§3–4).
- **Risultato:** adapter per HA State/attribute/calendar e interpretazione
  Sensor in `HouseFact`/`Provenance`, con unità, età, bounds, unavailable,
  source-shape drift e diagnostica. La prova usa oggetti HA reali nel lab.
- **Accettazione:** dati assenti, stantii, non numerici, fuori bounds o
  incompatibili producono l'esito prescritto; lettura corrente HA non viene
  spacciata per misura nuova del dispositivo; candidate config non diventa
  attiva tramite il probe.
- **Test necessari:** tabella sorgente/shape/validità; età e bounds ±epsilon;
  MC/DC dei gate di disponibilità; proprietà di unità/provenienza; mutanti;
  probe e scenario live nella sola istanza HA V3 isolata.
- **Sblocca:** il percorso dati reale verso il runner, condizionato a un
  manifest valido; rende misurabile il gap tra M1 e M2.

**Milestone M2 (parziale):** Layer 0/1 e Layer 2 minimo elaborano input HA
reali nel laboratorio, ma senza manifest attivo non dichiarano ciclo attivo,
fresh intake completo o storico completo.

## Fase C — generazione composta valida prima dell'attivazione

### C1. Completare Layer 2 RegistryGeneration

La composizione di un candidato unico per registri spaziali, Person,
contesto dichiarato, Sensor, Fusion, Actuator e set Recovery è verificata in
`testing/C1_REGISTRY_CANDIDATE.md`. Restano fingerprint semantici e manifest,
indice cross-layer, commit atomico e attivazione nel lifecycle. Il controllo
delle unità dei claim Formula segue CA4-153 (`668c43d`): contratto valore
tipizzato e validator a quattro argomenti. Il tipo e i validator numerici puri
sono verificati; derivazione DAG e integrazione nel registro restano C1.
I fingerprint semantici di Person e Actuator sono ora esposti nei rispettivi
inventari immutabili (`testing/C1_PERSON_ACTUATOR_FINGERPRINTS.md`); il
confronto degli impatti tra generazioni resta da costruire.
Il fingerprint semantico Fusion risolto è verificato in
`testing/C1_FUSION_SEMANTIC_FINGERPRINT.md`.
Il fingerprint semantico Sensor risolto è verificato in
`testing/C1_SENSOR_SEMANTIC_FINGERPRINT.md`. Il confronto degli impatti,
fingerprint completi della definizione e manifest composto restano aperti
oltre il delta locale Layer 2.
Il delta locale Layer 2 tra candidati, con chiusura transitiva del DAG e
indirizzi di riscrittura/terminazione, è verificato in
`testing/C1_LAYER2_IMPACT_DELTA.md`. Restano la classificazione cross-layer,
la conferma amministrativa, il manifest e il cutover atomico.
Le dichiarazioni `previous_cycle` e la selezione dei reset/retention Fusion
sono preparate da un piano puro verificato in
`testing/C1_LAYER2_CUTOVER_PLAN.md`; l'applicazione ai proprietari runtime,
incluso il riarmo dei timer conservati, resta da implementare.
Il ribinding puro dello stato Fusion non impattato alla nuova generazione
è verificato in `testing/C1_FUSION_STABILITY_REBASE.md`; il timer deve ancora
essere riarmato dal proprietario del ciclo al cutover.
Il riarmo elapsed con scadenza invariata, rivalutazione immediata se già
scaduta e settlement della scadenza non rappresentabile è verificato in
`testing/C1_FUSION_CUTOVER_REARM.md`. Resta il collegamento al cutover
atomico della generazione composta.
L'applicazione seriale del piano ai timer/stati Fusion, con risultati
immutabili da installare nel nuovo owner, è verificata in
`testing/C1_FUSION_CUTOVER_APPLY.md`; mancano il manifest durevole e il
passaggio degli owner tra cicli.
Il nuovo proprietario Fusion installa una sola volta lo stato retained
preparato, prima del primo ciclo e per la generazione composta corretta;
prova in `testing/C1_FUSION_CUTOVER_INSTALL.md`. Resta il passaggio atomico
del proprietario al confine del ciclo.
Il fingerprint completo della definizione Layer 2, distinto dai fingerprint
semantici, è verificato in `testing/C1_REGISTRY_DEFINITION_FINGERPRINT.md`.
Il record durevole Layer 2 usa esattamente quei byte e il loro SHA-256;
staging e roundtrip SQL sono verificati in
`testing/C1_LAYER2_DURABLE_RECORD.md`. Mancano la decodifica reversibile,
la composizione validata con Layer 3–6 e il cutover del manifest composto.
Il reader dello storico verifica ora anche lo SHA-256 dei byte Layer 2 al
riavvio; prova in `testing/C1_LAYER2_READ_DIGEST.md`.
Il reader dell'envelope Layer 2 verifica tipo, campi e fingerprint risolti e
restituisce due sezioni canoniche immutabili; prova in
`testing/C1_LAYER2_ARCHIVE_ENVELOPE.md`. Restano la ricostruzione tipizzata
e lo staging contro registrazioni core e snapshot HA freschi.
Le dichiarazioni Room/Zone/ruoli/Opening sono ora ricostruite tipizzate e
ristadiate contro uno snapshot HA fresco; prova in
`testing/C1_SPATIAL_ARCHIVE_DECODE.md`. Restano gli altri registri Layer 2.
Person, sorgenti calendario del contesto dichiarato e default guest sono ora
ricostruiti tipizzati e ristadiati contro inventari HA freschi; prova in
`testing/C1_CONTEXT_ARCHIVE_DECODE.md`.
Le definizioni Actuator archiviate sono ora ricostruite tipizzate e
ristadiate contro binding core e snapshot HA correnti; il set Recovery segue
le tre policy previste. Prova in `testing/C1_ACTUATOR_ARCHIVE_DECODE.md`.
La ricostruzione tipizzata di Sensor e Fusion è ora implementata in
`decode_layer2_sensor_inventory.py`, `decode_layer2_fusion.py` e
`restage_supported_layer2_archive.py`, con test dedicati in `tests/v3/storage`.
Restano la composizione e l'attivazione della generazione completa cross-layer.
Il record d'impatto canonico della composizione lega base, fingerprint dei
cinque layer e cause ordinate; prova in
`testing/C1_COMPOSED_IMPACT_RECORD.md`. Mancano la classificazione dei
consumer cross-layer e la conferma/attivazione del manifest.
La guardia pura della conferma controlla base attiva, fingerprint esaminato e
integrità del preview; prova in
`testing/C1_IMPACT_CONFIRMATION_GUARD.md`. La guardia resta da collegare al
comando autenticato.
La verifica del preview e della conferma è ora eseguita nella transazione
SQLite del manifest, con retry identico senza scritture; prova in
`testing/C1_CONFIRMED_COMPOSED_SQL.md`. Restano autenticazione del comando,
validazione cross-layer e swap degli owner al confine del ciclo.
Il comando composto passa ora nel writer host condiviso e rende il risultato
solo dopo settlement abbinato; prova in
`testing/C1_COMPOSED_WRITER_HANDOFF.md`.

I produttori core derivati da `Person` ora generano un Sensor di evidenza per
persona, la Fusion `presence.household` per i soli residenti tracciati e il
claim senza regola nel caso zero tracciati; prova in
`testing/C1_PERSON_PRODUCERS.md`. Restano l'emissione iniziale unavailable,
i diagnostici HA e la composizione/attivazione completa della generazione.
Il builder del fatto iniziale unavailable e del diagnostico interno, vincolato
alla generazione attiva, è verificato in
`testing/C1_INITIAL_UNAVAILABLE_PRESENCE.md`; resta la chiamata una sola volta
dal lifecycle di attivazione, con ammissione e pubblicazione del diagnostico.
La preparazione dei comandi di dichiarazione `household/declare` e
`household/end` è verificata in `testing/C1_DECLARATION_COMMANDS.md`;
il loro ingresso autenticato e l'uso del writer host restano da collegare.
Lo storage SQLite append only delle dichiarazioni, con revisione atomica,
retry esatto per `operation_id` e lettura dopo restart, è verificato in
`testing/C1_DECLARATION_SQLITE.md`.
Il handoff transazionale al writer host è verificato in
`testing/C1_DECLARATION_WRITER.md`; resta il comando websocket autenticato
e la pubblicazione verso il valutatore del ciclo.

Primo sottoblocco Actuator candidato: endpoint/Opening/canale e identità
Recovery congelate in `testing/C1_ACTUATOR_CANDIDATE.md`. Fusion, registro
core dei binding, nomi effettivi cross-registry e composizione completa
restano aperti.
Il candidato Fusion non-formula valida claim, riferimenti, copertura e DAG
in `testing/C1_FUSION_DEPENDENCY_CANDIDATE.md`; Formula e valutazione reale
restano aperti.
Le forme di stabilità e i riepiloghi cumulativi delle latenze sono verificati
in `testing/C1_FUSION_STABILITY_PATHS.md`; il runtime dwell/grace resta aperto.
Il catalogo Formula bootstrap-only e il confine JSON sono verificati in
`testing/C1_FORMULA_REGISTRY_CORE.md`; il binding Formula con permessi
`previous_cycle` e destinazione core è verificato in
`testing/C1_FORMULA_FUSION_BINDING.md`. Formule core ed esecuzione restano aperte.
Il confine comune di esecuzione Formula, inclusi floor di disponibilità,
validazione del risultato e confidence, è verificato in
`testing/C1_FORMULA_RESULT_BOUNDARY.md`; la valutazione Fusion integrata resta aperta.
I quattro meccanismi generici hanno ora un valutatore puro per disponibilità,
voti e confidence in `testing/C1_GENERIC_FUSION_EVALUATION.md`; emissione,
stabilità e valutazione Formula integrata restano aperte.
Il percorso sorgente Fusion ha un fingerprint stabile verificato in
`testing/C1_FUSION_ROUTE_FINGERPRINT.md`; il fatto derivato non è ancora emesso.
Le tre funzioni confidence sono ora centralizzate in Layer 1 e usate dai
valutatori Formula/Fusion; correzione verificata in
`testing/L1_CENTRAL_CONFIDENCE.md`.
Il port analyzer con route variabile e guardia di generazione attiva è
verificato in `testing/C1_VARIABLE_ROUTE_PRODUCER.md`; il composer C1 deve
ancora legarlo ai claim Fusion autentici.
L'assemblaggio di un singolo fatto Fusion da valutazione, route e port
attivo è verificato in `testing/C1_FUSION_FACT_COMPOSITION.md`; dwell/grace,
ciclo DAG e composer generazionale restano aperti.
Il nucleo puro dwell/grace con token e scadenze è verificato in
`testing/C1_FUSION_STABILITY_RUNTIME.md`; l'adapter `AtJob` e il ciclo DAG
restano aperti.
L'adapter elapsed `AtJob` è verificato in
`testing/C1_FUSION_DEADLINE_ATJOB.md`; il callback deve ancora essere
connesso al ricalcolo mirato del DAG.
L'ordine di ricalcolo mirato per ciascuna regola Fusion è congelato nello
staging in `testing/C1_FUSION_TARGETED_DAG_ORDER.md`; il callback deve ancora
eseguire il ciclo e pubblicare gli esiti.
L'ammissione dei fatti analyzer con route variabile condivide indice, ordine,
deduplicazione e diagnostica del coordinatore dei fatti di stato; prova in
`testing/C1_VARIABLE_ROUTE_ADMISSION.md`. Resta da collegare il ciclo Fusion.
La risoluzione degli input Fusion conserva le posizioni configurate, usa la
memoria del ciclo precedente solo per self-memory Formula e materializza
assenze indisponibili solo per la valutazione; prova in
`testing/C1_FUSION_INPUT_RESOLUTION.md`. Resta il binding dei port al ciclo.
Le viste live sono ora collegate all'indice di stato e allo snapshot sigillato
attraverso una chiave WHAT+WHERE validata; prova in
`testing/C1_FUSION_LIVE_INPUT_VIEWS.md`. Resta il fallback del produttore
autentico e l'esecuzione del callback sotto lease.
Il fallback indisponibile di un input mancante usa ora il port Sensor o Fusion
autentico della generazione attiva senza pubblicare un fatto; prova in
`testing/C1_FUSION_UNAVAILABLE_FALLBACK.md`. Resta l'esecuzione del DAG.
Un passo Fusion risolve gli input live, costruisce il candidato autentico e
calcola dwell/grace contro l'ultimo output committato senza effetti; prova in
`testing/C1_FUSION_RULE_STEP.md`. Resta l'applicazione seriale di timer,
ammissione e forwarding nell'ordine DAG.
Il settlement del deadline scarta lo stato pending se un nuovo arm non è
rappresentabile, conservando il contatore token; prova in
`testing/C1_FUSION_DEADLINE_SETTLEMENT.md`.
Il proprietario seriale del ciclo Fusion esegue il DAG dopo la barriera di
intake, pubblica e inoltra ogni antenato prima dei discendenti, e verifica
generazione/token dei callback per il ricalcolo mirato da input freschi;
prova in `testing/C1_FUSION_CYCLE_OWNER.md`. Resta da collegare il callback
al lease esterno e comporre la generazione C1 completa.
Il callback elapsed dispone ora di un ponte che apre e chiude il lease
`Layer01CycleRunner`, sigilla i fatti finali dichiarati e abortisce sugli
errori; prova in `testing/C1_FUSION_DEADLINE_CYCLE.md`. Restano il wiring
dell'adapter HA e il composer C1.
La configurazione JSON della Formula core `physical_evidence.weighted_evidence`
è compilata in un tipo immutabile con indici, pesi e soglie validati; prova
in `testing/C1_PHYSICAL_EVIDENCE_CONFIG.md`. Restano il binding dei profili
Sensor, la valutazione e la registrazione core.
La valutazione pura dell'evidenza fisica riduce i gruppi correlati, scarta
i conflitti e calcola scorciatoia immediata, soglie e confidence categorica;
prova in `testing/C1_PHYSICAL_EVIDENCE_COMPUTE.md`. Restano binding Sensor e
registrazione nel catalogo core.
Lo staging delle classificazioni `Person` con ruolo e link utente verifica
gli ID contro snapshot dei registri HA e congela le mappe del candidato;
prova in `testing/C1_PERSON_CANDIDATE.md`. Restano i produttori core derivati
e l'inclusione nella generazione composta.
Le sorgenti calendario dichiarate di §2.9 e i default delle stanze ospiti
sono candidati immutabili con riferimenti HA/Room verificati e classifier
separati per i due fatti; prova in `testing/C1_DECLARED_CONTEXT_CANDIDATE.md`.
Restano la vista calendario congelata di Layer 0 e i due calcoli runtime.
Le sorgenti dichiarate generano ora un `CalendarViewRequirement` per coppia
categoria/calendario, con orizzonte fisso di un'ora o 14 giorni; prova in
`testing/C1_DECLARED_CALENDAR_REQUIREMENTS.md`. Restano il collegamento
alla cache e i due calcoli runtime.
La vista calendario congelata cattura letture attive/future dal cache dopo
il primo refresh per entità, conserva lo stato `failed` e calcola un
fingerprint canonico; prova in `testing/C1_FROZEN_CALENDAR_VIEW.md`. Resta
il collegamento al ciclo composto e i due calcoli runtime.
Il runner ora espone la vista congelata solo sotto lease attivo e dopo la
barriera di intake già catturata; prova in
`testing/C1_CALENDAR_VIEW_CYCLE_LEASE.md`. Restano i calcoli dei due fatti
dichiarati e l'inclusione nel ciclo composto.
Il calcolo puro di `household.guest_stay` unisce finestre attive e
dichiarazioni panel, conserva l'indisponibilità del calendario salvo una
dichiarazione attiva e filtra le Room rimosse; prova in
`testing/C1_GUEST_STAY_EVALUATION.md`. Restano persistenza/autorizzazione
delle dichiarazioni e l'integrazione nel ciclo composto.
Il calcolo puro di `household.planned_absence` unisce intervalli calendario
e dichiarazioni attive, coalescendo sovrapposizioni/adiacenze e limitando
l'estremo finale all'orizzonte di 14 giorni; prova in
`testing/C1_PLANNED_ABSENCE_EVALUATION.md`. Resta l'integrazione nel ciclo
e la persistenza/autorizzazione delle dichiarazioni.

- **Dipende da:** B1 e candidati spaziali esistenti.
- **Motivo:** un Sensor candidate non definisce tutti i produttori; Fusion e
  Actuator e la validazione dei nomi effettivi sono ancora assenti (Layer 1
  §§6–7; Layer 2 §§2.3–2.7, 3–6).
- **Risultato:** staging immutabile di Room/Zone/Topology/Sensor/Fusion/Actuator,
  DAG, formule, unicità, riferimenti e fingerprint semantici. I nomi Opening
  effettivi usano i renderer/locale realmente distribuiti.
- **Accettazione:** ogni produttore e canale è enumerabile e univoco; riferimenti
  inesistenti, cicli, collisioni explicit/fallback e claim incompatibili sono
  rifiutati. Nulla viene attivato dal solo staging.
- **Test necessari:** matrici di tipi e dipendenze, cardinalità e limiti dei
  nomi, MC/DC di validazione, proprietà DAG/unicità, mutanti su collisioni e
  fingerprint; test con casi HA rappresentativi.
- **Sblocca:** inventario autorevole per A1/A4 e dipendenze Layer 3–6.

### C2. Staging reale Layer 3–6 e impatto cross-layer

> Superata come fase separata dal riordino P-16 (2026-10-28): ogni layer viene staged quando un passo I1–I4 lo consuma. I criteri sotto restano validi per quel lavoro.

- **Dipende da:** C1, contratti Layer 3–6 correnti.
- **Motivo:** la specifica Layer 0 §4.7 richiede riferimenti validati per tutti
  i layer della composizione, non segnaposto. Le interfacce L0 per outbox,
  hold e recovery vanno verificate contro i rispettivi consumatori.
- **Risultato:** definizioni e validatori reali per Learning, Semantic,
  Action/Reaction e Notification; verifica riferimenti, dipendenze e impatto
  delle modifiche in una candidata composta.
- **Accettazione:** nessun layer richiesto è una definizione fittizia; ogni
  riferimento risolve e ogni incompatibilità blocca lo staging; il candidato
  resta distinto dall'attivo e da uno stato "complete" non dimostrato.
- **Test necessari:** matrice modifiche compatibili/breaking e riferimenti;
  limiti di cardinalità/tempi; MC/DC dei gate d'impatto; proprietà di
  determinismo della validazione; mutanti sui riferimenti; suite V3 completa.
- **Sblocca:** C3.

### C3. Commit atomico e attivazione della generazione composta

- **Dipende da:** C1–C2, A4 e controllo actor/preview/confirmation.
- **Motivo:** lo storage del manifest da solo non garantisce validazione
  semantica, base CAS o swap al confine del ciclo (Layer 0 §4.7; Layer 2 §2.5).
- **Risultato:** staging, preview d'impatto, actor autenticato, conferma del
  fingerprint, CAS della base, transazione SQLite atomica e puntatore attivo
  scambiato al cycle boundary; restart ricostruisce tutti i layer.
- **Accettazione:** manifest attivo contiene soltanto definizioni reali e
  validate; un fallimento lascia precedente generazione e pointer invariati;
  nessun ciclo legge un mix di generazioni.
- **Test necessari:** decision table autorizzazione/CAS/impact; confini
  effective_at; MC/DC dei gate; proprietà di atomicità e idempotenza; mutanti
  su pointer e receipt; crash/restart SQLite e prova sull'HA V3 isolato.
- **Sblocca:** inventario attivo certificabile e milestone M3.

**Milestone M3:** prima generazione composta Layer 2–6 valida e attiva.
Questo è il prerequisito, non la prova, dell'intake HA completo.

## Fase D — completamento end to end e chiusura dei gap

### D1. Ciclo attivo HA, intake completo e storico

- **Dipende da:** M3, A1–A4 e B1.
- **Motivo:** solo il manifest attivo può determinare il set completo di
  binding e produttori di ogni ciclo (Layer 0 §§4.1, 4.4, 4.6–4.7).
- **Risultato:** lease della generazione, fresh read di tutti i binding attivi,
  valutazione completa, accounting di fact/audit/loss, COMMIT e historical
  assessment. La chiusura process/global è una transizione separata.
- **Accettazione:** fonte mancante, drift, perdita, writer incerto o produttore
  non contabilizzato impediscono la chiusura; fresh intake valido e ogni
  obbligazione durabile possono chiudere il gap al confine previsto. Il reader
  racconta la stessa copertura dopo restart.
- **Test necessari:** istanza HA V3 isolata con manifest reale, state/
  attribute/calendar, stall del writer, overflow, cambio generazione,
  shutdown e hard kill prima/durante/dopo COMMIT; decision table dei motivi
  di incompletezza, boundary temporali, MC/DC, proprietà di monotonia,
  mutanti sull'autorità di intake. Raccogliere DB e log diagnostici del lab.
- **Sblocca:** milestone M4, Layer 0/1 funzionanti con HA reale e una
  generazione composta valida; solo qui il gap di processo può essere chiuso
  se tutte le prove concrete sono soddisfatte.

### D2. Obbligazioni Layer 0 trasversali e accettazione completa

- **Dipende da:** D1 e implementazioni reali Layer 5/6.
- **Motivo:** outbox di notifiche, hold/divergence, Recovery/Checkpoint,
  observer e health richiedono produttori e consumatori effettivi; non si
  possono dichiarare completi con il solo percorso Sensor (Layer 0 §§4.5,
  4.8, 5–10).
- **Recovery confirmation (decision 2026-12-01):** wire the L0 §7.4.1 runtime in production
  (`compose_recovery_bootstrap`, recovery cycle, checkpoint, cutover, Layer-5
  `RecoveryProposalOutcome`) and, in the same slice, the Layer-6 kind
  `recovery.confirmation_request` (L6 §9.4) on the I8 infrastructure.
- **Risultato:** integrazione dei contratti trasversali, restart/replay e
  diagnostica; matrice di accettazione Layer 0/1 e Layer 2–6 aggiornata.
- **Accettazione:** ogni contratto richiesto ha owner, scenario positivo e
  negativo, prova di durabilità dove prescritta; eventuali decisioni CA4
  aperte restano esplicite e bloccano solo il comportamento dipendente.
- **Test necessari:** cinque tecniche su ogni nuovo comportamento; suite V3,
  Ruff, mypy, format, diff, mutazioni mirate e scenari HA/restart richiesti.
- **Sblocca:** una dichiarazione circoscritta e verificabile di conformità V3.

## Prossime azioni eseguibili

> Superata dal riordino P-16 (2026-10-28): la prossima azione è I1, vedi la sezione in testa e `WORKING_CONTEXT.md`.

1. **A1:** definire la matrice delle obbligazioni (state, event, audit,
   continuity, empty cycle, producer missing), poi aggiungere una regressione
   fallente e un'estensione piccola dell'owner. Conservare `inventory_complete`
   come prova assente finché manca la generazione validata.
2. **A2:** comporre perdita/baseline/receipt in SQLite, con in-flight overflow e
   replay dopo COMMIT incerto. Nessun watermark prima del prefisso completo.
3. **A3–A4:** reader storico e lifecycle/stop/crash Layer 0/1. Solo dopo questi
   blocchi passare a B1, l'adapter HA reale minimo.

Ogni azione si chiude separatamente con evidenze e commit DCO. Prima di
implementare una nuova regola, ricontrollare HEAD/status del planning e la
dependency closure del contratto interessato.
