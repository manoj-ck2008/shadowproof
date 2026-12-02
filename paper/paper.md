---
title: 'SHADOWPROOF: Offline-First Physical and Documentary Screening for Environmental Compliance Audits'
tags:
  - Python
  - environmental compliance
  - digital forensics
  - solar geometry
  - C2PA
  - RFC 8785
authors:
  - name: SHADOWPROOF Contributors
    affiliation: 1
affiliations:
  - name: Independent Open-Source Contributors
    index: 1
date: 01 December 2026
bibliography: paper.bib
---

# Summary

Regulatory compliance regimes such as Extended Producer Responsibility (EPR) and voluntary carbon markets rely heavily on photographic documentation and weighbridge slips submitted by regulated facilities. Manual inspection cannot easily detect conflicting physical evidence across thousands of PDF and JPEG attachments, while opaque neural classifiers struggle with evidentiary explainability and legal neutrality.

`SHADOWPROOF` is an open-source, MIT-licensed screening engine that evaluates whether independently sourced claims in an evidence bundle can physically coexist. Rather than allowing probabilistic models to pass judgment, `SHADOWPROOF` separates fallible vision/OCR sensors (`Observer` protocol) from deterministic physical evaluators across five pillars: solar geometry (`Astral`), arithmetic and thermodynamic energy balance (`kWh/t`), 8-way dihedral perceptual hashing with ORB homography, facility polygon geospatial velocity, and C2PA Content Credentials.

# Statement of Need

Auditors require offline-reproducible workflows compatible with sensitive data sovereignty rules (India DPDP Act 2023, GDPR). `SHADOWPROOF` operates deterministically with zero API keys, seals audit dossiers via cross-language RFC 8785 Canonical JSON digests and Ed25519 signatures, and exports self-contained `.spbundle.zip` verification archives alongside publication-grade vector PDF reports.

# References
