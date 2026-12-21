# XAUUSD ML Liquidity-Response System — Research note (inspectie)

**Status:** RESEARCH ONLY — geen edge-claim; geen productie-/standaardconfig-wijziging.  
**Datum (Europe/Amsterdam):** 2026-12-11  
**Bron:** repository-inspectie (geen tests uitgevoerd; geen runtime-wijzigingen in die sessie).  
**Doel van dit bestand:** Claude / agents kunnen dit dossier **direct uit git** lezen als startcontext voor preregistratie.  
**Review (Claude op `15983d7`):** researchnote **APPROVE** voor B1–B3; **geen** toestemming voor empirische run, ML-code of merge. Draft PR #140 blijft open.

**Harde constraints (owner / AGENTS.md):**
- QuantAnalytics blijft read-only.
- Risk guards blijven deterministisch.
- Geen wijziging van bestaande strategie of standaardconfig (`xauusd.yaml`, `default.yaml`, production SQE).
- Geen `live --real` / broker-credentials / live-gate env keys.
- SIE blijft ON_HOLD.
- Master §13: geen ML vóór gevalideerde eenvoudige baseline. PROP-03 blijft geblokkeerd; M0.5 Slice A is gemerged, Slice B en PIT Gate A zijn nog geblokkeerd (zie §5).

---

## Verdict (kort)

Er bestaat **geen** “XAUUSD ML Liquidity-Response System” in de repo. Closest stack: SQE/`LiquiditySweep` + NY-sweep engines + de experimentele voorloper EXP-004. EXP-004/REJ-006 blijft een **apart open punt** (tegenstrijdige statussen; historische records niet aangepast) — zie §4. ML-implementatie is governance-technisch **BLOCKED** tot de vereiste data-/PIT-gates en een interpretable baseline zijn afgehandeld. **Owner-besluit volgorde (§6):** eerst PROP-01 en PROP-02 afronden (werkplan-volgorde); daarna pas preregistratie. Geen ML-code; geen run/merge-autorisatie vanuit de Claude-review van `15983d7`.

---

## 1. Hoe strategieën en events in QuantBuild zijn gedefinieerd

### Drie paden

Documentatie: `quantbuild/docs/IMPLEMENTING_NEW_STRATEGIES.md`, `quantbuild/docs/STRATEGY_SYSTEM_OVERVIEW.md`.

| Pad | Definitie | Kernbestanden / functies |
|-----|-----------|---------------------------|
| **SQE (default)** | YAML `strategy:` + ICT-modules → `run_sqe_conditions` | `quantbuild/src/quantbuild/strategies/sqe_xauusd.py` — `get_sqe_default_config`, `_compute_modules_once`, `run_sqe_conditions`; modules o.a. `strategy_modules/ict/liquidity_sweep.py` (`LiquiditySweepModule.calculate`) |
| **Dedicated engine** | `backtest.engine: <naam>` in `run_backtest` | Router: `quantbuild/src/quantbuild/backtest/engine.py`; dedicated engines staan onder `quantbuild/src/quantbuild/strategies/` (o.a. `ny_sweep_reversion_engine.py`, `ny_sweep_failure_reclaim_engine.py`, `bb_only_engine.py`, `macd_only_engine.py`). |
| **Script / research** | eigen orchestratie | `quantbuild/scripts/`, `quantbuild/src/quantbuild/research/sweep_m5_xauusd.py` |

### Module- en besluitcontract

- Module ABC: `quantbuild/src/quantbuild/strategy_modules/base.py` — `calculate`, `check_entry_condition`.
- Besluit: `quantbuild/src/quantbuild/models/signal_decision.py` — `SignalDecision(action, direction, confidence, decision_context)`.
- Configvoorbeeld (niet wijzigen als “standaard”): `quantbuild/configs/xauusd.yaml`.

### Events (beslisketen)

```text
signal_detected → signal_evaluated → risk_guard_decision → trade_action
(+ order_submitted / order_filled / trade_executed / trade_closed)
```

- Schema: `quantlog/src/quantlog/events/schema.py` (`DECISION_CHAIN_EVENT_TYPES`, `EVENT_PAYLOAD_REQUIRED`).
- Emitter: `quantbuild/src/quantbuild/execution/quantlog_emitter.py` (`QuantLogEmitter.emit`).
- Payload helpers: `quantbuild/src/quantbuild/execution/signal_evaluated_payload.py`.
- Demo-events: `examples/demo_quantlog_events.jsonl`.

---

## 2. Herbruikbare data-, backtest-, kosten- en risicomodellen

### Herbruikbaar

