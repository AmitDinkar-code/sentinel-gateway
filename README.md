# Sentinel Gateway

A polyglot API gateway with native C++17 rate limiting, behavioral anomaly detection, resilient HTTP forwarding and operational telemetry.

## Highlights

- Token bucket and sliding-window rate limiting, with 16 striped mutexes and a pure Python fallback.
- Four-arm GIL benchmark comparing Python, native calls with the GIL held or released, and batched native calls.
- FastAPI reverse proxy with longest-prefix routing, asynchronous HTTP forwarding, retries and circuit breakers.
- Python catalog and Java Spring Boot pricing services.
- Ten traffic features, MAD-based robust scoring, optional IsolationForest and sustained median scoring.
- SQLite event storage, React dashboard and deterministic or optional LLM explanations.

## Architecture

```mermaid
flowchart TD
    A[Client] --> B[FastAPI gateway]
    B --> C[Identity and native rate limiter]
    C --> D[Router and resilient proxy]
    D --> E[Python catalog]
    D --> F[Java pricing]
    B -. Post-response observation .-> G[Feature extraction and anomaly scoring]
    G --> H[SQLite and explanations]
    H --> I[React dashboard]
```

Rate limiting runs before forwarding. Observation and explanation run after the response, keeping those operations outside the triggering request's critical path.

## Performance

Measured on Linux x86_64, CPython 3.13.5, with 40,000 checks per thread, five repeats, and batches of 256.

| Threads | Python | C++ GIL held | C++ GIL released | C++ batched |
|---:|---:|---:|---:|---:|
| 1 | 1,387,267 | 2,597,074 | 2,331,914 | 3,353,060 |
| 2 | 1,285,047 | 2,564,503 | 1,009,784 | 3,593,604 |
| 4 | 1,309,734 | 2,460,881 | 210,458 | 2,651,154 |
| 8 | 1,291,988 | 2,485,786 | 154,545 | 2,894,500 |

Values are rate-limiter checks per second, not HTTP throughput. At eight threads, native GIL-held checks achieved 1.92x Python throughput; releasing the GIL per call was 16.1x slower than holding it; batching recovered 18.73x over per-call release. The gateway therefore holds the GIL for individual native checks.

## Validation

- Native-enabled automated suite: 64 passed.
- Python fallback: 50 passed; 14 native-only tests skipped.
- Local HTTP smoke test: 80/80 normal requests succeeded; 45/60 burst requests returned HTTP 429; scanner flagged; zero of eight normal clients flagged.
- JavaScript token-bucket parity and pricing circuit-breaker failure path verified.

See [BENCHMARKS.md](BENCHMARKS.md) for methods, raw results and verification limits.

## Run locally

Install Docker with Compose and run:

```bash
docker compose up --build
```

Open http://localhost:8000. For a native setup, use Python 3.11–3.13, a C++17 compiler, JDK 21, Maven and GNU Make.

```bash
make setup
make test
make run
make bench
make demo
```

For a local HTTP smoke test after building the extension:

```bash
python tools/smoke_local.py
```

Explanations default to offline templates. Optional Anthropic integration requires `ANTHROPIC_API_KEY` and `SENTINEL_LLM_PROVIDER=anthropic`.

## Repository layout

| Directory | Responsibility |
|---|---|
| native/ | C++ rate limiter and Python bindings |
| gateway/ | Routing, policy, scoring, storage and telemetry |
| services/ | Python and Java upstreams |
| dashboard/ | React operations console |
| bench/ | Performance and traffic experiments |
| tests/ | Automated test suite |
| docs/ | Browser token-bucket demo |
| infra/ | Container and deployment configuration |

## Known limits

Rate-limit and anomaly state are process-local. The operations dashboard is unauthenticated, and demo identity/tier headers are trusted. Use locally or behind appropriate access controls. Full Java and Docker execution, hosted deployment, and live LLM integration were not verified in the measured environment.

See [DECISIONS.md](DECISIONS.md) for design rationale, [FILE_MANIFEST.md](FILE_MANIFEST.md) for the file index and [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md) for credits and provenance.
