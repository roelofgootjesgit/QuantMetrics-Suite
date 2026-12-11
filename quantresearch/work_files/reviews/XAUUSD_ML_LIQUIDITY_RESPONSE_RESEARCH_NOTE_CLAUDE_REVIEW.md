# Claude review — XAUUSD ML Liquidity-Response research note (PR #140)

**Reviewer:** Claude (onafhankelijke reviewer)  
**Datum (Europe/Amsterdam):** 2026-12-11  
**Beoordeeld:** `quantresearch/work_files/XAUUSD_ML_LIQUIDITY_RESPONSE_RESEARCH_NOTE.md`  
**Branch / SHA:** `cursor/xauusd-ml-liq-resp-research-note-0189` @ `7643fb956d65e027026719c07cc270ad98360761`  
**PR:** https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/140 (draft)  
**Referentie:** `XAUUSD_ML_Liquidity_Response_Workplan.md` v1.0 (QuantMetrics-project)

---

## 1. Besluit

**`WIJZIGINGEN VEREIST`** (AGENTS.md-verdict: **REQUEST CHANGES** @ `7643fb956d65e027026719c07cc270ad98360761`)

De note is grotendeels accuraat: alle 43 genoemde paden en functies bestaan, en de hoofdconclusie klopt (geen ML; eerst een gepreregistreerde, niet-ML baseline). Er staan wel drie feitelijke fouten in die het vervolgwerk de verkeerde kant op sturen. Het gaat om documentcorrecties, niet om code.

---

## 2. Blokkerende bevindingen

### B1 — Hoog — EXP-004 staat verkeerd beschreven

- **Bestand/regel:** note r. 20 en r. 128.
- **Fout:** de note noemt EXP-004 "REJECT (negatieve expectancy)". In de repo zijn de statussen tegenstrijdig:
  - `quantresearch/experiments/EXP-004/experiment.json` r. 3: `academic_status: REJECT`;
  - `quantresearch/experiments/EXP-004/VERDICT.md` en `results_manifest.json` r. 4: `VALIDATION_REQUIRED`.
  
  De oude uitkomsten zijn **ongeldig**: de simulator wees naar de verkeerde bars (37/37 fout in 2024, 27/27 fout in 2025). De herrun van 2026-05-16 gaf H1 n=148, expectancy +0,03R en PF 1,06. Dat is statistisch zwak, maar niet negatief. REJ-006 (`rejected_hypotheses.json`, gedateerd 2026-05-12) dateert van vóór die herrun.
- **Impact:** EXP-004 is de experimentele voorloper die het dichtst bij dit plan ligt. Een onterecht "afgewezen en negatief" stuurt de hypothese en de keuze van de baseline.
- **Correctie:** beide statussen vermelden, de alignmentfout noemen en de tegenstrijdigheid REJ-006 ↔ VERDICT.md als open punt voor Roelof markeren. Historische records niet zelf aanpassen.
- **Verificatie:**
  ```bash
  grep -n verdict quantresearch/experiments/EXP-004/results_manifest.json
  head -5 quantresearch/experiments/EXP-004/VERDICT.md
  grep -n "REJ-006" -A3 quantresearch/registry/rejected_hypotheses.json
  ```

### B2 — Hoog — De status van M0.5 en de look-ahead is verouderd

- **Bestand/regel:** note r. 14, r. 139 en r. 172.
- **Fout:** de note zegt dat er nog `center=True`-pivot-look-ahead in de code zit. Die staat niet meer in `quantbuild/src` (`grep -rn "center=True" quantbuild/src` geeft niets terug). M0.5 **Slice A is gemerged**. Wat nu blokkeert is **Slice B**: de HTF-`ffill` en de vraag of tijdstempels het open- of het sluitmoment van een bar aangeven (B-DATA-001). Ook **PIT Gate A** is geblokkeerd. Bron: `docs/plans/ISSUE_127_M05_DTA_AUDIT.md` r. 14–15 en r. 167, en `docs/plans/ISSUE_127_M05_SLICE_A_EVIDENCE.md`.
- **Impact:** of een tijdstempel het open- of het sluitmoment aangeeft, raakt dit plan direct. Een sessiehigh/-low, het bevestigingsmoment van het event en `available_at` hangen ervan af. De note wijst de verkeerde blokkade aan.
- **Correctie:** de Slice A/B-status met bronverwijzing opnemen. Als harde voorwaarde toevoegen dat de preregistratie vastlegt of de tijdstempel het open- of sluitmoment is (`index_semantics`), plus de datasource. Daarbij geldt de fail-closed source policy (geen GC=F/yfinance als XAUUSD-spot).
- **Verificatie:**
  ```bash
  grep -rn "center=True" quantbuild/src/quantbuild --include=*.py   # verwacht: leeg
  sed -n 12,16p docs/plans/ISSUE_127_M05_DTA_AUDIT.md
  ```