| Laag | Pad / functie | Opmerking |
|------|---------------|-----------|
| Data load | `quantbuild/src/quantbuild/io/parquet_loader.py` — `load_parquet`, `ensure_data` | Cache: `quantbuild/data/market_cache/<SYMBOL>/<tf>.parquet` |
| Fetch | `quantbuild/scripts/fetch_dukascopy_xauusd.py` | Spot XAUUSD research |
| Source policy | `quantbuild/src/quantbuild/io/research_source_policy.py` | Fail-closed: geen yfinance/GC=F als XAUUSD spot (DATA-002 I3) |
| Timezone | `quantbuild/src/quantbuild/io/timezone_canon.py` | UTC-naive canon |
| Backtest hub | `quantbuild/src/quantbuild/backtest/engine.py` — `run_backtest`, `_simulate_trade`, `_simulate_trade_price_levels` | Canonical public API per ADR-001, maar niet causal-certified. De hub heeft geen trade-tijdslimiet per event, opent op de signaalbar-close (`close_arr[i]`) en modelleert geen spread, commissie of slippage. |
| Regime | `quantbuild/src/quantbuild/strategy_modules/regime/detector.py` + YAML `regime_profiles` | TREND / EXPANSION / COMPRESSION |
| Sessions | `quantbuild/src/quantbuild/data/sessions.py` | Session filters |
| Kosten (beperkt; buiten de hub) | `broker.mock_spread`; half-spread in NY-failure-reclaim; spread-guards in BB/MACD | Dit zijn beperkte proxies in specifieke engines; `run_backtest`-hub modelleert geen spread, commissie of slippage. Geen volledige bid/ask-, commissie-, swap- en slippage-laag. |
| Risico | YAML `risk:*`; `execution/live_runner.py` guards; `execution/portfolio_heat.py`; `account_lifecycle.py` / `pass_accelerator.py` | Guards **deterministisch** houden. `pass_accelerator.py` schaalt risico op; dat is geen bewijs voor alpha (master §13). |
| Metrics | `quantbuild/src/quantbuild/backtest/metrics.py`, `export/trade_r_series.py` | Per-trade R voor research |
| Causaliteitshulp | `quantbuild/src/quantbuild/testing/truncation_harness.py` | M0.5-richting |

### Ontbreekt (voor ML liquidity-response)

- ML feature store / train–serve / purged CV / embargo.
- Volledige PROP-02 kostenlaag (spread/commissie/swap/slippage/onuitvoerbare fills).
- Gecertificeerde PIT (`available_at <= decision_at`) op alle features.
- Nieuwe zevende market engine: default **afgewezen** tot ADR-001/M0.5 (`docs/adr/ADR-001-canonical-backtest-engine.md`).

---

## 3. QuantLog-beslissingen/trades & QuantResearch-registratie

### Datastroom

```text
YAML config
  → run_backtest (QuantBuild)
  → trades + QuantLog JSONL (run_id)
  → (optioneel) QuantAnalytics  [READ-ONLY t.o.v. dit traject]
  → artifacts: quantmetrics_os/runs/<experiment_id>/<role>/
  → QuantResearch: registry + experiments/ dossier + comparison → verdict
```

Canonieke rollen: `docs/SYSTEM_CANONICAL_STRUCTURE.md`.

### QuantLog

- Append-only JSONL; envelope + payload-contract.
- Correlation: `run_id`, `session_id`, `trace_id`, `decision_cycle_id`, `trade_id` / `order_ref`.
- README: `quantlog/README.md`.

### QuantResearch

| Onderdeel | Pad |
|-----------|-----|
| Registry API | `quantresearch/quantresearch/experiment_registry.py` — `upsert_experiment` |
| Registry file | `quantresearch/registry/experiments.json` |
| Prereg validatie | `quantresearch/quantresearch/preregistration.py` |
| Prereg schema | `quantresearch/schemas/hypothesis_preregistration_v1.schema.json` |
| Dossier layout | `quantresearch/experiments/EXP-*/` — `experiment.json`, `hypothesis.md`, `experiment_plan.md`, `decision.md`, `links.json` |
| Comparison | `quantresearch/quantresearch/comparison_engine.py`, `decision_engine.py` |
| Workflow | `quantresearch/docs/WORKFLOW_BACKTEST_NAAR_STRATEGIE.md` |
| Academisch protocol | `quantresearch/docs/ACADEMIC_RESEARCH_PROTOCOL.md` |
| Rejects | `quantresearch/registry/rejected_hypotheses.json` (o.a. REJ-006 / EXP-004) |
| Template prereg | `quantresearch/pipelines/hyp002_preregistration.json` (vaak `retrospective_reconstruction` — geen echte pre-reg) |

---

## 4. Vergelijkbare scripts / configs / experimenten

