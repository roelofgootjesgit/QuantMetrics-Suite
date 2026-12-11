# XAUUSD ML Liquidity-Response System — Research note (inspectie)

**Status:** RESEARCH ONLY — geen edge-claim; geen productie-/standaardconfig-wijziging.  
**Datum (Europe/Amsterdam):** 2026-12-11  
**Bron:** repository-inspectie (geen tests uitgevoerd; geen runtime-wijzigingen in die sessie).  
**Doel van dit bestand:** Claude / agents kunnen dit dossier **direct uit git** lezen als startcontext voor implementatie.

**Harde constraints (owner / AGENTS.md):**
- QuantAnalytics blijft read-only.
- Risk guards blijven deterministisch.
- Geen wijziging van bestaande strategie of standaardconfig (`xauusd.yaml`, `default.yaml`, production SQE).
- Geen `live --real` / broker-credentials / live-gate env keys.
- SIE blijft ON_HOLD.
- Master §13: geen ML vóór gevalideerde eenvoudige baseline; ADR-001 / M0.5 blokkeren PROP-03.

---

## Verdict (kort)

Er bestaat **geen** “XAUUSD ML Liquidity-Response System” in de repo. Closest stack: SQE/`LiquiditySweep` + NY-sweep engines + EXP-004 (REJECT). ML-implementatie is governance-technisch **BLOCKED** tot M0.5 + interpretable baseline. Eerste veilige stap = preregistratie + EXP-dossier (additief), geen ML-code.

---

## 1. Hoe strategieën en events in QuantBuild zijn gedefinieerd

### Drie paden

Documentatie: `quantbuild/docs/IMPLEMENTING_NEW_STRATEGIES.md`, `quantbuild/docs/STRATEGY_SYSTEM_OVERVIEW.md`.

| Pad | Definitie | Kernbestanden / functies |
|-----|-----------|---------------------------|
| **SQE (default)** | YAML `strategy:` + ICT-modules → `run_sqe_conditions` | `quantbuild/src/quantbuild/strategies/sqe_xauusd.py` — `get_sqe_default_config`, `_compute_modules_once`, `run_sqe_conditions`; modules o.a. `strategy_modules/ict/liquidity_sweep.py` (`LiquiditySweepModule.calculate`) |
| **Dedicated engine** | `backtest.engine: <naam>` in `run_backtest` | `quantbuild/src/quantbuild/backtest/engine.py` (`run_backtest`, routing ~494+); `ny_sweep_reversion_engine.py`, `ny_sweep_failure_reclaim_engine.py`, `bb_only_engine.py`, `macd_only_engine.py` |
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
| Backtest hub | `quantbuild/src/quantbuild/backtest/engine.py` — `run_backtest`, `_simulate_trade`, `_simulate_trade_price_levels` | Canonical public API per ADR-001 (niet causal-certified) |
| Regime | `quantbuild/src/quantbuild/strategy_modules/regime/detector.py` + YAML `regime_profiles` | TREND / EXPANSION / COMPRESSION |
| Sessions | `quantbuild/src/quantbuild/data/sessions.py` | Session filters |
| Kosten (partiël) | `broker.mock_spread`; half-spread in NY-failure-reclaim; spread-guards in BB/MACD | Geen volledige bid/ask + commissie/swap-laag |
| Risico | YAML `risk:*`; `execution/live_runner.py` guards; `execution/portfolio_heat.py`; `account_lifecycle.py` / `pass_accelerator.py` | Guards **deterministisch** houden |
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
| `research/sweep_m5_xauusd.py` + `experiments/EXP-004/` | PDH/PDL M5 sweep → **REJECT** (negatieve expectancy) |
| `experiments/EXP-SQE-XAUUSD-DECON-2026/` | Deconstructie; `combo=3` ≈ 0 fills; VALIDATION_REQUIRED |
| HYP-002 / `ny_sweep_failure_reclaim` configs | Closest “response after sweep/failure” research pipeline |
| GitHub #111 (PROP-03), #131 (DATA-001 M1), #133 (DATA-002 provenance) | Geen ML tot baseline; data-gates |

**Geen treffers** op productnaam “ML Liquidity-Response” / “Liquidity-Response System” als bestaande implementatie.

---

## 5. Look-ahead-, datalek- en uitvoeringsrisico’s

1. **ADR-001 / M0.5:** bekende look-ahead (o.a. `center=True` pivots elders); historische EXP’s deels **UNVERIFIED_LOOKAHEAD**; PROP-03 (#111) **BLOCKED** tot M0.5 merged + validated.
2. **Fills:** OHLC mid/close-entry; bij SL+TP in dezelfde bar wint SL eerst in `_simulate_trade` — intrabar-ambiguïteit blijft; OHLC mid ≠ executable bid/ask (master §13).
3. **LiquiditySweep:** bevestiging op reversal-bar binnen `reversal_candles` — riskant als entry die bar als “bekend vóór close” behandelt.
4. **HTF/regime:** H1→M15 alignment / ffill in ADR als **UNVERIFIED**.
5. **ML (nog niet gebouwd):** label leakage, overlapping train/test events, multiple testing, feature availability alleen na bar-close.
6. **Kostenonderschatting** zonder realistische spread/slippage → valse expectancy.
7. **Live/broker:** niet starten in agent-sessies; risk guards niet stochastic maken.

---

## 6. Kleinste veilige eerste implementatiestap (voorstel)

**Niet:** ML-model, nieuwe `backtest.engine`, wijziging risk guards, QuantAnalytics, live/broker, default/production configs.

**Wel — Stap 0 (governance-only, additief):**

1. Locked preregistratie (`pre_registration_status: locked_before_run`, `pre_registration_valid: true`) voor een **interpretable** (niet-ML) null- of liquidity-response baseline — H0/H1, α, `minimum_n`, effect floor, datawindow, stopregels.
2. Nieuw dossier `quantresearch/experiments/EXP-XAU-LIQ-RESP-BASE-*/` + `planned` record in `quantresearch/registry/experiments.json`.
3. Later (aparte stap): **eigen** YAML onder `quantbuild/configs/experiments/<nieuw>/` via `extends` — geen touch van `xauusd.yaml` / `default.yaml` / production SQE.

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

**Onderzoeksstatus t.o.v. ML:** `BLOCKED` tot M0.5 + eenvoudige baseline (master §13, ADR-001, issue #111). Eerste code-na-prereg mag hoogstens regelgebaseerde liquidity-response of null-baseline via bestaande hub + `extends`-YAML.

---

## 7. Autoriteit & gerelateerde bronnen

- `AGENTS.md` — workflow, high-impact, live-gates.
- `QUANTMETRICS_ALPHA_ENGINE_MASTER_V1.md` — research gates, geen ML vóór baseline.
- `docs/adr/ADR-001-canonical-backtest-engine.md` — canonical = `run_backtest`; niet causal-certified.
- Issues: #108 (ADR-001), #111 (PROP-03), #127 / #131 / #133 (data / look-ahead / provenance).

---

## 8. Wat dit bestand niet is

- Geen SPEC/PLAN die uitvoering van trades of ML-training autoriseert.
- Geen bewijs van edge, expectancy of FTMO-pass.
- Geen vervanging van een locked preregistratie vóór een empirische run.