### B3 — Middel/Hoog — De hub-simulator is te gunstig voorgesteld voor de baseline

- **Bestand/regel:** note r. 69, r. 140 en r. 172.
- **Fout:** de note raadt aan de baseline via de bestaande hub `run_backtest` te draaien. Die hub mist drie dingen die het werkplan eist (§3.2, §4.1, §6.1, §7.1):
  1. **Geen tijdslimiet:** `_simulate_trade` en `_simulate_trade_price_levels` (`quantbuild/src/quantbuild/backtest/engine.py`) geven alleen `TIMEOUT` aan het einde van de dataset (r. 214–215). Een time-outklasse en een embargolengte gebaseerd op de maximale tradehorizon zijn daardoor niet te definiëren.
  2. **Entry op dezelfde bar:** de trade opent op de slotkoers van de signaalbar (`entry_price = close_arr[i]`, r. 157), niet op de eerstvolgende uitvoerbare prijs.
  3. **Geen kosten:** `engine.py` bevat geen spread, commissie of slippage. `mock_spread` wordt alleen gebruikt in `bb_only_engine.py`, `london_ny_overlap_breakout.py` en `ny_sweep_failure_reclaim_engine.py`. "Kosten (partieel)" in de note wekt de verkeerde indruk dat het aanbevolen pad kosten meeneemt.
- **Impact:** een baseline uit de hub zonder deze punten is niet vergelijkbaar met de latere netto-R-labels van de ML-varianten. Dat ondermijnt acceptatiecriterium 1 van het werkplan (zelfde events en uitvoeringsaannames).
- **Correctie:** de drie hiaten expliciet noemen. In Stap 0 opnemen dat de preregistratie de tijdslimiet, entry op de volgende bar (open of uitvoerbare prijs) en de kostenaanname vastlegt. Kan dat niet, dan wordt de baseline expliciet als `GROSS_ONLY` gelabeld en mag die niet als netto-vergelijking gelden.
- **Verificatie:**
  ```bash
  grep -n -i "spread\|commission\|slippage\|cost" quantbuild/src/quantbuild/backtest/engine.py   # verwacht: leeg
  sed -n 155,160p quantbuild/src/quantbuild/backtest/engine.py
  sed -n 205,216p quantbuild/src/quantbuild/backtest/engine.py
  ```

---

## 3. Overige bevindingen (niet blokkerend)

- **O1 — r. 33:** de dedicated engines staan in `quantbuild/src/quantbuild/strategies/`, niet naast `backtest/engine.py`. Regel 127 heeft het pad wel goed.
- **O2 — r. 141:** de LiquiditySweep-vlag zelf is causaal. De swing gebruikt `shift(1)` en wordt gelezen op `i-1`. De vlag op bar `j` gebruikt alleen bars `i..j`. Het risico zit alleen in een entry vóór de close van `j`. Formuleer het zo.
- **O3 — r. 70:** `pass_accelerator.py` is risico-opschaling. Volgens master §13 geldt die niet als bewijs voor alpha. Voeg een korte kanttekening toe.
- **O4 — r. 6 tegenover r. 187:** "startcontext voor implementatie" botst met "geen SPEC/PLAN". Gebruik "startcontext voor preregistratie".
- **O5 — afstemming op het werkplan:** de note verwijst niet naar `XAUUSD_ML_Liquidity_Response_Workplan.md`. Het werkplan zet PROP-01 (FTMO-regels) en PROP-02 (data/kosten) vóór de preregistratie (Fase 3). Stap 0 in de note slaat die over. Voor een gross baseline kan dat, maar **Roelof moet dat expliciet beslissen**. Voeg een verwijzing en deze volgordekeuze toe.