| Artifact | Relevantie |
|----------|------------|
| `strategies/sqe_xauusd.py` + `configs/xauusd.yaml` / `configs/experiments/sqe_xauusd_deconstruct_2026/*` | Liquidity-pillar + combo gates |
| `strategy_modules/ict/liquidity_sweep.py` | Causale swing-sweep (`shift(1)`); flag op reversal-bar |
| `strategies/ny_sweep_*_engine.py` + `configs/experiments/ny_sweep_reversion/*` | Dedicated liquidity-response keten + QuantLog-pariteit |
| `research/sweep_m5_xauusd.py` + `experiments/EXP-004/` | PDH/PDL M5 sweep; `experiment.json` vermeldt `academic_status: REJECT`, terwijl `VERDICT.md` en `results_manifest.json` `VALIDATION_REQUIRED` vermelden. Pre-herrun uitkomsten waren ongeldig door verkeerde bar-alignment (37/37 in 2024 en 27/27 in 2025). De aligned herrun van 2026-05-16 gaf H1 n=148, expectancy +0,03R en PF 1,06: zwak, maar niet negatief. REJ-006 dateert van vóór die herrun. **OPEN (apart van deze note):** EXP-004 ↔ REJ-006 reconciliatie; historische records **niet** aanpassen. |
| `experiments/EXP-SQE-XAUUSD-DECON-2026/` | Deconstructie; `combo=3` ≈ 0 fills; VALIDATION_REQUIRED |
| HYP-002 / `ny_sweep_failure_reclaim` configs | Closest “response after sweep/failure” research pipeline |
| GitHub #111 (PROP-03), #131 (DATA-001 M1), #133 (DATA-002 provenance) | Geen ML tot baseline; data-gates |

**Geen treffers** op productnaam “ML Liquidity-Response” / “Liquidity-Response System” als bestaande implementatie.

---

## 5. Look-ahead-, datalek- en uitvoeringsrisico’s

1. **M0.5 / PIT:** M0.5 Slice A is gemerged; Slice B blijft geblokkeerd door HTF-`ffill` en B-DATA-001 (bar-timestampsemantiek), en PIT Gate A blijft geblokkeerd. `center=True`-pivot-look-ahead staat volgens de inspectie niet meer in `quantbuild/src`; schrijf dit niet op als actuele codebevinding. Zie `docs/plans/ISSUE_127_M05_DTA_AUDIT.md` en `docs/plans/ISSUE_127_M05_SLICE_A_EVIDENCE.md`.
2. **Fills:** de hub opent op de close van de signaalbar en test exits vanaf latere bars; de eerstvolgende uitvoerbare entryprijs wordt dus niet gemodelleerd. Bij SL+TP in dezelfde bar wint SL eerst in `_simulate_trade`, maar intrabar-ambiguïteit blijft. OHLC-mid is geen uitvoerbare bid/ask-prijs (master §13).
3. **LiquiditySweep-timing:** de `LiquiditySweep`-vlag is volgens de inspectie causaal (`shift(1)`; de vlag op bar j gebruikt bars i..j). Het risico is een entry vóór de close van bevestigingsbar j; de beslissing mag die barinformatie pas na de close gebruiken.
4. **HTF/regime:** H1→M15-`ffill` en de beschikbaarheidstijd blijven geblokkeerd tot de timestampconventie is geattesteerd (`index_semantics`: bar-open of bar-close) en B-DATA-001/PIT Gate A zijn opgelost.
5. **ML (nog niet gebouwd):** label leakage, overlappende train/test-events en multiple testing. Leg voor elke feature `available_at` vast en vereis `available_at <= decision_at`; bepaal dit mede op basis van expliciete bar-timestampsemantiek.
6. **Kostenonderschatting** zonder realistische spread/slippage → valse expectancy.
7. **Live/broker:** niet starten in agent-sessies; risk guards niet stochastic maken.

---

## 6. Kleinste veilige eerste implementatiestap (voorstel)

**Niet:** ML-model, nieuwe `backtest.engine`, wijziging risk guards, QuantAnalytics, live/broker, default/production configs.  
**Niet vanuit PR #140 / Claude-review `15983d7`:** empirische run, ML-code, of merge.

### Volgorde — owner-besluit (Roelof, 2026-12-11 Europe/Amsterdam)

**Besluit: werkplan-volgorde.** Eerst PROP-01 (FTMO-regels) en PROP-02 (data + uitvoering/kosten) afronden; daarna pas preregistratie en baselineplan.  
Een `GROSS_ONLY`-verkenning mag **later**, maar levert **geen** bewijs voor netto-edge, geen netto-vergelijking, geen acceptatie van criterium 1 en geen FTMO-bewijs.

**Externe bron (niet in deze git-repo):** projectbestand `XAUUSD_ML_Liquidity_Response_Workplan.md` v1.0 (owner workspace / buiten-repo). Citeer dit als **EXTERNAL_WORKPLAN**; pad bestaat niet onder `quantmetrics-suite/`.

### Open items (buiten merge-scope van deze note)

