# Jagadish-system-design-stateless-containers-lab

**Recruiter summary.** Why stateless servers scale and stateful ones
produce the "random logout", as tested offline code: round-robin
routing over in-memory sessions, the sticky-session patch and what
happens when that server dies, the stateless fix (shared session
store or signed token — any server, add/remove/kill freely), and
containers as a reproducible content-addressed manifest (build once,
promote the same digest) contrasted with a VM image carrying a whole
guest OS. Fictional NorthHarvest scenario.
**20 tests, all passing locally; standard library only, no
Docker daemon, no cloud, no network.**

## Test count

```text
20 tests
```

## Demo

```text
01 Stateful round-robin: web-1:ok rejected:session_not_on_this_server web-1:ok rejected:session_not_on_this_server  <- random logout
02 Sticky patch: web-1:ok:farmer-7 then web-1:ok:farmer-7
03 Sticky server dies, session lost: reason=session_not_on_this_server
04 Stateless shared store: api-1:ok:farmer-7 api-2:ok:farmer-7 api-1:ok:farmer-7 api-2:ok:farmer-7
05 Kill api-1, no logout: api-2:ok:farmer-7 api-2:ok:farmer-7
06 Scale add api-3 remove api-2: api-3:ok:farmer-7
07 Signed token, any server, no lookup: jwt-1:ok:farmer-7 jwt-2:ok:farmer-7
08 Forged token rejected: reason=token_invalid
09 Container digest reproducible: same=True digest=sha256:a92cfe7b6ab7...
10 Promote same digest dev->prod: True
11 One layer changes, digest changes: True
12 Container vs VM: container=168MB/2s vm=8360MB/90s ratio=49.8x shares_kernel=True
Final safe state: stateless_any_server=True kill_no_logout=True digest_reproducible=True forged_rejected=True safe=True
```

## Purpose — who this is for

For an engineer who wants to show, not just describe, why "keep the
session in server memory" breaks the moment a second server appears,
why sticky sessions are a patch rather than a fix, what stateless
really means (state moves out — to a shared store or a signed token —
it does not vanish), and why a container image is a small, fast,
reproducible package while a VM carries and boots a whole OS.

## Architecture

```mermaid
flowchart LR
    LB[load balancer] --> A[api-1 stateless]
    LB --> B[api-2 stateless]
    LB --> C[api-3 added later]
    A --> Store[(shared session store)]
    B --> Store
    C --> Store
    Image[container image digest] -->|same digest promoted| A
    Image --> B
    Image --> C
```

## Module map

| File | Idea |
|---|---|
| `stateless_containers/core.py` | `StatefulServer`, `SharedSessionStore`, `StatelessServer`, `LoadBalancer` (round-robin/sticky), signed claims, `ContainerImage` manifest digest, `VMImage`, `compare_packaging` |
| `stateless_containers/scenario.py` | NorthHarvest end-to-end demo |
| `tests/test_stateless_containers.py` | Random logout, sticky death, kill/scale, forged token, digest reproducibility |

## Gates and bypass attempts (all rejected, all tested)

- Request landing on a server that never saw the login → `session_not_on_this_server`.
- Sticky-pinned server killed → session lost, explicit error, no silent fallback.
- Forged signed token → `token_invalid` on every server.
- Logout via shared-store delete → rejected on every server at once.
- No healthy servers → `no_healthy_servers`, never a fake success.
- One layer or env value changes → image digest changes; identical inputs → identical digest.

## Knowledge checks

1. Why does adding a second stateful server log users out "randomly"?
2. What does a sticky session fix, and what two problems does it keep?
3. Stateless does not mean stateless data — where does the state go?
4. Why promote an image digest instead of rebuilding per environment?
5. What does a container share with the host that a VM does not?

## Run it

```bash
python3 scripts/demo.py
uv run --no-project --with pytest python -m pytest -q
```

## Honesty notes

Offline teaching model: servers, the load balancer, the store and the
image manifest are deterministic stand-ins — no real Docker, Kubernetes,
or cloud resources are created. Sizes/boot times in the comparison are
illustrative scenario numbers, not benchmarks. NorthHarvest is fictional.