---

## 4. Verificatie

- **Beoordeeld:** commit `7643fb9`. De diff tegen `main` bevat alleen dit ene bestand (+189 regels). Er zijn geen code- of configwijzigingen.
- **Zelf gecontroleerd:** het bestaan van alle paden en functies in de note; `liquidity_sweep.py` (causaliteit); `_simulate_trade` (stop vóór target binnen dezelfde bar: **klopt**; tijdslimiet en kosten: zie B3); ADR-001 (seventh engine rejected, PROP-03 BLOCKED: **klopt**); master §13 (geen ML vóór baseline, OHLC-mid ≠ fill: **klopt**); de EXP-004-artefacten; REJ-006; de validatie van het preregistratieschema (`locked_before_run` / `pre_registration_valid`: **klopt**); `hyp002_preregistration.json` (`retrospective_reconstruction`: **klopt**); de M0.5-documenten; AGENTS.md (SIE ON_HOLD: **klopt**).
- **Tests:** niet van toepassing; er is geen code gewijzigd.
- **Niet geverifieerd:** de inhoud van GitHub-issues #108, #111, #127, #131 en #133, en de CI-status van PR #140.

## 5. Volgende stap

1. Cursor corrigeert B1–B3 (en bij voorkeur O1–O5) in dezelfde note op dezelfde branch.
2. Claude herbeoordeelt alleen B1–B3. Zijn die opgelost, dan wordt het besluit `GOEDGEKEURD`.
3. Roelof beslist over O5 (volgorde PROP-01/02 ten opzichte van de preregistratie) en over de tegenstrijdigheid REJ-006 ↔ EXP-004 VERDICT.

---

# Herbeoordeling B1–B3 — commit `15983d7a2578398b200aba605abde47ed056cb9d`

**Datum (Europe/Amsterdam):** 2026-12-11  
**Scope:** alleen B1–B3, plus controle dat de wijziging geen nieuwe fouten introduceert. Diff `7643fb9..15983d7`: één bestand, +31/−18, alleen documentatie.

## Besluit

**`GOEDGEKEURD`** (AGENTS.md-verdict: **APPROVE** @ `15983d7a2578398b200aba605abde47ed056cb9d`) voor de note als inspectiedocument. Mergen vereist nog de goedkeuring van Roelof. Deze goedkeuring autoriseert geen empirische run, geen ML-code en geen preregistratie-lock.

## Status per bevinding

| ID | Status | Bewijs in de note @ `15983d7` |
|---|---|---|
| B1 — EXP-004 | **Opgelost** | Verdict r. 20 en §4-tabel r. 128: beide statussen (`REJECT` tegenover `VALIDATION_REQUIRED`), de ongeldige pre-herrun (37/37 en 27/27), de herrun (n=148, +0,03R, PF 1,06), REJ-006 van vóór de herrun, de reconciliatie als open punt voor Roelof en "historische records niet aanpassen". Komt overeen met `EXP-004/VERDICT.md`, `results_manifest.json` en `rejected_hypotheses.json`. |
| B2 — M0.5 / PIT | **Opgelost** | r. 14, §5 punt 1 en 4, r. 184: Slice A gemerged; Slice B (HTF-`ffill`, B-DATA-001) en PIT Gate A geblokkeerd; `center=True` niet langer als actuele bevinding; `index_semantics` (bar-open of bar-close) en datasource zijn verplichte preregistratievelden; fail-closed source policy. Bronnen genoemd: `ISSUE_127_M05_DTA_AUDIT.md` en `ISSUE_127_M05_SLICE_A_EVIDENCE.md`. |
| B3 — hub-simulator | **Opgelost** | §2 hubrij, kostenrij, §5 punt 2, §6 Stap 0 punt 2 en r. 184: geen tijdslimiet, entry op `close_arr[i]`, geen kosten in de hub; tijdslimiet, entry op de volgende bar en kosten moeten in de preregistratie, anders `GROSS_ONLY` en geen netto-vergelijking. Komt overeen met `engine.py` (r. 157, r. 214–215; geen spread/cost-code). |

