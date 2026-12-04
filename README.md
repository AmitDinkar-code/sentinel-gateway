# Sentinel Gateway

A learning-oriented reconstruction of Sentinel Gateway, originally documented by Viraj Vekariya in *Book 3 — Sentinel Gateway*. Original project design and reported experiments are credited to the original author.

**Status:** Repository initialized; implementation and independent benchmark reproduction are pending.

## Objective

Explore the performance of native C++ rate limiting inside a Python API gateway, and compare statistical and machine-learning approaches to behavioral anomaly detection.

## Planned architecture

```mermaid
flowchart TD
    A[Client] --> B[FastAPI gateway]
    B --> C[Identity and token bucket]
    C --> D[Routing and resilient proxy]
    D --> E[Python catalog service]
    D --> F[Java pricing service]
    B -. Post-response observation .-> G[Feature extraction and anomaly scoring]
    G --> H[SQLite and explanations]
    H --> I[React dashboard]
```

## Target components

- C++17 token bucket and sliding-window counter, with 16 striped mutexes and pybind11 bindings.
- Equivalent pure-Python implementation for comparison and fallback.
- FastAPI routing, asynchronous HTTP forwarding, retries and circuit breakers.
- Python catalog and Java Spring Boot pricing services.
- Ten behavioral features, MAD-based robust scoring, optional IsolationForest and median-of-eight sustained scoring.
- SQLite event storage, metrics, deterministic explanations and optional LLM explanations.
- React dashboard, Docker Compose, automated tests and benchmark scripts.

## Original reported findings (not reproduced here)

| Experiment | Reported result |
|---|---|
| Compiled versus interpreted rate limiting | 2.45x throughput |
| Per-call GIL release versus holding GIL at eight threads | Approximately 12x slower |
| Batch of 256 versus per-call GIL release | 15.24x throughput |
| Sustained scoring versus per-request scoring | Separation margin 0.09 to 0.55; zero false positives in the evaluated traffic |

These are results from the source project documentation, not measurements of this repository. Rate-limiter microbenchmarks are not end-to-end HTTP throughput.

## Limitations and attribution

This repository is intended for study and reproducibility. It is not a claim of original authorship or production readiness. No original source code or benchmark artifacts have been uploaded at initialization. Reuse of original code is subject to the original author's permission and applicable license.
