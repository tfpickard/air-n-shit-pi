# Multi-Agent Collaboration Guide

## Overview

This document defines how to decompose the air-n-shit-pi project into parallelizable workstreams for multi-agent collaboration. Each agent/workstream focuses on a specific domain with clear interfaces and minimal cross-dependencies.

## Principles

1. **Clear Boundaries**: Each agent owns a well-defined domain
2. **Interface Contracts**: Agents communicate via documented schemas/APIs
3. **Parallel Execution**: Maximize concurrent work where possible
4. **Integration Points**: Clearly defined merge points and dependencies
5. **Quality Gates**: Each agent must meet production-ready standards before integration

---

## Agent Roster & Responsibilities

### Agent 1: Schema & Contracts Architect
**Domain**: Shared schemas, type definitions, API contracts

**Deliverables**:
- `shared/schemas/` - JSON Schema definitions
  - `reading.schema.json` - Sensor reading format
  - `device.schema.json` - Device metadata
  - `config.schema.json` - Configuration format
  - `ingest-request.schema.json` - Cloud ingest request
  - `ingest-response.schema.json` - Cloud ingest response
- `shared/types/` - TypeScript type definitions
  - `reading.ts`
  - `device.ts`
  - `api.ts`
- `shared/python/` - Python Pydantic models
  - `models.py` - All shared models
  - `validators.py` - Custom validators
- `shared/constants/` - Shared enums and constants
  - `sensor_types.ts` / `sensor_types.py`
  - `units.ts` / `units.py`

**Dependencies**: None (first to execute)

**Completion Criteria**:
- All schemas valid against JSON Schema Draft 7
- TypeScript types compile with `strict: true`
- Python models pass mypy strict checks
- Version 1.0.0 tagged
- README with examples

**Estimated Complexity**: Medium (2-3 hours)

---

### Agent 2: Edge Database & Migrations
**Domain**: SQLite schema, migrations, database layer

**Deliverables**:
- `edge/alembic/` - Migration framework setup
- `edge/alembic/versions/001_initial.py` - Initial schema
- `edge/src/edge/db/models.py` - SQLAlchemy models
- `edge/src/edge/db/connection.py` - Connection pool & session management
- `edge/src/edge/db/repositories.py` - Data access layer (repository pattern)
- `edge/tests/db/` - Database integration tests

**Database Tables**:
- `readings` - Time-series sensor data
- `gps_fixes` - GPS location data
- `device_state` - Device health singleton
- `config_history` - Config versioning audit trail

**Dependencies**:
- Agent 1 (schemas for model validation)

**Completion Criteria**:
- Migrations run cleanly (upgrade/downgrade)
- WAL mode enabled by default
- Connection pooling configured
- Repository pattern with proper transactions
- 90%+ test coverage
- Performance: <10ms for writes, <50ms for complex queries
- README with usage examples

**Estimated Complexity**: Medium-High (4-5 hours)

---

### Agent 3: Sensor Drivers & Abstraction Layer
**Domain**: Hardware interfacing, sensor polling, driver abstraction

**Deliverables**:
- `edge/src/edge/sensors/base.py` - Abstract sensor interface
- `edge/src/edge/sensors/scd40.py` - CO₂ sensor driver (I2C)
- `edge/src/edge/sensors/sgp40.py` - VOC sensor driver (I2C)
- `edge/src/edge/sensors/presence.py` - Presence sensor (GPIO/I2C + abstract)
- `edge/src/edge/sensors/gps.py` - GPS NMEA parser (serial)
- `edge/src/edge/sensors/cellular.py` - Cellular metrics (ModemManager)
- `edge/src/edge/sensors/simulator.py` - Mock sensors for dev/test
- `edge/src/edge/sensors/health.py` - Sensor health monitoring
- `edge/tests/sensors/` - Unit tests with mocks

**Key Features**:
- Timeout handling (per-sensor configurable)
- Retry logic with exponential backoff
- Health state tracking (ok/degraded/failed)
- Graceful degradation (continue with remaining sensors)
- Structured logging with correlation IDs

