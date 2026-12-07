# Multithreaded Web Crawler

A Python web crawler explores a simulated web using multiple threads while preventing duplicate requests, respecting per-host limits and detecting when crawling is complete.

The project runs entirely offline using `FakeWeb`. No real websites are contacted and no third-party packages are required.

## Features

- Concurrent fetching with a configurable thread pool.
- URL normalization and duplicate prevention.
- Maximum two concurrent requests per host and at least 100 ms between request starts on the same host.
- Round-robin scheduling across hosts.
- Up to three retries after an initial failure, with exponential backoff (100, 200 and 400 ms).
- Configurable page and depth limits.
- Breadth-first traversal and termination detection.
- Pause, resume, stop and live statistics.
- Automated tests, performance benchmarks and a race condition demonstration.

## Project structure

```text
WebCrawler/
├── crawler.py         # Scheduler, synchronization and crawling logic
├── fake_web.py        # Simulated pages, links, delays and failures
├── main.py            # Main demonstration and live statistics
├── benchmark.py       # Thread-count performance comparison
├── test_crawler.py    # Automated correctness tests
├── naive_crawler.py   # Unsafe visited-set demonstration
└── README.md          # Project documentation
```

## Getting started

### Requirements

- Python 3.8 or newer

### Installation

```bash
git clone https://github.com/ArayikGevorgyan/WebCrawler.git
cd WebCrawler
```

### Running the project

```bash
python3 main.py
```

On Windows, use `python` instead of `python3` if necessary. The default demonstration uses 1,000 generated pages, 30 hosts and 32 worker threads. Press Ctrl+C to request a graceful stop.

## Architecture

```mermaid
flowchart TD
    A[Seed URLs] --> B[Normalize and deduplicate]
    B --> C[Depth frontier and per-host queues]
    C --> D[Round-robin scheduler]
    D --> E{Host eligible?}
    E -->|Yes| F[Thread pool]
    E -->|No| D
    F --> G[FakeWeb]
    G -->|Success| H[Collect discovered links]
    G -->|Failure| I{Retries remaining?}
    I -->|Yes| C
    I -->|No| J[Record permanent failure]
    H --> K{Current layer complete?}
    K -->|Yes| B
    K -->|No| C
```

## System Architecture

```mermaid
flowchart TD
    A["User / main.py"] --> B

    subgraph Crawler["crawler.py"]
        B["Crawler Controller"]
        B --> C["URL Normalization"]
        C --> D["Visited URL Set"]
        D --> E["Host Queues"]
        E --> F["Host Scheduler"]

        F --> G["Worker Thread 1"]
        F --> H["Worker Thread 2"]
        F --> I["Worker Thread N"]

        J["Thread Synchronization"] --- D
        J --- F

        K["Pause / Resume / Stop"] --> B
        L["Live Statistics"] --- B
    end

    G --> M["FakeWeb"]
    H --> M
    I --> M

    M --> N{"Fetch successful?"}
    N -->|Yes| O["Extract new links"]
    O --> C
    N -->|No| P["Retry Handler"]
    P -->|Retry allowed| E
    P -->|Limit reached| Q["Failed URL"]

    B --> R["Final Crawl Result"]

    S["test_crawler.py"] -.-> B
    T["benchmark.py"] -.-> B
    U["naive_crawler.py"] -.-> V["Race Condition Demo"]
```


The scheduler owns the discovery set and coordinates work using a condition variable. Worker threads perform simulated fetches and report results. A host that is temporarily unavailable does not occupy a worker merely to wait for its rate limit.

### Key concurrency mechanisms

| Mechanism | Purpose |
|---|---|
| `ThreadPoolExecutor` | Executes fetches concurrently |
| `Condition` | Protects shared state and coordinates scheduler wake-ups |
| `set` | Tracks discovered and fetched URLs |
| `deque` | Stores pending work and rotates hosts |
| `time.monotonic()` | Measures elapsed time and retry deadlines |
| Breadth-first layers | Preserves shortest-depth discovery across thread counts |

A layer is complete only when its queues are empty and no fetch is active. The next layer is built from discovered links. This avoids premature termination while workers are still producing URLs.

## Python API

```python
from fake_web import FakeWeb
from crawler import WebCrawler

web = FakeWeb(pages=1000, hosts=30)
crawler = WebCrawler(web)

result = crawler.crawl(
    seeds=[web.urls[0]],
    maxPages=1000,
    maxDepth=30,
    threads=32,
)

print(len(result.successful))
print(len(result.failed))
print(result.elapsed)
```