## Restpunten (niet blokkerend)

- **R1:** `GROSS_ONLY` is een documentlabel en geen veld in `hypothesis_preregistration_v1.schema.json`. Leg bij de echte preregistratie vast waar dit label staat (bijv. in `experiment_plan.md` en `decision.md`), zodat het niet alleen in deze note bestaat.
- **R2:** het werkplan (`XAUUSD_ML_Liquidity_Response_Workplan.md`) staat alleen in het Claude-project, niet in de repo. Voor reproduceerbaarheid is het beter er een kopie van in de repo te zetten of de referentie expliciet als "extern" te markeren.

## Open beslissingen voor Roelof (geen reviewblokkade)

1. **O5 — volgorde:** eerst PROP-01/02 en daarna de preregistratie (werkplanvolgorde), of eerst een verkennende `GROSS_ONLY`-preregistratie.
2. **EXP-004/REJ-006:** de tegenstrijdige status reconciliëren.

## Verificatie

- Zelf gecontroleerd: de volledige diff `7643fb9..15983d7` en de bronclaims daarin tegen de repository (zie de eerste review).
- Tests: niet van toepassing; alleen documentatie.
- Niet geverifieerd: de CI-status van PR #140 en de inhoud van de GitHub-issues.

---

# Herbeoordeling — commit `eb859efcc6cbec1b0ac13ca1c1f3bb3156e240b9`

**Datum (Europe/Amsterdam):** 2026-12-11  
**Scope:** diff `15983d7..eb859ef`: één bestand, +24/−14, alleen documentatie.

## Besluit

**`GOEDGEKEURD`** (AGENTS.md-verdict: **APPROVE** @ `eb859efcc6cbec1b0ac13ca1c1f3bb3156e240b9`). Mergen vereist nog de goedkeuring van Roelof. Deze goedkeuring autoriseert geen empirische run, geen ML-code en geen preregistratie-lock.

## Controle

- **B1–B3 intact:** de EXP-004-beschrijving, de M0.5/PIT-status en de hiaten van de hub (inclusief `GROSS_ONLY`) staan er ongewijzigd of aangescherpt in. Er is niets inhoudelijks teruggedraaid.
- **Owner-besluit O5 klopt:** PROP-01 → PROP-02 → preregistratie; dit staat consistent in het verdict, in §6 en in de onderzoeksstatus. `GROSS_ONLY` mag pas later en geldt niet als netto-, criterium-1- of FTMO-bewijs.
- **R2 opgelost:** het werkplan is gemarkeerd als `EXTERNAL_WORKPLAN` (buiten de repo).
- **R1 belegd:** de bewaarlocatie van `GROSS_ONLY` staat als open item bij de latere preregistratie.
- **EXP-004 ↔ REJ-006:** staat als apart open punt; historische records zijn niet aangepast.
- **Geen nieuwe feitelijke claims** over code of data toegevoegd.

## Nit (niet blokkerend)

- **N1 — dubbele ID's:** de tabel "Open items" in §6 gebruikt O1/O2/O3. Die ID's betekenen in deze review iets anders (O1 = pad van de engines, O2 = timing van LiquiditySweep, enz.). Dat maakt verwijzen tussen note en review verwarrend. Gebruik een eigen prefix (bijv. `NOTE-OPEN-1..3`) of verwijs naar de review-ID's (O5, R1).
- **N2:** de regel "Review (Claude op `15983d7`)" bovenaan veroudert bij elke nieuwe SHA. Overweeg die regel weg te laten en naar deze reviewfile te verwijzen.

## Verificatie

- Zelf gecontroleerd: de volledige diff `15983d7..eb859ef`.
- Tests: niet van toepassing; alleen documentatie.
- Niet geverifieerd: de CI-status van PR #140.