| ID | Item | Status |
|----|------|--------|
| O1 | PROP-01 + PROP-02 afronden vóór prereg | **NEXT** (owner-route) |
| O2 | Bij latere preregistratie: vastleggen **waar** het label `GROSS_ONLY` wordt bewaard (prereg JSON-veld, `experiment.json`, QuantLog/run metadata, of anders) | OPEN — vóór/bij prereg |
| O3 | EXP-004 ↔ REJ-006 reconciliatie; historische records niet muteren | OPEN — apart dossier |

### Stap 0 (governance-only, additief; **na** PROP-01/02)

1. Preregistreer vóór een empirische run een **interpretable** (niet-ML) null- of liquidity-response baseline — H0/H1, α, `minimum_n`, effect floor, datawindow en stopregels. Leg ook `datasource`, instrumentlabel, tijdzone en `index_semantics` vast (timestamp op bar-open of bar-close). Pas de fail-closed source policy toe: geen `GC=F`/yfinance alsof dit XAUUSD-spot is.
2. Leg in dezelfde preregistratie de maximale tradehorizon/tijdslimiet, entry op de eerstvolgende uitvoerbare prijs (bij OHLC-data: vooraf gekozen volgende-barregel), en de kostenaanname vast. De hub ondersteunt die uitvoeringsaannames momenteel niet; als die hiaten niet worden opgelost, label de run `GROSS_ONLY` en documenteer de **bewaarlocatie** van dat label (zie O2).
3. Maak daarna een dossier `quantresearch/experiments/EXP-XAU-LIQ-RESP-BASE-*/` met een `planned` record in `quantresearch/registry/experiments.json`; lock de preregistratie alleen nadat alle verplichte velden en de gekozen route zijn gevalideerd.
4. Later (aparte stap): **eigen** YAML onder `quantbuild/configs/experiments/<nieuw>/` via `extends` — geen wijziging van `xauusd.yaml`, `default.yaml` of production SQE.

Een hub-run met close-entry op de signaalbar, timeout pas aan dataset-einde en zonder kosten is niet vergelijkbaar met netto-R ML-labels. Een netto-baseline vereist dezelfde events en uitvoeringsaannames als latere varianten; zonder die ondersteuning blijft de baseline `GROSS_ONLY`.

### Bestanden die Stap 0 zou raken

| Actie | Pad |
|-------|-----|
| Nieuw | `quantresearch/pipelines/<hyp>_preregistration.json` |
| Nieuw | `quantresearch/experiments/EXP-…/experiment.json` |
| Nieuw | `quantresearch/experiments/EXP-…/hypothesis.md` |
| Nieuw | `quantresearch/experiments/EXP-…/experiment_plan.md` |
| Nieuw | `quantresearch/experiments/EXP-…/decision.md` |
| Nieuw | `quantresearch/experiments/EXP-…/links.json` |
| Append | `quantresearch/registry/experiments.json` (één record) |
| Later nieuw | `quantbuild/configs/experiments/<nieuw>/*.yaml` |

**Onderzoeksstatus t.o.v. ML:** `BLOCKED` tot PROP-01/02 (owner-route), de vereiste PIT/data-gates (waaronder Slice B/B-DATA-001) en een eenvoudige baseline zijn afgehandeld (master §13, ADR-001, issue #111). Een eventuele latere verkennende hub-run moet `GROSS_ONLY` heten als tijdslimiet, eerstvolgende uitvoerbare entry en realistische kosten ontbreken; zo’n run is geen netto-vergelijking. Een netto-baseline vereist een uitvoeringsmodel dat dezelfde events en kostenregels als latere varianten gebruikt.

---

## 7. Autoriteit & gerelateerde bronnen

- `AGENTS.md` — workflow, high-impact, live-gates.
- `QUANTMETRICS_ALPHA_ENGINE_MASTER_V1.md` — research gates, geen ML vóór baseline.
- `docs/adr/ADR-001-canonical-backtest-engine.md` — canonical = `run_backtest`; niet causal-certified.
- Issues: #108 (ADR-001), #111 (PROP-03), #127 / #131 / #133 (data / look-ahead / provenance).
- **EXTERNAL_WORKPLAN (buiten repo):** `XAUUSD_ML_Liquidity_Response_Workplan.md` v1.0 — PROP-01/02 vóór preregistratie (zie §6). Niet te verwarren met een pad onder `quantresearch/` of suite-root.
- Draft PR: https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/140 — note-only; geen merge zonder owner-approval.

---

## 8. Wat dit bestand niet is

- Geen SPEC/PLAN die uitvoering van trades of ML-training autoriseert.
- Geen bewijs van edge, expectancy of FTMO-pass.
- Geen vervanging van een locked preregistratie vóór een empirische run.
- Geen merge-/run-toestemming; Claude-APPROVE op `15983d7` gold alleen de researchnote (B1–B3).