| Method | Description |
|---|---|
| `crawl(seeds, maxPages, maxDepth, threads)` | Runs a blocking crawl and returns `CrawlResult` |
| `pause()` | Pauses new scheduling during a crawl |
| `resume()` | Resumes scheduling |
| `stop()` | Requests cancellation of pending work |
| `stats()` | Returns current throughput, queue length, errors and active work |

Call the control methods from another thread while `crawl()` is running. Active fetches are allowed to finish. Seed URLs are at depth zero. The page limit counts distinct URLs started, not retry attempts.

## Experimental results

The following measurements were obtained on a MacBook Air using the included scripts.

### Main crawl

| Metric | Result |
|---|---:|
| Unique URLs started | 1,000 |
| Successful pages | 995 |
| Permanently failed pages | 5 |
| Total fetch attempts | 1,060 |
| Additional retry attempts | 60 |
| Failed attempts | 65 |
| Execution time | 8.89 s |
| Successful pages per second | 111.95 |
| Success rate | 99.5% |
| Final queue length / active fetches | 0 / 0 |

Failures are intentionally simulated. The crawler reached the exact unique-page limit and finished with no pending or active requests.

### Performance benchmark

```bash
python3 benchmark.py
```

The benchmark crawls 120 generated pages without simulated failures for each configuration.

| Threads | 3 hosts (pages/s) | 3 hosts (s) | 30 hosts (pages/s) | 30 hosts (s) |
|---:|---:|---:|---:|---:|
| 1 | 6.21 | 19.31 | 6.23 | 19.25 |
| 4 | 19.91 | 6.03 | 22.77 | 5.27 |
| 8 | 22.70 | 5.29 | 39.59 | 3.03 |
| 16 | 22.69 | 5.29 | 58.44 | 2.05 |
| 32 | 22.68 | 5.29 | 69.17 | 1.73 |

```mermaid
xychart-beta
    title "Throughput by thread count"
    x-axis [1, 4, 8, 16, 32]
    y-axis "Pages per second" 0 --> 80
    line [6.21, 19.91, 22.70, 22.69, 22.68]
    line [6.23, 22.77, 39.59, 58.44, 69.17]
```

The lower line represents 3 hosts; the upper line represents 30 hosts.

With three hosts, performance saturates at approximately 22.7 pages/s because at most six requests can run simultaneously and each host is rate-limited. With 30 hosts, the scheduler has more opportunities for concurrency.

Speedup is calculated as `T1 / Tp`. With 32 threads, the measured speedup is approximately **3.65x** for three hosts and **11.13x** for 30 hosts. The latter corresponds to approximately 34.8% parallel efficiency. These are single-run measurements, not universal performance guarantees.

## Testing

```bash
python3 -m unittest -v
```

| Test | Result |
|---|---|
| `test_exact_limit` | Passed |
| `test_normalize` | Passed |
| `test_reachable_and_politeness` | Passed |
| `test_retries` | Passed |

All four tests passed on the MacBook Air in 4.813 seconds. The reachability test compares crawling with one and 32 threads in a failure-free environment.

### Race condition demonstration

```bash
python3 naive_crawler.py
```

Observed output:

```text
Unique visited: 1 Fetches: 2
```

The naive implementation separates checking the visited set from inserting into it. Two threads can therefore both decide to fetch the same URL. The main crawler avoids this by centralizing discovery and scheduling.

## Limitations and future improvements

- Permanent failures can hide links to otherwise reachable pages.
- The exact page limit is achievable only when enough URLs are discoverable within the depth limit.
- Strict breadth-first layers can leave workers idle near layer boundaries.
- Pause, resume, manual stop and fairness need additional dedicated stress tests.
- Real HTTP, robots.txt support and persistent queue checkpoints are optional future improvements.

## Team responsibilities

| Team member | Assigned components |
|---|---|
| Arayik Gevorgyan | `crawler.py`, `main.py`, `naive_crawler.py` |
| Gor Barkhudaryan | `fake_web.py`, `test_crawler.py`, `benchmark.py` |
| Both | Integration, code review, documentation and presentation |

## References

- [Python concurrent.futures documentation](https://docs.python.org/3/library/concurrent.futures.html)
- [Python threading documentation](https://docs.python.org/3/library/threading.html)
- [Python urllib.parse documentation](https://docs.python.org/3/library/urllib.parse.html)
- [Python unittest documentation](https://docs.python.org/3/library/unittest.html)
- [Python time documentation](https://docs.python.org/3/library/time.html)
