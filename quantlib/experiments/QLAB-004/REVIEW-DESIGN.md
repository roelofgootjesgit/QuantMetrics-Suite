# QLAB-004 — targeted independent Level-4 design review

**Verdict: APPROVE** (synthetic fixture scope only)  
**Reviewed SHA:** `e3bf85d7ff7744eb1fa429e56aa9fd956662387b`  
**Reviewer:** independent Claude design review  
**Date:** 2026-12-27  
**Issue:** [#195](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/195)

No fixture-implementation blockers. Split arithmetic, purge, and QLAB-003 LightGBM parameters were consistent with the preregistration.

Fixture implementation may start on synthetic bars only. Real Parquet read, download, and training remain **BLOCKED**.

Required before any later real-data gate request, not blocking fixture work:

- make the historical purge rule explicit
- freeze historical split units and boundary rounding
- report omissions by cause, session, and split
- disclose that the local manifest already contains content-derived statistics
- tie declared historical price basis and timestamp label to approved evidence and the exact file SHA-256

This approval is not merge approval and does not clear the real-data gate.
