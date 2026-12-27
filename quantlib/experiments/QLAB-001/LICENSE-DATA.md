# QLAB-001 — dataset license and market-data rights

**Status: BLOCKED — OWNER DECISION REQUIRED**

Check date: **2026-12-27**

This note records a source check. It is not legal advice. It claims no usage rights that the checked sources do not grant.

Owner approval of Sprint 1 authorized the isolated download and run. Owner approval does not replace usage rights that a data provider or dataset publisher has not granted.

## Distinction

| Layer | What was checked | Finding |
|---|---|---|
| Qlib software | Microsoft Qlib v0.9.8 `LICENSE` | MIT License for the Qlib software |
| Dataset repository software/docs | `SunsetWolf/qlib_dataset` | No license file; GitHub API `license: null` |
| Market data inside the zip | Qlib GetData warning and Yahoo Finance terms | Qlib states the example data were collected from Yahoo Finance. Yahoo Finance help forbids redistribution. No grant of research, redistribution, or commercial rights was found. |

The MIT license on Qlib does not license the market data.

## Sources checked on 2026-12-27

1. Qlib software license  
   URL: `quantlib/qlib/LICENSE` at pin `54355232463878d2eebb91fe0ee5fa7fa1f5976c`  
   Finding: MIT License, Copyright (c) Microsoft Corporation. Covers the Software.

2. Qlib GetData warning  
   URL: `quantlib/qlib/qlib/tests/data.py`  
   Finding: “The data for the example is collected from Yahoo Finance. Please be aware that the quality of the data might not be perfect.” Original source cited: `https://finance.yahoo.com/lookup`.

3. Qlib initialization docs  
   URL: `quantlib/qlib/docs/start/initialization.rst`  
   Finding: same Yahoo Finance provenance warning. No data license grant.

4. Qlib Yahoo collector README  
   URL: `quantlib/qlib/scripts/data_collector/yahoo/README.md`  
   Finding: data collected from Yahoo Finance; quality not guaranteed. Benchmarks note says official benchmarks use dataset `v1`. No data license grant.

5. Dataset repository metadata  
   URL: https://api.github.com/repos/SunsetWolf/qlib_dataset  
   Finding: public repository; description “This repository is used to store qlib data, and is not deleted.”; `"license": null`.

6. Dataset repository contents  
   URL: https://api.github.com/repos/SunsetWolf/qlib_dataset/contents/  
   Finding: the git tree contains only `README.md`.

7. Dataset repository README  
   URL: https://raw.githubusercontent.com/SunsetWolf/qlib_dataset/main/README.md  
   Finding: “This repository is used to store qlib data, and is not deleted.” No license or usage grant.

8. Dataset LICENSE path  
   URL: https://github.com/SunsetWolf/qlib_dataset/blob/main/LICENSE  
   Finding: HTTP 404. No LICENSE file.

9. Dataset release used by GetData  
   URL: https://api.github.com/repos/SunsetWolf/qlib_dataset/releases/tags/v2  
   Finding: release `v2` publishes `qlib_data_cn_1d_latest.zip`. No license text on the release metadata checked here.

10. Download URL resolved for this sprint  
    URL: https://github.com/SunsetWolf/qlib_dataset/releases/download/v2/qlib_data_cn_1d_latest.zip  
    Finding: this is the official GetData endpoint used on 2026-12-27. Publication of a zip is not a usage-rights grant.

11. Yahoo Finance redistribution notice  
    URL: https://help.yahoo.com/kb/SLN2310.html  
    Finding: “Do not redistribute information - Yahoo Finance provides all information as is. You must not redistribute information displayed on or provided by Yahoo Finance.” The same page lists third-party providers. For China, Shanghai Stock Exchange `.SS` and Shenzhen Stock Exchange `.SZ` are listed with ICE Data Services.

12. Yahoo Finance historical download help  
    URL: https://help.yahoo.com/kb/finance/SLN2311.html  
    Finding: CSV download of historical data is described as a Yahoo Finance Gold subscription feature, and “This feature isn't available for all instruments due to data licensing restrictions.”

13. Yahoo Terms of Service  
    URL: https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html  
    Check observation: page text last updated 11 December 2026.  
    Findings quoted from the checked page:
    - Member conduct ix: users may not “access or collect data, or attempt to access or collect data, from our Services using any automated means … without our express, prior permission.”
    - Member conduct x: users may not use Yahoo data to create a competing or substitute database, archive, or data feed.
    - Use of Services: “Unless otherwise expressly stated, you may not access or reuse the Services, or any portion thereof, for any commercial purpose.”
    - Ownership and Reuse: using the Services does not give ownership of the content; without explicit written permission, users must not reproduce, distribute, create derivative works based on, or exploit for commercial purposes any portion of the Services, including content.

## What is not demonstrated

- No SPDX or other license on `SunsetWolf/qlib_dataset`.
- No written permission from Yahoo, ICE Data Services, or the listed exchanges for this copy of the data.
- No demonstrated right to redistribute the zip or extracted `cn_data`.
- No demonstrated right to use the data for commercial research or later production.
- No demonstrated right that personal or internal research use is authorized. Absence of a prohibition in one document is not treated as a grant.

## Decision

B2 remains **BLOCKED — OWNER DECISION REQUIRED**.

The owner must decide whether any further use of this dataset is acceptable. That decision cannot create rights that Yahoo, the dataset publisher, or the underlying market-data providers have not granted.

The dataset remains local and untracked. This repair did not download a replacement zip and did not commit market data.
