# Benchmarks and validation

## Environment and method

Linux x86_64, GIL-enabled CPython 3.13.5, GCC C++17. Four implementations, 40,000 checks per thread, five repeats (best result), 16 stripes and batch size 256. Run `make bench` to repeat.

| Threads | Python | C++ held | C++ released | C++ batched |
|---:|---:|---:|---:|---:|
| 1 | 1,387,267 | 2,597,074 | 2,331,914 | 3,353,060 |
| 2 | 1,285,047 | 2,564,503 | 1,009,784 | 3,593,604 |
| 4 | 1,309,734 | 2,460,881 | 210,458 | 2,651,154 |
| 8 | 1,291,988 | 2,485,786 | 154,545 | 2,894,500 |

At eight threads: native held/Python 1.924x; native released/held 0.062x; batch/released 18.729x; best/Python 2.240x. These are isolated rate-limiter checks per second.

Raw measurements: [benchmark JSON](outputs/reproduced_benchmark.json).

## Validation

- Python compileall passed; native extension compiled and loaded.
- 64 automated tests passed with native extension; 50 passed and 14 skipped without it.
- JavaScript/Python cross-check passed four fixed-time cases; native burst pattern and Python/native parity verified.
- React JSX, YAML, TOML and Maven XML parsed; Makefile dry-run succeeded.
- Local HTTP test: 80 normal requests succeeded, no normal clients flagged, scanner flagged, stored explanation served; burst returned 15 HTTP 200 and 45 HTTP 429. Five absent-pricing calls returned 502 followed by 503 from the open breaker; catalog remained healthy.

Raw measurements: [HTTP smoke JSON](outputs/reproduced_e2e.json). Run `python tools/smoke_local.py`.

## Scope

Maven and Docker were unavailable in the test environment. Running Java service, complete container stack, hosted deployment, full browser rendering, live LLM calls and production security were not verified. The smoke test exercises the absent Java upstream deliberately, not a running pricing service. Historical design experiments are credited separately in [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md).
