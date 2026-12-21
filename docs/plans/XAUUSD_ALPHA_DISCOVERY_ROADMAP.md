# XAUUSD Alpha Discovery — onderzoeksroute QuantMetrics Suite

Datum: 2026-12-21 (Europe/Amsterdam)
Status: owner gekozen onderzoeksrichting; uitvoeringsgates en bestaande task-ID's blijven leidend. Dit document is een roadmap, geen preregistratie, ontwerpgoedkeuring, agentstart of live-/kapitaalautorisatie.

> We do not claim edge — we build the system that proves it.

## 1. Doel

Een reproduceerbaar XAUUSD-beslissysteem onderzoeken dat netto handelsvoordeel zou kunnen aantonen onder realistische uitvoeringskosten en versiegebonden FTMO-constraints. Eerst de markt meten; pas daarna modellen trainen. Geen winstgarantie, geen betaalde challenge, geen live orders.

## 2. Wereldkaart — één route, bestaande infrastructuur

| Fase | Deliverable | Exit gate |
|---|---|---|
| 1 — basis | QuantData en bestaande agentworkflow | QD-gates en owner-goedkeuring; geen extra infrastructuur zonder aantoonbare blocker |
| 2 — data | Gevalideerde historische spot-XAUUSD-data, PIT- en kostencontract | QD-005/006 en PROP-02 toepasselijke gates; echte vendor-, timestamp-, kalender-, prijszijde- en beschikbaarheidssemantiek bewezen; geen fictieve spread |
| 3 — marktonderzoek | Preregistratie en Liquidity Event Detector; exploratieve prijsrespons | Herhaalbaar, causale eventdefinitie, geblindeerde holdout; exploratie niet als confirmatie presenteren |
| 4 — baseline | Nullmodel, simpele deterministische sweep/reclaim en afzonderlijke bestaande SQE-benchmark indien vergelijkbaar | PROP-03; ADR-001 canonical engine en data/risk gates; bevroren regels, uitvoeringskosten en testplan |
| 5 — ML | Logistic regression, vervolgens eventueel boosted trees | Incrementele netto waarde tegenover dezelfde baseline, dezelfde events, kosten en risico; geen holdout tuning |
| 6 — validatie | Walk-forward, onzekerheidsintervallen, stress, regime- en guardattributie | PROP-04; reproduceerbare netto resultaten, stabiliteit en vooraf bepaalde go/no-go |
| 7 — propfirm | Challenge- en drawdownsimulatie op versiegebonden profiel | PROP-01 officiële product-/datumregels en DST/reset/overgangstests; path-dependent breach/pass-analyse |
| 8 — forward | Shadow/offline forward observatie met nieuwe data | Uitvoering en operationele stabiliteit aangetoond; afzonderlijke owner-risk beslissing, geen autonome live inzet |

Fasen zijn managementlabels; geen vervanging van QD-001 t/m QD-006 of PROP-roadmap. PROP-01 constraint-audit kan als afzonderlijk bestaand werk worden afgerond vóór een risk-dependent test. QD-004 is optionele R2-route met afzonderlijke budget- en toegangsbeoordeling; geen verplichte clouduitbreiding voor een lokale onderzoeksroute tenzij bestaande gate dit vereist. Geen nieuwe backtestengine zonder ADR-001.

## 3. Eerste hypothese — Liquidity Response

A. **Hypothese:** context bij een doorbraak van vooraf bekende sessie-high/low bevat mogelijk informatie over voortzetting, omkering of geen bruikbare beweging. Dit is onbewezen.

B. **Mechaniek:** stopclusters en veranderende liquiditeit zijn plausibele verklaringen, niet waargenomen orderboeken. Spot-CFD prijsrespons is een proxy, geen bewijs van daadwerkelijke orders.

C. **Entry:** definieer vooraf bron, sessietijdzone/DST, referentieniveau, grensoverschrijding, bevestigingsmoment, ATR- of prijsdrempel, duplicate-eventbeleid en vroegst uitvoerbare bid/ask entry. Kies thresholds vóór confirmatieve test, niet in deze roadmap.

D. **Invalidatie:** vooraf bevroren stop, target en timeout; intrabar ambiguïteit conservatief oplossen of met betrouwbare fijnere data.

E. **Risk model:** één identiek deterministisch gesimuleerd riskmodel voor alle varianten. Versiegebonden accountconstraints, fees, spread, slippage en eventuele swaps; ML kan guards niet overrulen. Geen daadwerkelijke posities.

F. **Regime:** London/NY/Asia, trend/range, volatiliteit, spread en alleen causale macrodata. Onderzoek no-trade situaties; geen filters achteraf op holdout kiezen.

G. **Failure modes:** toekomstlek, selectie- en survivorshipbias, overfit, weinig events, guard dominance, kosten en feed mismatch, verkeerde sessie/tijdconversie. Log ook verworpen hypotheses.

H. **Instrumentatie:** signal/evaluation/guard/action/fill/close, timestamps (event/available/decision), candidate ID, data snapshot SHA/ID, config/code/run-ID, feature- en labelversie, MAE/MFE, werkelijke/gesimuleerde kosten en reject codes. Log counterfactual resultaten alleen als simulatie, onderscheiden van fills.

I. **Validatie:** afzonderlijke exploratieve periodedataset, chronologische train/validation/holdout, purging/embargo bij overlappende labels, een vooraf bevroren walk-forward schema en multiple-testing administratie. Evalueer zowel alle kandidaat-events als geselecteerde trades. Vergelijk met no-trade/null en simpele vaste baseline.