**Dependencies**:
- Agent 1 (schemas for reading format)
- External libraries: `smbus2`, `pynmea2`, `RPi.GPIO` (with fallback)

**Completion Criteria**:
- All drivers implement base interface
- Simulator mode works without hardware
- Health checks accurately detect failures
- 85%+ test coverage (mocked I2C/serial)
- Performance: <100ms per read
- README with wiring diagrams

**Estimated Complexity**: High (6-8 hours)

---

### Agent 4: Edge Services - Sensor Poller
**Domain**: Continuous sensor polling service

**Deliverables**:
- `edge/src/edge/services/sensor_poller.py` - Main polling orchestrator
- `edge/src/edge/services/scheduler.py` - Per-sensor scheduling
- `edge/src/edge/utils/correlation.py` - Correlation ID generation
- `edge/systemd/edge-sensors.service` - systemd unit file
- `edge/tests/services/test_sensor_poller.py`

**Key Features**:
- Async polling loops (asyncio)
- Configurable intervals per sensor
- Jitter tolerance
- In-memory cache for latest values
- Write to DB via repository layer
- Emit structured logs (JSON)
- Graceful shutdown (SIGTERM handler)

**Dependencies**:
- Agent 2 (database layer)
- Agent 3 (sensor drivers)

**Completion Criteria**:
- Runs continuously without memory leaks
- Handles sensor failures gracefully
- Respects configured intervals (±5% jitter)
- systemd service restarts on crash
- 80%+ test coverage
- README with deployment instructions

**Estimated Complexity**: Medium-High (5-6 hours)

---

### Agent 5: Edge Crypto & Authentication
**Domain**: Device identity, key management, request signing

**Deliverables**:
- `edge/src/edge/crypto/keys.py` - Ed25519 keypair generation/loading
- `edge/src/edge/crypto/signing.py` - Request signing/verification
- `edge/scripts/generate-keys.py` - Key generation CLI
- `edge/scripts/provision.py` - Device provisioning script
- `edge/tests/crypto/` - Crypto tests

**Key Features**:
- Generate device_id (UUID v4)
- Generate Ed25519 keypair
- Store private key with chmod 600
- Sign requests (timestamp, nonce, body hash)
- Verify signatures (for testing)

**Dependencies**:
- Agent 1 (ingest request schema)
- External library: `cryptography` or `PyNaCl`

**Completion Criteria**:
- Keys stored securely (/var/lib/edge-sensors/)
- Filesystem permissions enforced (600 for private key)
- Signing function compatible with cloud verification
- 95%+ test coverage
- README with provisioning workflow

**Estimated Complexity**: Low-Medium (3-4 hours)

---

### Agent 6: Edge Uploader Service
**Domain**: Store-and-forward upload queue, cloud synchronization

**Deliverables**:
- `edge/src/edge/services/uploader.py` - Main uploader daemon
- `edge/src/edge/services/queue.py` - Queue management (DB-backed)
- `edge/src/edge/services/backoff.py` - Exponential backoff with jitter
- `edge/systemd/edge-uploader.service` - systemd unit file
- `edge/tests/services/test_uploader.py`

**Key Features**:
- Poll DB for `ingest_status = 'pending'` OR `'failed'` with backoff
- Batch readings (100 per request)
- Sign requests using Agent 5's crypto module
- POST to cloud `/api/ingest`
- Parse idempotent responses (ack ingested IDs)
- Update DB status to `'sent'` or increment `attempt_count`
- Exponential backoff: 5s → 300s with ±20% jitter
- Bandwidth throttling (optional, configurable)
- Offline operation (queue grows gracefully)

**Dependencies**:
- Agent 2 (database)
- Agent 5 (request signing)
- Agent 1 (ingest request schema)

