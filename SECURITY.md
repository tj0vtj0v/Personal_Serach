# Security

This is a **development/demo** stack. The vulnerabilities below are **known and accepted** for this stage. They must be addressed before any production-like deployment.

---

## Critical

### C-001 - Demo JWT secrets in tracked example configuration
| Field | Value |
|---|---|
| **File** | `LibreChat/.env.example` |
| **Risk** | The startup scripts copy `LibreChat/.env.example` to the local, untracked `LibreChat/.env` when no local file exists. If the example values are reused unchanged, anyone with repo access can know the demo secrets. |
| **Fix** | Keep `LibreChat/.env` untracked and replace generated demo values before production-like use. |

### C-002 - Demo CREDS_KEY / CREDS_IV in tracked example configuration
| Field | Value |
|---|---|
| **File** | `LibreChat/.env.example` |
| **Risk** | These values are copied into the local `LibreChat/.env` if the demo setup is used unchanged. They are used by LibreChat to encrypt/decrypt user API keys at rest. |
| **Fix** | Same as C-001. |

### C-003 - Meilisearch + PostgreSQL default credentials
| | Value |
|---|---|
| **MEILI_MASTER_KEY** | `DrhYf7zENyR6AlUCKmnz0eYASOQdl6zxH7s7MKFSfFCt` - hardcoded default in `docker-compose.yml` |
| **POSTGRES_PASSWORD** | `mypassword` - hardcoded in `docker-compose.yml` |

Both are publicly known defaults that can be read from the repository.

### C-004 - MongoDB runs without authentication
| Field | Value |
|---|---|
| **File** | `docker-compose.yml` |
| **Detail** | `command: mongod --noauth` - any container in the Docker network can read/write all LibreChat data. |
| **Fix** | Enable MongoDB auth, create a dedicated user, and update `MONGO_URI` in LibreChat. |

### C-005 - Docker images use mutable tags (no digest pinning)
| Image | Tag | Risk |
|---|---|---|
| `registry.librechat.ai/danny-avila/librechat-dev` | `:latest` | Tag can be overwritten by registry; a future `docker pull` may get a different (possibly compromised) image. |
| `registry.librechat.ai/danny-avila/librechat-rag-api-dev-lite` | `:latest` | Same |
| `getmeili/meilisearch` | `:v1.35.1` | Mutable tag |
| `pgvector/pgvector` | `:0.8.0-pg15-trixie` | Mutable tag |
| `mongo` | `:8.0.20` | Mutable tag |
| **Fix** | Pin all images to their SHA256 digest (e.g. `mongo@sha256:abc123...`). |

---

## High

### H-001 - No API key validation on `pareto-api`
| Field | Value |
|---|---|
| **File** | `src/api/http.py`, `src/api/service.py` |
| **Detail** | The endpoint expects a key (`librechat.yaml: apiKey: "pareto-test"`) but the backend never checks it. Anyone who can reach the container can call the RAG pipeline. |
| **Fix** | Extract `Authorization` header in `handle_chat_completions()` and verify against the configured key. |

### H-002 - Local `.env` must stay untracked
`LibreChat/.env` is a local runtime file and must not be committed. It is created from `LibreChat/.env.example` by the start scripts if missing. Production-like deployments must replace the copied example values with private values.

### H-003 - No TLS on any service
LibreChat UI, Meilisearch, and the Pareto API all communicate over plain HTTP. Credentials and session tokens are transmitted in cleartext on any network path.

### H-004 - No rate limiting or brute-force protection
LibreChat login, the Pareto API, and all other endpoints have no throttling. An attacker can brute-force passwords or API keys without restriction.

---

## Medium

### M-001 - Ollama has no application-layer authentication
| Field | Value |
|---|---|
| **File** | `docker-compose.yml` |
| **Detail** | The Compose-managed `ollama` service is reachable from other containers on the project network without an API key. This is acceptable for the local demo stack but should be isolated or protected before production-like use. |

### M-002 - MongoDB default database name
`MONGO_URI=mongodb://mongodb:27017/LibreChat` uses a predictable database name.

### M-003 - Meilisearch open within Docker network
The master key is known (`DrhYf7zENyR6AlUCKmnz0eYASOQdl6zxH7s7MKFSfFCt`) and Meilisearch is accessible from any container. While less critical inside a Docker network, it still violates least-privilege.

### M-004 - Container logs may contain sensitive data
Python tracebacks or LibreChat debug output may inadvertently log query content, API keys, or internal configuration.

---

## Low

### L-001 - No healthcheck on `pareto-api`
Docker Compose does not define a `healthcheck` for `pareto-api`. Startup order depends on a simple `depends_on` without condition, and the pipeline may fail if the embedding model is still loading.

### L-002 - Default PostgreSQL user name
`POSTGRES_USER=myuser` and `POSTGRES_DB=mydatabase` are generic defaults with no security value.

### L-003 - `--noauth` is explicit and documented
While a risk (C-004), it is at least visible in `docker-compose.yml` and not accidentally hidden.

---

## How to fix (quick wins)

1. **Rotate all secrets** - Generate new values, keep runtime `.env` files gitignored, reference private values via Compose.
2. **Pin images** - Run `docker pull <image>:<tag>` and replace the tag with `@sha256:<digest>`.
3. **Validate API key** - Add header checking before running `handle_chat_completions()`.
4. **Restrict internal service access** - Isolate Ollama, PostgreSQL, MongoDB, and Meilisearch with least-privilege Docker networks and credentials.
5. **Add HTTPS** - Place a reverse proxy (Caddy, nginx) in front of LibreChat.