J. **Promotie:** vooraf numerieke minima/maxima vastleggen voor samplegrootte, netto expectancy/R, onzekerheid, drawdown, stresskosten, stabiliteit per regime/tijdvak, throughput en incrementele ML-waarde. Geen GROSS_ONLY als bewijs. Gebruik research verdict GO_RESEARCH, REVISE, REJECT of BLOCKED; geen paid challenge-autorisatie.

## 4. ML-taak en data

Per event schat supervised learning uitkomsten voor de vooraf gespecificeerde long/short plannen (target vóór stop, stop vóór target, timeout), met expliciete optie geen trade. Rangschik op verwachte netto R; kalibreer uitsluitend op trainings-/validatiedata. Kandidaatfeatures: doorbraakafstand, ATR, displacement, wick/body, slotpositie, recent momentum, vooraf bekende niveaus, sessie, volatiliteitsregime en point-in-time spread. Iedere feature heeft available_at <= decision_at. Gebruik echte bid/ask of vóór de test verantwoord en expliciet gelabeld kostenmodel; BID-only bars zijn geen uitvoeringsbewijs. Geen optionele externe features zonder broncontract en afzonderlijk onderzoek.

Begin met interpreteerbare logistische regressie; pas daarna boosted trees wanneer de baseline vergelijking dat rechtvaardigt. Geen deep learning of RL als startvereiste. ML-complexiteit moet aantoonbaar toegevoegde netto waarde hebben of wordt verworpen.

## 5. Systeemboundaries

- QuantData: acquisitie, provenance, immutable data en read-only levering.
- QuantResearch: hypothese, preregistratie, experimentregistratie, vergelijkingen en verdict.
- QuantBuild: deterministische beslissingen en ML-score als auditeerbare input; guards.
- QuantBridge: uitvoering en fillvalidatie binnen bestaande grenzen; geen brokercontact door agents.
- QuantLog: immutable gebeurtenissen; QuantAnalytics: funnel, kosten, risk/guard attribution.
- QuantOS: orchestration en gecontroleerde experimenten. Geen nieuwe engine/module alleen voor deze roadmap.

## 6. Huidige stand en eerstvolgende actie (GitHub 21 december)

- QD-001 [#178](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/178) gemerged; bestaande design is leidend.
- QD-002 [#182](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/182) gemerged, main op 5d8dd64a918c4f6572aeda0aee04373b5d11d526 bij controle. 55 tests Cursor-gerapporteerd; root CI voert deze niet uit. Issue #179 nog open; echte vendorcontracten onbevestigd. Geen research eligibility.
- QD-003 [issue #183](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/183), [draft PR #184](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/184), review head 56729644d9dbc5d422bee42f001ad08bf38a9af6. Spec en neutral PROPOSED manifest, review pending. Eerst onafhankelijke design/governance-review op exact head. Daarna owner merge, verify two-doc-only descendant en nieuwe base, private budget/run/stop-preflight en aparte toestemming voor maximaal één manual Cursor-start. Geen retries/repairs in deze specifieke task. Implementatie blijft synthetic fixture quarantine; niet echte Dukascopy/R2 of research.
- QD-004: optionele R2-backend/cache, budget en atomiciteit volgens bestaande spec; aparte autorisatie.
- QD-005-PRE: Goldbump contractaudit. QD-005 blijft BLOCKED totdat #133, #137, #139, #128 en QD-005-PRE met gereviewd bewijs zijn afgehandeld.
- QD-006: afzonderlijk geautoriseerde bounded echte Dukascopy-pilot vóór uitbreiding; vendor/terms, PIT en data quality bewijs. Volg bestaande gates, leg afhankelijkheden expliciet vast.
- Afzonderlijk CI-follow-up (moduletests) en reviewparser-diagnose; geen scope-uitbreiding QD-003. QD-002 administrative closure pas na evidence review; terminale vroegere Cursor-run niet onafhankelijk geverifieerd.

## 7. Werkwijze en stopcriteria

GPT specificeert doel, scope, bronnen, tests, acceptatie; Claude onafhankelijk design-review voor high-impact; Cursor implementeert afgebakend op pinned base; CI + echte moduletests; Claude exacte head-review; owner beslist merge. Nieuwe SHA vereist nieuwe review. Stop bij ontbrekende toestemming, budgetonzekerheid, actief/ambigue run, path-policy DENY, onverklaarde kosten of afwijkende base. Geen main-wijziging zonder owner-goedkeuring. Gebruik €150/maand als eerder gekozen budgetdoel; verifieer werkelijk besteed en resterend budget voor betaalde acties. Geen automatische betaalde runs of retries. Geen live broker/credentials, paid data/challenge of deployment.

Definition of Done: geaccepteerde scope, echte testresultaten + CI-links (niet verwarren), exact-head onafhankelijke review, ownerbesluit, bewijs in issue/PR en roadmap; onderzoek aanvullend reproduceerbare data/code/config en netto resultaten. Een merge is software-integratie, geen bewijs van edge.

## 8. Autoriteit en bronverwijzing

AGENTS.md, docs/PROP_ROADMAP.md en docs/plans/QD-001_QUANTDATA_DESIGN.md blijven leidend; bestaande QAE master, formele gates en gepinde reviews prevaleren. De roadmap legt de gekozen richting vast, geen nieuwe task-ID of vervanging van het bestaande XAUUSD ML Liquidity Response-onderzoeksplan. Bij conflict STOP en rapporteer. Geen empirische resultaten geproduceerd.