**Completion Criteria**:
- Zero data loss during network outages (verified via tests)
- Respects backoff intervals
- Handles 4xx errors (don't retry) vs 5xx (retry)
- Idempotency: can re-send same reading ID safely
- 85%+ test coverage
- README with configuration options

**Estimated Complexity**: High (6-7 hours)

---

### Agent 7: Edge API Service (FastAPI)
**Domain**: Local REST API for UI and admin

**Deliverables**:
- `edge/src/edge/services/api.py` - FastAPI application
- `edge/src/edge/services/routes/` - Endpoint modules
  - `health.py` - GET /api/health
  - `metrics.py` - GET /api/metrics
  - `readings.py` - GET /api/latest, GET /api/readings
  - `gps.py` - GET /api/gps/latest, GET /api/gps/track
  - `network.py` - GET /api/network
  - `config.py` - GET /api/config, POST /api/config
  - `export.py` - POST /api/actions/export
- `edge/src/edge/middleware/auth.py` - Bearer token authentication
- `edge/systemd/edge-api.service` - systemd unit file
- `edge/tests/api/` - API integration tests

**Key Features**:
- CORS configured for local UI
- Bearer token auth (admin token from file)
- Prometheus metrics endpoint (or JSON)
- Query historical data with filters
- Export to QuickFAT on demand
- Health checks for all services

**Dependencies**:
- Agent 2 (database queries)
- Agent 3 (sensor health status)
- Agent 8 (export to QuickFAT)

**Completion Criteria**:
- All endpoints documented with OpenAPI
- Authentication enforced on mutating endpoints
- 90%+ test coverage
- Performance: p95 <50ms latency
- README with API examples

**Estimated Complexity**: High (6-7 hours)

---

### Agent 8: Edge Export to QuickFAT
**Domain**: Data export to removable storage

**Deliverables**:
- `edge/src/edge/export/quickfat.py` - Mount detection & export
- `edge/src/edge/export/formats.py` - CSV/JSONL formatters
- `edge/src/edge/export/checksums.py` - SHA256 checksum generation
- `edge/scripts/export-to-quickfat.py` - CLI tool
- `edge/tests/export/` - Export tests

**Export Format**:
```
/media/quickfat/export_YYYY-MM-DD_HHMMSS/
  readings.csv
  readings.jsonl
  gps_track.jsonl
  metadata.json
  checksums.sha256
```

**Dependencies**:
- Agent 2 (query readings from DB)

**Completion Criteria**:
- Detects mounted QuickFAT (or any FAT32 device)
- Exports specified time range
- Includes metadata (device_id, export timestamp, record count)
- Checksums validate
- 85%+ test coverage
- README with usage examples

**Estimated Complexity**: Low-Medium (3-4 hours)

---

### Agent 9: Edge Configuration Management
**Domain**: Config file loading, validation, hot-reload

**Deliverables**:
- `edge/src/edge/config.py` - Config loader with Pydantic validation
- `edge/config/default.yaml` - Default configuration
- `edge/config/example.yaml` - Annotated example
- `edge/src/edge/config/schema.py` - Config Pydantic models
- `edge/tests/config/` - Config validation tests

**Config Sections**:
- `device` - device_id, name
- `database` - path, WAL settings
- `sensors` - per-sensor intervals, timeouts, enabled flags
- `api` - host, port, admin_token_path
- `uploader` - cloud_url, batch_size, backoff settings
- `logging` - level, format, destination

**Dependencies**:
- Agent 1 (config.schema.json)

**Completion Criteria**:
- YAML/TOML support (choose one)
- Validation on load (fail fast with clear errors)
- Environment variable overrides (e.g., `EDGE_DATABASE_PATH`)
- Hot-reload support (SIGHUP handler)
- 90%+ test coverage
- README with all config options documented

**Estimated Complexity**: Low-Medium (3-4 hours)

---

### Agent 10: Cloud Database & Migrations
**Domain**: Vercel Postgres schema, ORM, migrations

**Deliverables**:
- `cloud/prisma/schema.prisma` - Prisma schema (or Drizzle equivalent)
- `cloud/prisma/migrations/` - Migration files
- `cloud/src/lib/db.ts` - Database client singleton
- `cloud/src/lib/repositories/` - Data access layer
  - `devices.ts`
  - `readings.ts`
  - `alerts.ts`
  - `nonces.ts` (replay protection)
- `cloud/tests/db/` - Database tests

**Database Tables**:
- `devices` - Device registry
- `device_keys` - Public keys for auth
- `readings` - Cloud replica of sensor data
- `gps_fixes` - Cloud replica of GPS data
- `alerts` - Threshold alerts
- `request_nonces` - Replay protection (TTL: 10 min)

**Dependencies**:
- Agent 1 (schemas)

**Completion Criteria**:
- Migrations run on Vercel deployment
- Connection pooling configured
- Repository pattern with transactions
- Indexes on high-query columns
- 85%+ test coverage
- README with setup instructions

**Estimated Complexity**: Medium-High (4-5 hours)

---

### Agent 11: Cloud Ingest API
**Domain**: Device data ingestion, authentication, validation

**Deliverables**:
- `cloud/src/app/api/ingest/route.ts` - POST /api/ingest
- `cloud/src/lib/auth.ts` - Ed25519 signature verification
- `cloud/src/lib/validation.ts` - Zod schemas for ingest request
- `cloud/src/lib/rate-limit.ts` - Per-device rate limiting
- `cloud/tests/api/ingest.test.ts`

**Key Features**:
- Verify Ed25519 signature
- Timestamp window check (±5 min)
- Nonce deduplication (store in DB)
- Schema validation (Zod)
- Batch insert readings
- Return idempotent acks
- Rate limit: 100 req/min per device

**Dependencies**:
- Agent 1 (schemas)
- Agent 5 (signature verification logic - port to TS)
- Agent 10 (database)

**Completion Criteria**:
- Signature verification matches edge signing
- Replay attacks prevented (tested)
- Rate limiting enforced
- 4xx errors for client mistakes, 5xx for server errors
- 90%+ test coverage
- README with API contract

**Estimated Complexity**: High (6-7 hours)

---

### Agent 12: Cloud Device Registration API
**Domain**: Device registration, key management

**Deliverables**:
- `cloud/src/app/api/devices/register/route.ts` - POST /api/devices/register
- `cloud/src/app/api/devices/route.ts` - GET /api/devices (list)
- `cloud/src/app/api/devices/[id]/route.ts` - GET /api/devices/:id
- `cloud/tests/api/devices.test.ts`

**Key Features**:
- Register device with public key
- Manual approval workflow (admin token required) OR auto-approve (configurable)
- List all devices with status
- Get device detail (latest readings, health)

**Dependencies**:
- Agent 10 (database)

**Completion Criteria**:
- Admin-only registration endpoint
- Public key stored securely
- Device detail includes health status
- 85%+ test coverage
- README with registration workflow

**Estimated Complexity**: Medium (4-5 hours)

---

### Agent 13: Cloud Readings Query API
**Domain**: Historical data query

**Deliverables**:
- `cloud/src/app/api/readings/route.ts` - GET /api/readings
- `cloud/src/lib/query-builder.ts` - SQL query builder for filters
- `cloud/tests/api/readings.test.ts`

**Query Params**:
- `device_id` (required)
- `from` (ISO timestamp)
- `to` (ISO timestamp)
- `sensor_type` (optional filter)
- `limit` (default 1000, max 10000)
- `offset` (pagination)

**Dependencies**:
- Agent 10 (database)

**Completion Criteria**:
- Efficient queries with proper indexes
- Pagination support
- Time range validation
- 85%+ test coverage
- README with query examples

**Estimated Complexity**: Medium (3-4 hours)

---

### Agent 14: Cloud Dashboard UI - Components
**Domain**: Reusable React components

**Deliverables**:
- `cloud/src/components/ui/` - Base UI components (shadcn/ui)
- `cloud/src/components/DeviceCard.tsx` - Device summary card
- `cloud/src/components/SensorChart.tsx` - Generic time-series chart (Recharts)
- `cloud/src/components/PresenceTimeline.tsx` - Event timeline
- `cloud/src/components/GpsMap.tsx` - Map with location marker (Leaflet)
- `cloud/src/components/HealthBadge.tsx` - Health status indicator
- `cloud/src/components/AlertPanel.tsx` - Alerts list
- `cloud/tests/components/` - Component tests (React Testing Library)

**Dependencies**:
- Agent 1 (TypeScript types)

**Completion Criteria**:
- All components typed with TypeScript strict
- Responsive design (mobile + desktop)
- Accessible (WCAG 2.1 AA)
- 80%+ test coverage
- Storybook examples (optional but recommended)
- README with component API

**Estimated Complexity**: High (7-8 hours)

---

### Agent 15: Cloud Dashboard UI - Pages
**Domain**: Next.js pages and routing

**Deliverables**:
- `cloud/src/app/layout.tsx` - Root layout
- `cloud/src/app/page.tsx` - Home (devices overview)
- `cloud/src/app/devices/page.tsx` - Device list
- `cloud/src/app/devices/[id]/page.tsx` - Device detail
- `cloud/src/app/devices/[id]/trace/[readingId]/page.tsx` - Trace view
- `cloud/src/app/alerts/page.tsx` - Alerts dashboard
- `cloud/tests/pages/` - Page integration tests

**Key Features**:
- Server components where possible (Next.js App Router)
- Client components for interactive charts
- Auto-refresh for live data (polling every 10s or SSE)
- Loading states and error boundaries
- SEO metadata

**Dependencies**:
- Agent 13 (readings API)
- Agent 14 (UI components)

**Completion Criteria**:
- All pages render without errors
- Navigation works (Next.js Link)
- Loading states UX-polished
- 75%+ test coverage
- README with page descriptions

**Estimated Complexity**: High (7-8 hours)

---

### Agent 16: Cloud Alerts & Threshold Logic
**Domain**: Alert generation, threshold monitoring

**Deliverables**:
- `cloud/src/lib/alerts/engine.ts` - Alert evaluation engine
- `cloud/src/lib/alerts/rules.ts` - Threshold rule definitions
- `cloud/src/app/api/alerts/route.ts` - GET /api/alerts
- `cloud/src/app/api/alerts/[id]/resolve/route.ts` - POST resolve
- Background job or webhook integration for notifications
- `cloud/tests/alerts/` - Alert tests

**Alert Rules**:
- CO₂ > 1000 ppm for > 5 minutes
- VOC Index > 300 for > 5 minutes
- Sensor degraded/failed
- Device offline > 10 minutes

**Dependencies**:
- Agent 10 (database)
- Agent 13 (readings query)

**Completion Criteria**:
- Alerts trigger correctly based on rules
- Alert state management (active/resolved)
- 85%+ test coverage
- README with alert configuration

**Estimated Complexity**: Medium-High (5-6 hours)

---

### Agent 17: Observability & Logging
**Domain**: Structured logging, metrics, health checks

**Deliverables**:
- `edge/src/edge/utils/logging.py` - JSON logging formatter
- `edge/src/edge/utils/metrics.py` - Prometheus metrics (optional: prometheus-client)
- `cloud/src/lib/logger.ts` - Structured logger (Winston or Pino)
- `cloud/src/lib/metrics.ts` - Cloud metrics
- Log rotation guidance
- `edge/scripts/health-check.sh` - CLI health check script

**Key Metrics** (Edge):
- `sensor_readings_total`
- `sensor_read_duration_seconds`
- `sensor_errors_total`
- `upload_attempts_total`
- `db_query_duration_seconds`

**Key Metrics** (Cloud):
- `api_requests_total`
- `api_request_duration_seconds`
- `ingest_readings_total`
- `auth_failures_total`

**Dependencies**:
- All agents (integrated throughout)

**Completion Criteria**:
- Structured logs (JSON) on edge and cloud
- Health endpoints return accurate status
- Metrics exportable (Prometheus or JSON)
- README with monitoring setup

**Estimated Complexity**: Medium (4-5 hours)

---

### Agent 18: CI/CD & Build Pipeline
**Domain**: GitHub Actions, linting, testing, deployment

**Deliverables**:
- `.github/workflows/edge-ci.yml` - Edge lint/test/build
- `.github/workflows/cloud-ci.yml` - Cloud lint/test/build/deploy
- `justfile` or `Makefile` - Task runner
- `.gitignore` - Ignore rules
- Edge build script (package for deployment)
- Cloud deployment config (Vercel auto-deploy)

**CI Stages**:
1. **Lint**:
   - Edge: `ruff check`, `mypy`
   - Cloud: `eslint`, `prettier --check`
2. **Test**:
   - Edge: `pytest --cov`
   - Cloud: `vitest` or `jest`
3. **Build**:
   - Edge: Create deployment tarball or .deb
   - Cloud: `next build`
4. **Deploy** (on release tag):
   - Cloud: Auto-deploy to Vercel
   - Edge: Upload artifact to GitHub Releases

**Dependencies**:
- All agents (must be complete)

**Completion Criteria**:
- CI passes on all PRs
- Deployment works end-to-end
- Version embedded in builds (git SHA + semver)
- README with CI/CD documentation

**Estimated Complexity**: Medium (4-5 hours)

---

### Agent 19: Documentation & Setup Guides
**Domain**: README files, setup instructions, diagrams

**Deliverables**:
- `README.md` - Main repo README
- `edge/README.md` - Edge setup guide
- `cloud/README.md` - Cloud deployment guide
- `docs/ARCHITECTURE.md` - Architecture overview (this may reference CLAUDE.MD)
- `docs/PROVISIONING.md` - Device provisioning workflow
- `docs/SECURITY.md` - Security model documentation
- `docs/TROUBLESHOOTING.md` - Common issues

**Content Requirements**:
- Prerequisites (hardware, software)
- Step-by-step setup (edge and cloud)
- Configuration options
- Deployment instructions
- Backup/restore procedures
- Monitoring recommendations
- FAQ

**Dependencies**:
- All agents (documentation written after implementation)

**Completion Criteria**:
- Reproducible setup by new developer (tested)
- All configuration options documented
- Troubleshooting guide covers common issues
- Architecture diagrams included (ASCII or Mermaid)

**Estimated Complexity**: Medium (5-6 hours)

---

### Agent 20: Integration Testing & E2E Validation
**Domain**: End-to-end testing, integration verification

**Deliverables**:
- `edge/tests/e2e/` - Edge end-to-end tests
- `cloud/tests/e2e/` - Cloud end-to-end tests
- `tests/integration/` - Cross-system integration tests
- Test data fixtures
- Integration test CI job

**Test Scenarios**:
1. **Edge to Cloud**:
   - Sensor read → DB → upload → cloud ingest → DB
   - Verify trace ID throughout
2. **Authentication**:
   - Signed request from edge → cloud verification
3. **Offline Resilience**:
   - Simulate network outage → verify queue grows → restore → verify upload
4. **Alert Triggering**:
   - Inject high CO₂ reading → verify alert created
5. **Export**:
   - Trigger QuickFAT export → verify files and checksums

**Dependencies**:
- All agents (final integration)

**Completion Criteria**:
- All critical paths tested end-to-end
- Tests run in CI
- 100% pass rate on clean setup
- README with test execution instructions

**Estimated Complexity**: High (6-7 hours)

---

## Parallelization Strategy

### Phase 1: Foundation (Parallel)
Execute concurrently:
- **Agent 1**: Schema & Contracts (no dependencies)
- **Agent 9**: Edge Configuration (minimal dependency on Agent 1)
- **Agent 5**: Edge Crypto (minimal dependency on Agent 1)

**Duration**: ~3-4 hours

---

### Phase 2: Data Layer (Parallel)
After Agent 1 completes:
- **Agent 2**: Edge Database
- **Agent 10**: Cloud Database

**Duration**: ~4-5 hours

---

### Phase 3: Edge Services (Parallel)
After Agent 2, Agent 5, Agent 9 complete:
- **Agent 3**: Sensor Drivers (depends on Agent 1)
- **Agent 8**: Export to QuickFAT (depends on Agent 2)

**Duration**: ~6-8 hours

---

### Phase 4: Core Services (Parallel)
After Agent 3 completes:
- **Agent 4**: Edge Sensor Poller (depends on Agent 2, 3)
- **Agent 6**: Edge Uploader (depends on Agent 2, 5)
- **Agent 7**: Edge API (depends on Agent 2, 3)
- **Agent 11**: Cloud Ingest API (depends on Agent 10, 5)
- **Agent 12**: Cloud Device Registration (depends on Agent 10)
- **Agent 13**: Cloud Readings Query (depends on Agent 10)

**Duration**: ~6-7 hours

---

### Phase 5: UI Layer (Parallel)
After Agent 13 completes:
- **Agent 14**: Cloud UI Components (depends on Agent 1)
- **Agent 16**: Cloud Alerts (depends on Agent 10, 13)

**Duration**: ~7-8 hours

---

### Phase 6: UI Pages (Sequential)
After Agent 14 completes:
- **Agent 15**: Cloud Dashboard Pages (depends on Agent 13, 14)

**Duration**: ~7-8 hours

---

### Phase 7: Cross-Cutting (Parallel)
Can start early and integrate throughout:
- **Agent 17**: Observability (integrates with all agents)

**Duration**: ~4-5 hours (ongoing)

---

### Phase 8: Finalization (Sequential)
After all implementation agents complete:
- **Agent 18**: CI/CD (depends on all)
- **Agent 19**: Documentation (depends on all)
- **Agent 20**: Integration Testing (depends on all)

**Duration**: ~10-12 hours

---

## Total Estimated Effort

- **Sequential**: ~80-100 hours (one person)
- **Parallelized** (4-5 agents): ~30-35 hours (wall-clock time)
- **Parallelized** (10+ agents): ~15-20 hours (wall-clock time)

---

## Communication & Integration

### Schema Versioning
- Agent 1 publishes schema version (e.g., `1.0.0`)
- All agents reference same version
- Breaking changes require coordination

### API Contracts
- Edge API: OpenAPI spec generated from FastAPI
- Cloud API: OpenAPI spec generated from Next.js (or manually maintained)
- Shared in `shared/openapi/`

### Testing Interfaces
- Each agent provides unit tests for their module
- Integration points tested by downstream agents
- Agent 20 provides end-to-end validation

### Merge Strategy
- Each agent works on feature branch: `agent/<number>-<name>`
- PRs require:
  - Passing CI (lint + tests)
  - Code review (if multiple humans)
  - Documentation updated
- Merge to `main` when complete

---

## Quality Gates (Checklist per Agent)

Before marking agent work as complete:

- [ ] Code passes linting (ruff/mypy for Python, eslint/prettier for TS)
- [ ] All tests pass (unit + integration)
- [ ] Test coverage meets target (typically 80-90%)
- [ ] README.md in module directory with usage examples
- [ ] Type hints (Python) / strict types (TypeScript)
- [ ] Structured logging with correlation IDs (where applicable)
- [ ] Error handling (no bare `except:`, proper error types)
- [ ] Security review (no hardcoded secrets, input validation)
- [ ] Performance meets targets (documented in requirements)
- [ ] Observability (metrics/logs for key operations)

---

## Decision Log

Document major decisions here as agents encounter them:

### Decision 1: ORM Choice (Cloud)
- **Options**: Prisma vs Drizzle
- **Decision**: Prisma (better TypeScript support, mature ecosystem)
- **Rationale**: Vercel-recommended, excellent DX, migrations built-in
- **Date**: TBD
- **Agent**: Agent 10

### Decision 2: Component Library (Cloud)
- **Options**: shadcn/ui vs Material-UI vs Chakra UI
- **Decision**: shadcn/ui
- **Rationale**: Modern, customizable, no runtime overhead, Tailwind-native
- **Date**: TBD
- **Agent**: Agent 14

### Decision 3: NMEA Parser (Edge)
- **Options**: pynmea2 vs custom parser
- **Decision**: pynmea2
- **Rationale**: Battle-tested, handles edge cases, actively maintained
- **Date**: TBD
- **Agent**: Agent 3

### Decision 4: Config Format (Edge)
- **Options**: YAML vs TOML vs JSON
- **Decision**: YAML
- **Rationale**: Human-friendly, comments supported, Pydantic integration
- **Date**: TBD
- **Agent**: Agent 9

### Decision 5: Local UI (Edge)
- **Options**: FastAPI templates vs Next.js on Pi vs lightweight HTML/JS
- **Decision**: Lightweight HTML/JS served by FastAPI
- **Rationale**: Minimal resources on Pi, no Node.js dependency edge-side
- **Date**: TBD
- **Agent**: Agent 7

---

## Troubleshooting Multi-Agent Collaboration

### Issue: Schema Mismatch
**Symptom**: Edge generates data that cloud rejects
**Resolution**: Agent 1 must version schemas and publish before implementation
**Prevention**: Pin schema version in all imports

### Issue: Circular Dependencies
**Symptom**: Agent X needs Agent Y, but Y needs X
**Resolution**: Extract shared interface to Agent 1 or create new shared module
**Prevention**: Clear dependency graph (see phase diagram)

### Issue: Integration Failures
**Symptom**: Unit tests pass but integration fails
**Resolution**: Agent 20 runs full E2E tests to catch integration issues
**Prevention**: Contract testing (each agent tests their interface contract)

### Issue: Performance Regressions
**Symptom**: System slows down as components integrate
**Resolution**: Each agent must meet performance targets in isolation
**Prevention**: Load testing at integration points (Agent 20)

---

## Handoff Checklist (Agent → Agent)

When Agent X completes and hands off to Agent Y:

1. [ ] All code merged to main (or feature branch)
2. [ ] README.md updated with usage examples
3. [ ] Tests passing in CI
4. [ ] API contracts documented (OpenAPI or equivalents)
5. [ ] Environment variables / config documented
6. [ ] Known issues logged (if any)
7. [ ] Performance benchmarks documented (if applicable)
8. [ ] Slack/Discord notification to Agent Y with summary

---

## Success Metrics (Overall Project)

Project is successful when:

1. **Functionality**: All 20 agents complete their deliverables
2. **Integration**: Agent 20's E2E tests pass at 100%
3. **Performance**: Meets all performance targets (documented in CLAUDE.MD)
4. **Quality**: 80%+ test coverage across codebase
5. **Documentation**: New developer can deploy in <2 hours following README
6. **Resilience**: System runs 7+ days without manual intervention (field test)
7. **Security**: Passes security review (no critical vulnerabilities)

---

## Appendix: Quick Reference

### Agent → Phase Mapping
| Agent | Phase | Can Start After |
|-------|-------|-----------------|
| 1     | 1     | Immediately |
| 2     | 2     | Agent 1 |
| 3     | 3     | Agent 1 |
| 4     | 4     | Agent 2, 3 |
| 5     | 1     | Agent 1 |
| 6     | 4     | Agent 2, 5 |
| 7     | 4     | Agent 2, 3 |
| 8     | 3     | Agent 2 |
| 9     | 1     | Agent 1 |
| 10    | 2     | Agent 1 |
| 11    | 4     | Agent 10, 5 |
| 12    | 4     | Agent 10 |
| 13    | 4     | Agent 10 |
| 14    | 5     | Agent 1 |
| 15    | 6     | Agent 13, 14 |
| 16    | 5     | Agent 10, 13 |
| 17    | 7     | Ongoing |
| 18    | 8     | All |
| 19    | 8     | All |
| 20    | 8     | All |

### Agent → Estimated Hours
| Agent | Hours |
|-------|-------|
| 1     | 2-3   |
| 2     | 4-5   |
| 3     | 6-8   |
| 4     | 5-6   |
| 5     | 3-4   |
| 6     | 6-7   |
| 7     | 6-7   |
| 8     | 3-4   |
| 9     | 3-4   |
| 10    | 4-5   |
| 11    | 6-7   |
| 12    | 4-5   |
| 13    | 3-4   |
| 14    | 7-8   |
| 15    | 7-8   |
| 16    | 5-6   |
| 17    | 4-5   |
| 18    | 4-5   |
| 19    | 5-6   |
| 20    | 6-7   |
| **Total** | **96-114** |

---

## Contact

For questions about multi-agent coordination:
- Review CLAUDE.MD for technical specifications
- Check decision log above for past decisions
- Create GitHub issue with `[multi-agent]` tag for new coordination questions
