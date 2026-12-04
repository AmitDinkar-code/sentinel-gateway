# Reconstruction and verification record

## Provenance

Source reference: Viraj Vekariya, *Book 3 — Sentinel Gateway*, Chapter 18, Appendix A (pages 45–146). The project is reconstructed for personal learning; original design, code listings, and historical experiments are credited to that author. The PDF is not included in the repository. No original project license was supplied, so none has been invented. Confirm redistribution rights before making the code public.

## What was restored

Forty complete file listings were extracted from the PDF's monospaced source text. They include the original C++17 token-bucket and sliding-window algorithms, pybind11 bindings, matching Python registry, limiter policy layer, FastAPI request pipeline, proxy/circuit-breaker implementation, feature extraction and both scoring algorithms, deterministic/optional LLM explanation code, SQLite and telemetry modules, Python catalog, all five Java classes and Maven POM, React dashboard, benchmark and traffic scripts, cross-check tool, container/deployment files, CI, Makefile, requirements, and reference design documents.

PDF extraction can wrap a source line at the page's text width. Wrapped expressions and URLs were repaired, and Makefile recipe tabs were restored. Original blank lines may differ; byte-for-byte equivalence to the original repository is not asserted. The restored source includes the original demo architecture and limitations rather than silently redesigning it.

## What was reconstructed or added

The reference book does not print the original test bodies, browser-only demo source, Java application properties, or ignore files. The following were created from the book's behavioral specification and deployment configuration:

- Five test modules and shared fixtures. The 52 named behaviors described in Chapter 18 expand to 64 collected tests through backend parameterization. Native-specific tests are skipped when the extension is not present.
- `docs/bucket.js` and `docs/index.html`: independent browser token bucket and a static interactive demo.
- `services/java-service/src/main/resources/application.properties`: port 8102 and pricing fault/latency configuration.
- `.gitignore`, `.dockerignore`, `.env.example`, and output directory metadata.
- `tools/smoke_local.py`: starts two actual localhost processes and verifies the native gateway, catalog, anomaly detection, explanations, rate limiting, and the isolated circuit breaker when the Java backend is intentionally absent.
- `RECONSTRUCTION.md`, `FILE_MANIFEST.md`, and separately labelled actual verification results.

Minimal integration repairs: install dependencies before invoking the native Makefile target, make Java discovery work on Linux/macOS, limit the local startup trap to its own children, set the Java-deployed indicator for the full local stack, and clarify provenance in the README and decision document. These are reconstruction changes, not claims about the original author's source history.

## Verified in this environment

- Linux x86_64, CPython 3.13.5 (GIL enabled), GCC C++17; Java 21 is installed.
- All Python source files compiled with `compileall`.
- Recovered C++ translation units compiled into a loadable extension, version `0.1.0`, using the pybind11 headers available in the environment. The separate `pybind11` Python package was not installed; compilation was performed directly with GCC and the installed vendored headers. The ordinary `native/setup.py` remains the intended portable build path after installing the requirements.
- Native-enabled automated suite: **64 passed**.
- Extension hidden and `SENTINEL_LIMITER_BACKEND=python`: **50 passed, 14 native-only tests skipped**.
- JavaScript/Python cross-check passed all four fixed-time cases, native burst pattern matched, and the longer Python/native parity test passed.
- React JSX parsed without syntax errors. Full browser rendering and CDN availability were not tested.
- YAML, TOML and Maven XML parsed successfully; Makefile dry-run succeeded.
- Full native benchmark completed: 40,000 checks per thread, five repeats, batch size 256, one/two/four/eight threads. Actual result: `outputs/reproduced_benchmark.json`.
- Actual HTTP smoke test completed: all 80 normal traffic requests succeeded; the scanner was flagged and none of eight normal clients were flagged; a stored deterministic explanation was served; the 60-request burst produced 15 HTTP 200 and 45 HTTP 429 responses; five pricing calls returned 502 for the intentionally absent upstream, and the next was rejected with 503 by its open circuit breaker while catalog forwarding remained healthy. Actual result: `outputs/reproduced_e2e.json`.

### New benchmark results (checks per second, rounded)

| Threads | Pure Python | C++, GIL held | C++, GIL released each call | C++, batch of 256 |
|---:|---:|---:|---:|---:|
| 1 | 1,387,267 | 2,597,074 | 2,331,914 | 3,353,060 |
| 2 | 1,285,047 | 2,564,503 | 1,009,784 | 3,593,604 |
| 4 | 1,309,734 | 2,460,881 | 210,458 | 2,651,154 |
| 8 | 1,291,988 | 2,485,786 | 154,545 | 2,894,500 |

At eight threads: native held/Python 1.924x; native released/held 0.062x (about 16.1x slower); native batched/released 18.729x; best/Python 2.240x. These measurements reproduce the qualitative conclusion of the original project, not its hardware-specific numerical claims. The benchmark measures rate-limiter checks, not whole HTTP throughput. Its original best-of-five timing method was retained.

## Remaining verification gaps

Maven and Docker are not installed in the reconstruction environment; Maven Central could not be resolved. The original five Java files and POM are restored and application properties are reconstructed, but the Spring Boot build, the actual Java HTTP service, all three containers, and hosted deployments were not executed. The complete original four-phase end-to-end experiment has not been reproduced. The local smoke test deliberately exercises the catalog and the pricing breaker's failure path, not a running Java backend. No live LLM request was made. No production security review has been performed. The demo trusts request-supplied identity and tier headers, uses process-local limiter/anomaly state, and exposes an unauthenticated operations dashboard, so use locally or behind appropriate access controls.

No new GitHub changes were made while reconstructing the project. Build binaries, caches, local SQLite files, credentials, and the source PDF should not be committed.
