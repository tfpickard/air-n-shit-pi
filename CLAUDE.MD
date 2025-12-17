# Air Quality & IoT Monitoring System - Project Specification

## Project Overview

A production-ready, secure IoT monitoring system running on Raspberry Pi 4 (edge) with a Next.js dashboard (cloud on Vercel). This is **NOT** a proof-of-concept. All code must be production-quality with proper error handling, security, testing, and observability.

**Project Name**: air-n-shit-pi
**Architecture**: Distributed edge + cloud monorepo
**Quality Standard**: Staff-level engineering with no placeholders or TODOs for core features

---

## System Architecture (ASCII)

```
┌─────────────────────────────────────────────────────────────┐
│                     RASPBERRY PI 4 (Edge)                   │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Hardware Layer                                         │ │
│  │  • SCD40 (CO₂, Temp, Humidity) ─────┐                  │ │
│  │  • SGP40 (VOC/IAQ)          ────────┤─── I2C Bus       │ │
│  │  • Presence Sensor          ────────┤                  │ │
│  │  • SparkFun QuickFAT (Storage) ─────┘                  │ │
│  │  • GPS Module (USB/Serial NMEA)                        │ │
│  │  • Cellular Modem (USB/Network)                        │ │
│  └────────────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Edge Services (Python 3.14/systemd)                   │ │
│  │                                                         │ │
│  │  [edge-sensors] ──────┬──> SQLite WAL DB               │ │
│  │    Polling loops      │      • readings                │ │
│  │    Driver abstraction │      • gps_fixes               │ │
│  │    Health checks      │      • device_state            │ │
│  │                       │      • config                  │ │
│  │  [edge-api]           │      • queue/backlog           │ │
│  │    FastAPI/Uvicorn    │                                │ │
│  │    Local REST API     │                                │ │
│  │    Health/Metrics     │                                │ │
│  │    Local UI           │                                │ │
│  │                       │                                │ │
│  │  [edge-uploader] ─────┘                                │ │
│  │    Store-and-forward queue                             │ │
│  │    Encrypted/signed requests                           │ │
│  │    Retry w/ backoff, dedupe                            │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────┬───────────────────────────────────────┘
                      │ HTTPS (TLS)
                      │ Signed requests (Ed25519)
                      │ Cellular or WiFi uplink
                      ↓
┌─────────────────────────────────────────────────────────────┐
│                  VERCEL (Cloud)                             │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Next.js App Router (TypeScript)                       │ │
│  │                                                         │ │
│  │  [API Routes]                                          │ │
│  │    POST /api/ingest      (device data ingestion)       │ │
│  │    POST /api/devices/register                          │ │
│  │    GET  /api/devices     (list all devices)            │ │
│  │    GET  /api/devices/:id (device detail)               │ │
│  │    GET  /api/readings    (query historical data)       │ │
│  │                                                         │ │
│  │  [Dashboard Pages]                                     │ │
│  │    /                     (devices overview)            │ │
│  │    /devices/[id]         (device detail + charts)      │ │
│  │    /devices/[id]/trace   (traceability view)           │ │
│  │    /alerts               (threshold alerts)            │ │
│  └────────────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Vercel Postgres (or compatible)                       │ │
│  │    • devices                                           │ │
│  │    • device_keys (public keys for auth)                │ │
│  │    • readings (cloud replica for multi-device)         │ │
│  │    • alerts                                            │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

---

## Hardware Configuration (Edge Device)

### Platform
- **Device**: Raspberry Pi 4 (4GB+ recommended)
- **OS**: Ubuntu Server 25.04 LTS
- **Python**: 3.14 (or latest stable 3.x with forward compatibility)
- **Runtime**: systemd services
- **Containerization**: Docker optional (systemd preferred for direct hardware access)

### Connected Sensors & Peripherals

#### I2C Bus Devices
1. **Sensirion SCD40** - CO₂ Sensor
   - Measures: CO₂ (ppm), Temperature (°C), Humidity (%)
   - Address: 0x62 (default)
   - Polling: Every 5s
   - Accuracy: ±(40 ppm + 5%)

2. **Sensirion SGP40** - VOC Sensor
   - Measures: Raw VOC signal → VOC Index (0-500)
   - Address: 0x59 (default)
   - Polling: Every 5s (1s for algorithm training)
   - Derived: IAQ (Indoor Air Quality) index

3. **Human Presence Sensor**
   - Type: GPIO digital OR I2C-based
   - Implementation: Abstract driver interface + concrete implementations
   - Fallback: Simulator mode for development

4. **SparkFun QuickFAT**
   - Purpose: Removable storage for data export
   - Format: FAT32 mounted filesystem
   - Use case: Manual data extraction, field diagnostics
   - Export formats: CSV, JSONL with checksums

#### USB Peripherals
1. **GPS Module**
   - Protocol: NMEA 0183 over serial (USB CDC)
   - Parser: Robust NMEA library (pynmea2 or equivalent)
   - Data: Latitude, longitude, altitude, speed, timestamp, fix quality
   - Storage: Latest fix + historical track

2. **Cellular Modem**
   - Purpose: Primary cloud uplink (fallback to WiFi)
   - Management: ModemManager or AT commands
   - Metrics: Signal strength, carrier, data usage (optional)
   - Failover: Automatic switch to WiFi if available

---

## Repository Structure

```
air-n-shit-pi/
├── README.md                          # Setup and deployment guide
├── CLAUDE.MD                          # This file (full specification)
├── AGENTS.MD                          # Multi-agent collaboration guide
├── LICENSE                            # MIT or Apache 2.0
├── .gitignore
├── justfile                           # Task runner (or Makefile)
├── .github/
│   └── workflows/
│       ├── edge-ci.yml                # Python lint/test
│       └── cloud-ci.yml               # Node lint/test/build
│
├── shared/                            # Shared schemas and types
│   ├── schemas/
│   │   ├── reading.schema.json        # JSON Schema for sensor readings
│   │   ├── device.schema.json
│   │   └── config.schema.json
│   ├── types/
│   │   ├── reading.ts                 # TypeScript types
│   │   └── device.ts
│   └── python/
│       └── models.py                  # Pydantic models
│
├── edge/                              # Raspberry Pi Python services
│   ├── README.md                      # Edge-specific setup
│   ├── pyproject.toml                 # Poetry or pip-tools
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── alembic.ini                    # Database migrations
│   ├── alembic/
│   │   └── versions/
│   ├── systemd/                       # Service unit files
│   │   ├── edge-sensors.service
│   │   ├── edge-api.service
│   │   └── edge-uploader.service
│   ├── config/
│   │   ├── default.yaml               # Default configuration
│   │   └── example.yaml               # Example with comments
│   ├── scripts/
│   │   ├── provision.py               # Device provisioning script
│   │   ├── generate-keys.py           # Keypair generation
│   │   ├── export-to-quickfat.py      # Manual export tool
│   │   └── health-check.sh
│   ├── src/
│   │   └── edge/
│   │       ├── __init__.py
│   │       ├── main.py                # Entry point dispatcher
│   │       ├── config.py              # Config loading and validation
│   │       ├── db/
│   │       │   ├── __init__.py
│   │       │   ├── models.py          # SQLAlchemy models
│   │       │   ├── connection.py      # DB connection pool
│   │       │   └── migrations.py      # Migration helpers
│   │       ├── sensors/
│   │       │   ├── __init__.py
│   │       │   ├── base.py            # Abstract sensor interface
│   │       │   ├── scd40.py           # CO₂ sensor driver
│   │       │   ├── sgp40.py           # VOC sensor driver
│   │       │   ├── presence.py        # Presence sensor driver
│   │       │   ├── gps.py             # GPS NMEA parser
│   │       │   ├── cellular.py        # Cellular metrics
│   │       │   └── simulator.py       # Simulator for development
│   │       ├── services/
│   │       │   ├── __init__.py
│   │       │   ├── sensor_poller.py   # Main polling loop
│   │       │   ├── api.py             # FastAPI application
│   │       │   └── uploader.py        # Cloud upload service
│   │       ├── crypto/
│   │       │   ├── __init__.py
│   │       │   ├── signing.py         # Ed25519 request signing
│   │       │   └── keys.py            # Key management
│   │       ├── export/
│   │       │   ├── __init__.py
│   │       │   ├── quickfat.py        # Export to removable storage
│   │       │   └── formats.py         # CSV/JSONL formatters
│   │       └── utils/
│   │           ├── __init__.py
│   │           ├── logging.py         # Structured JSON logging
│   │           ├── health.py          # Health check logic
│   │           └── metrics.py         # Prometheus metrics
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── fixtures/
│
└── cloud/                             # Next.js Vercel app
    ├── README.md                      # Cloud deployment guide
    ├── package.json
    ├── pnpm-lock.yaml
    ├── tsconfig.json
    ├── next.config.js
    ├── .env.example
    ├── prisma/                        # or drizzle/
    │   ├── schema.prisma
    │   └── migrations/
    ├── src/
    │   ├── app/                       # Next.js App Router
    │   │   ├── layout.tsx
    │   │   ├── page.tsx               # Devices overview
    │   │   ├── devices/
    │   │   │   ├── page.tsx           # Device list
    │   │   │   └── [id]/
    │   │   │       ├── page.tsx       # Device detail
    │   │   │       └── trace/
    │   │   │           └── page.tsx   # Traceability view
    │   │   ├── alerts/
    │   │   │   └── page.tsx
    │   │   └── api/
    │   │       ├── ingest/
    │   │       │   └── route.ts       # POST device data
    │   │       ├── devices/
    │   │       │   ├── route.ts       # GET list, POST register
    │   │       │   └── [id]/
    │   │       │       └── route.ts   # GET device detail
    │   │       └── readings/
    │   │           └── route.ts       # GET historical query
    │   ├── components/
    │   │   ├── ui/                    # shadcn/ui or similar
    │   │   ├── charts/                # Recharts wrappers
    │   │   ├── DeviceCard.tsx
    │   │   ├── SensorChart.tsx
    │   │   ├── PresenceTimeline.tsx
    │   │   └── GpsMap.tsx
    │   ├── lib/
    │   │   ├── db.ts                  # Database client
    │   │   ├── auth.ts                # Request signature verification
    │   │   ├── validation.ts          # Zod schemas
    │   │   └── utils.ts
    │   └── types/
    │       ├── reading.ts
    │       └── device.ts
    └── tests/
        ├── unit/
        └── integration/
```

---

## Core Requirements

### 1. Data Flow & Traceability

Every sensor reading must be traceable end-to-end:
- **Correlation ID**: UUID generated at sensor read time
- **Device ID**: Unique device identifier (generated on first boot)
- **Timestamps**:
  - `edge_ts`: Monotonic timestamp when read
  - `edge_upload_ts`: When uploaded to cloud
  - `cloud_ingest_ts`: When received by cloud
- **Schema Version**: Semantic version for data format
- **Audit Trail**: Track upload attempts, retries, failures

### 2. Sensor Acquisition (Edge)

**Service**: `edge-sensors`

- Continuous polling loops per sensor type
- Per-sensor timeouts and error handling
- Jitter tolerance (don't fail on occasional missed reads)
- Health checks (mark sensor as degraded/failed)
- Write to local SQLite database
- Update in-memory cache for API `/latest` endpoint
- Emit structured logs (JSON) with correlation IDs

**Polling Schedule**:
```yaml
scd40:
  interval: 5s
  timeout: 2s
  retry_on_error: true
  max_consecutive_failures: 10

sgp40:
  interval: 5s
  warmup_interval: 1s
  warmup_duration: 60s
  timeout: 2s

presence:
  mode: event_driven  # or polling
  debounce: 500ms

gps:
  interval: 1s
  required_fix_quality: 1  # 1=GPS fix, 2=DGPS

cellular:
  interval: 30s  # Signal metrics
```

### 3. Local Database (Edge)

**Engine**: SQLite with WAL mode (write-ahead logging)
**Location**: `/var/lib/edge-sensors/data.db`
**Migrations**: Alembic

**Tables**:

```sql
-- Core readings table
CREATE TABLE readings (
    id TEXT PRIMARY KEY,  -- UUID
    device_id TEXT NOT NULL,
    ts TEXT NOT NULL,  -- ISO 8601 UTC
    ts_epoch INTEGER NOT NULL,  -- Unix epoch
    sensor_type TEXT NOT NULL,  -- 'scd40', 'sgp40', 'presence'
    values TEXT NOT NULL,  -- JSON object
    schema_version TEXT NOT NULL,  -- e.g. '1.0.0'
    ingest_status TEXT NOT NULL,  -- 'pending', 'sent', 'failed'
    attempt_count INTEGER DEFAULT 0,
    last_attempt_at TEXT,
    created_at TEXT NOT NULL,
    INDEX idx_device_ts (device_id, ts_epoch),
    INDEX idx_ingest_status (ingest_status)
);

-- GPS fixes
CREATE TABLE gps_fixes (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    ts_epoch INTEGER NOT NULL,
    latitude REAL,
    longitude REAL,
    altitude REAL,
    speed REAL,
    fix_quality INTEGER,
    satellites INTEGER,
    hdop REAL,
    created_at TEXT NOT NULL,
    INDEX idx_device_ts (device_id, ts_epoch)
);

-- Device state
CREATE TABLE device_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),  -- Singleton
    device_id TEXT NOT NULL,
    last_boot_at TEXT NOT NULL,
    software_version TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    health_status TEXT NOT NULL,  -- 'healthy', 'degraded', 'critical'
    health_details TEXT  -- JSON
);

-- Configuration audit
CREATE TABLE config_history (
    id TEXT PRIMARY KEY,
    version INTEGER NOT NULL,
    config TEXT NOT NULL,  -- JSON
    applied_at TEXT NOT NULL,
    applied_by TEXT  -- 'system', 'api', 'manual'
);
```

### 4. Local API (Edge)

**Service**: `edge-api`
**Framework**: FastAPI with Uvicorn
**Port**: 8000 (configurable)
**Bind**: 0.0.0.0 or 127.0.0.1 (configurable for security)

**Endpoints**:

```
GET  /api/health
GET  /api/metrics          # Prometheus text format or JSON
GET  /api/latest           # Latest sensor readings from cache
GET  /api/readings         # Query historical: ?from=...&to=...&sensor=...
GET  /api/gps/latest       # Latest GPS fix
GET  /api/gps/track        # GPS track: ?from=...&to=...
GET  /api/network          # Cellular/network status
GET  /api/config           # Current config
POST /api/config           # Update config (authenticated)
POST /api/actions/export   # Export to QuickFAT
GET  /api/trace/:id        # Trace a specific reading
```

**Authentication**:
- Local admin token (generated on first boot)
- Stored in `/var/lib/edge-sensors/admin_token`
- Passed as `Authorization: Bearer <token>`

### 5. Cloud Uploader (Edge)

**Service**: `edge-uploader`

- Runs as background daemon
- Queries DB for records with `ingest_status = 'pending'` OR `ingest_status = 'failed'` with backoff
- Batches readings (e.g., 100 per request)
- Signs each request with device private key (Ed25519)
- Uploads to `POST /api/ingest` on cloud
- Updates `ingest_status` to `'sent'` on success
- Implements exponential backoff on failure
- Supports bandwidth throttling (configurable max upload rate)
- Handles offline operation (queue grows within disk limits)

**Request Signing**:
```json
{
  "device_id": "...",
  "timestamp": "2025-12-17T10:30:00Z",
  "nonce": "random-uuid",
  "body_hash": "sha256-hex-of-body",
  "signature": "ed25519-signature",
  "readings": [...]
}
```

**Retry Logic**:
- Initial delay: 5s
- Max delay: 300s (5 minutes)
- Jitter: ±20%
- Max attempts: 10 (then mark as 'failed' for manual review)

### 6. Cloud Ingest API

**Endpoint**: `POST /api/ingest`
**Framework**: Next.js API Route

**Responsibilities**:
1. Verify request signature:
   - Lookup device public key from DB
   - Verify Ed25519 signature
   - Check timestamp is within 5-minute window (replay protection)
   - Check nonce hasn't been seen before (store in Redis or DB)
2. Validate schema:
   - Check `schema_version`
   - Validate against JSON Schema
3. Rate limit:
   - Per-device rate limit (e.g., 100 req/min)
4. Write to cloud database:
   - Insert readings with `cloud_ingest_ts`
5. Return idempotent acknowledgement:
   - Return list of successfully ingested reading IDs
   - Client can retry with same IDs safely

**Response**:
```json
{
  "status": "success",
  "ingested_count": 100,
  "ingested_ids": ["uuid1", "uuid2", ...],
  "rejected": []
}
```

### 7. Cloud Dashboard

**Framework**: Next.js 14+ App Router
**Styling**: Tailwind CSS + shadcn/ui
**Charts**: Recharts
**Maps**: Leaflet or Mapbox GL JS (lightweight)

**Pages**:

1. **Home `/`**: Devices overview
   - List of all registered devices
   - Live status indicators (online/offline/degraded)
   - Last seen timestamp
   - Quick metrics (latest CO₂, VOC, etc.)

2. **Device Detail `/devices/[id]`**:
   - Latest sensor readings (auto-refresh every 10s)
   - Historical charts (last 24h, 7d, 30d):
     - CO₂ (ppm) line chart
     - VOC Index line chart
     - Temperature/Humidity dual-axis
   - Presence timeline (event log)
   - GPS map (latest position + track option)
   - Connectivity state (cellular signal, last upload)
   - Health status

3. **Traceability View `/devices/[id]/trace/:readingId`**:
   - Show full lifecycle of a reading:
     - Edge timestamp
     - Edge upload attempts (count, timestamps)
     - Cloud ingest timestamp
     - Schema version
     - Raw values
     - Device ID
     - Correlation ID

4. **Alerts `/alerts`**:
   - Configurable threshold alerts
   - Example: CO₂ > 1000 ppm for > 5 minutes
   - Alert history log

### 8. Cloud Database

**Preferred**: Vercel Postgres (or Neon, Supabase, etc.)
**Migrations**: Prisma or Drizzle ORM

**Tables**:

```sql
-- Devices
CREATE TABLE devices (
    id TEXT PRIMARY KEY,
    name TEXT,
    device_type TEXT DEFAULT 'raspberry-pi-4',
    registered_at TIMESTAMP NOT NULL,
    last_seen_at TIMESTAMP,
    health_status TEXT,
    metadata JSONB
);

-- Device public keys for auth
CREATE TABLE device_keys (
    device_id TEXT PRIMARY KEY REFERENCES devices(id),
    public_key TEXT NOT NULL,
    key_type TEXT DEFAULT 'ed25519',
    created_at TIMESTAMP NOT NULL
);

-- Readings (cloud replica)
CREATE TABLE readings (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL REFERENCES devices(id),
    edge_ts TIMESTAMP NOT NULL,
    cloud_ingest_ts TIMESTAMP NOT NULL,
    sensor_type TEXT NOT NULL,
    values JSONB NOT NULL,
    schema_version TEXT NOT NULL,
    INDEX idx_device_ts (device_id, edge_ts),
    INDEX idx_sensor_type (sensor_type)
);

-- GPS fixes (cloud replica)
CREATE TABLE gps_fixes (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL REFERENCES devices(id),
    edge_ts TIMESTAMP NOT NULL,
    cloud_ingest_ts TIMESTAMP NOT NULL,
    latitude REAL,
    longitude REAL,
    altitude REAL,
    speed REAL,
    fix_quality INTEGER,
    INDEX idx_device_ts (device_id, edge_ts)
);

-- Alerts
CREATE TABLE alerts (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL REFERENCES devices(id),
    alert_type TEXT NOT NULL,  -- 'co2_high', 'voc_high', etc.
    threshold_value REAL,
    actual_value REAL,
    triggered_at TIMESTAMP NOT NULL,
    resolved_at TIMESTAMP,
    status TEXT NOT NULL  -- 'active', 'resolved'
);

-- Request nonces (replay protection)
CREATE TABLE request_nonces (
    nonce TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    INDEX idx_timestamp (timestamp)  -- For cleanup job
);
```

### 9. Security Requirements

#### Edge Security
- **Device Provisioning**:
  - Generate unique `device_id` (UUID) on first boot
  - Generate Ed25519 keypair
  - Store private key in `/var/lib/edge-sensors/device_key.pem` (chmod 600)
  - Register device with cloud (manual approval or auto-approve with admin token)

- **Secrets Management**:
  - Admin token: Random 32-byte hex, stored in `/var/lib/edge-sensors/admin_token` (chmod 600)
  - Cloud endpoint URL and device ID in config file

- **Network**:
  - All cloud communication over HTTPS (TLS 1.3)
  - Certificate pinning optional (document tradeoffs)

#### Cloud Security
- **Authentication**:
  - Device requests: Signed with Ed25519
  - Admin dashboard: Implement NextAuth.js or similar (username/password + 2FA recommended)

- **Authorization**:
  - Device can only write its own data
  - Admin can read all devices

- **Rate Limiting**:
  - Per-device: 100 req/min
  - Per-IP: 1000 req/min

- **Replay Protection**:
  - Timestamp window: ±5 minutes
  - Nonce tracking (cleanup after 10 minutes)

### 10. Data Schemas

**Reading Schema v1.0.0** (JSON Schema):

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["id", "device_id", "ts", "sensor_type", "values", "schema_version"],
  "properties": {
    "id": { "type": "string", "format": "uuid" },
    "device_id": { "type": "string" },
    "ts": { "type": "string", "format": "date-time" },
    "ts_epoch": { "type": "integer" },
    "sensor_type": {
      "type": "string",
      "enum": ["scd40", "sgp40", "presence"]
    },
    "values": {
      "type": "object",
      "oneOf": [
        {
          "properties": {
            "co2_ppm": { "type": "number" },
            "temperature_c": { "type": "number" },
            "humidity_percent": { "type": "number" }
          },
          "required": ["co2_ppm"]
        },
        {
          "properties": {
            "voc_index": { "type": "number", "minimum": 0, "maximum": 500 },
            "iaq_index": { "type": "number", "minimum": 0, "maximum": 500 }
          },
          "required": ["voc_index"]
        },
        {
          "properties": {
            "detected": { "type": "boolean" },
            "confidence": { "type": "number", "minimum": 0, "maximum": 1 }
          },
          "required": ["detected"]
        }
      ]
    },
    "schema_version": { "type": "string", "pattern": "^\\d+\\.\\d+\\.\\d+$" }
  }
}
```

### 11. Observability

#### Logging
- **Format**: Structured JSON logs
- **Fields**: timestamp, level, service, correlation_id, message, context
- **Destination**: journald (systemd) + optional file rotation
- **Levels**: DEBUG, INFO, WARNING, ERROR, CRITICAL

Example log entry:
```json
{
  "timestamp": "2025-12-17T10:30:45.123Z",
  "level": "INFO",
  "service": "edge-sensors",
  "correlation_id": "uuid-123",
  "sensor": "scd40",
  "message": "Reading successful",
  "context": {
    "co2_ppm": 450,
    "duration_ms": 123
  }
}
```

#### Metrics
- **Format**: Prometheus text format OR JSON endpoint
- **Metrics**:
  - `sensor_readings_total{sensor_type}` (counter)
  - `sensor_read_duration_seconds{sensor_type}` (histogram)
  - `sensor_errors_total{sensor_type, error_type}` (counter)
  - `upload_attempts_total{status}` (counter)
  - `upload_duration_seconds` (histogram)
  - `db_query_duration_seconds{query_type}` (histogram)
  - `api_requests_total{endpoint, status}` (counter)

#### Health Checks
- **Edge**: `GET /api/health`
  ```json
  {
    "status": "healthy",  // healthy | degraded | critical
    "timestamp": "...",
    "sensors": {
      "scd40": { "status": "ok", "last_read": "..." },
      "sgp40": { "status": "ok", "last_read": "..." },
      "presence": { "status": "ok", "last_read": "..." }
    },
    "database": { "status": "ok" },
    "uploader": {
      "status": "ok",
      "queue_size": 0,
      "last_upload": "..."
    }
  }
  ```

- **Cloud**: `GET /api/health`
  ```json
  {
    "status": "ok",
    "database": "ok",
    "timestamp": "..."
  }
  ```

### 12. Operational Requirements

#### systemd Units

**edge-sensors.service**:
```ini
[Unit]
Description=Edge Sensor Acquisition Service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=edge
Group=edge
WorkingDirectory=/opt/edge-sensors
Environment="PYTHONUNBUFFERED=1"
ExecStart=/opt/edge-sensors/venv/bin/python -m edge.services.sensor_poller
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**edge-api.service**:
```ini
[Unit]
Description=Edge API Service
After=network-online.target edge-sensors.service
Wants=network-online.target

[Service]
Type=simple
User=edge
Group=edge
WorkingDirectory=/opt/edge-sensors
ExecStart=/opt/edge-sensors/venv/bin/uvicorn edge.services.api:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**edge-uploader.service**:
```ini
[Unit]
Description=Edge Cloud Uploader Service
After=network-online.target edge-sensors.service
Wants=network-online.target

[Service]
Type=simple
User=edge
Group=edge
WorkingDirectory=/opt/edge-sensors
ExecStart=/opt/edge-sensors/venv/bin/python -m edge.services.uploader
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

#### Backup & Export

**QuickFAT Export**:
- Trigger: Manual via API endpoint or scheduled cron
- Format: CSV + JSONL + metadata JSON
- Includes: Readings, GPS track, device state, checksums (SHA256)
- Directory structure:
  ```
  /media/quickfat/
    export_2025-12-17_103045/
      readings.csv
      readings.jsonl
      gps_track.jsonl
      metadata.json
      checksums.sha256
  ```

**SQLite Backup**:
- Use `.backup` command or `sqlite3-backup` tool
- Store in `/var/backups/edge-sensors/`
- Rotate: Keep 7 daily, 4 weekly
- Encrypt with age or gpg (optional)

#### Monitoring Recommendations
- Edge health check: Poll every 60s from local monitoring (Prometheus Node Exporter + scraper)
- Cloud health check: External uptime monitor (UptimeRobot, Better Uptime)
- Alert on:
  - Edge service down > 2 minutes
  - Sensor read failures > 10 consecutive
  - Upload queue size > 10,000 records
  - Disk usage > 80%
  - Cloud ingest errors > 1% of requests

### 13. Development & Testing

#### Local Development

**Edge (Simulator Mode)**:
- Set `EDGE_SIMULATOR_MODE=true` in config
- All sensors return mock data
- No hardware required
- SQLite in local directory

**Cloud (Local)**:
- Use `pnpm dev` for Next.js dev server
- Local Postgres or SQLite for DB
- Mock device for testing

#### Test Coverage Requirements
- Unit tests: >80% coverage for core logic
- Integration tests: Key flows (sensor read → DB → upload → cloud ingest)
- E2E tests: Cloud dashboard smoke tests

**Test Frameworks**:
- Python: pytest + pytest-asyncio + pytest-cov
- TypeScript: Vitest or Jest + React Testing Library

#### CI/CD

**GitHub Actions**:
- On push/PR:
  - Lint (ruff, mypy, eslint, prettier)
  - Unit tests
  - Integration tests
  - Build edge package
  - Build Next.js (ensure no build errors)
- On release tag:
  - Deploy cloud to Vercel
  - Build edge deployment artifact (tarball or .deb)

### 14. Coding Standards

#### Python (Edge)
- **Style**: Black (line length 100) + isort
- **Linting**: ruff (replaces flake8, pylint, etc.)
- **Type Checking**: mypy --strict
- **Docstrings**: Google style
- **Logging**: Use stdlib `logging` with JSON formatter
- **Async**: Use `asyncio` where appropriate (I/O-bound tasks)

#### TypeScript (Cloud)
- **Style**: Prettier (default config)
- **Linting**: ESLint with Next.js recommended rules
- **Type Safety**: `strict: true` in tsconfig.json
- **Validation**: Zod for runtime validation
- **Naming**: camelCase for variables/functions, PascalCase for components/types

### 15. Versioning & Releases

- **Semantic Versioning**: Major.Minor.Patch
- **Edge Version**: Embedded in binary, exposed via `/api/health`
- **Cloud Version**: Embedded in build, exposed via `/api/health`
- **Schema Version**: Independent versioning for reading schemas
- **Git SHA**: Embedded in both edge and cloud builds for traceability

**Compatibility Matrix**:
- Cloud must support N-1 and N schema versions (rolling forward compatibility)
- Edge should upgrade atomically (systemd service restart)

---

## Non-Functional Requirements

### Performance
- **Edge**:
  - Sensor reads: <100ms each
  - DB writes: <10ms (SQLite WAL)
  - API latency: p95 <50ms
  - Memory usage: <200MB per service

- **Cloud**:
  - Ingest endpoint: p95 <200ms
  - Dashboard load: <2s (first contentful paint)
  - Chart rendering: <500ms for 1000 data points

### Reliability
- **Edge**:
  - Services auto-restart on crash (systemd)
  - Graceful degradation (continue with remaining sensors if one fails)
  - No data loss on power failure (SQLite WAL + fsync)

- **Cloud**:
  - Handle 100 devices x 1 req/min = 100 req/min sustained
  - 99.9% uptime SLA (Vercel provides this)

### Security
- See "Security Requirements" section above
- Additional: Regular dependency updates, vulnerability scanning (Dependabot, Snyk)

### Scalability
- **Edge**: Single device; optimize for reliability, not horizontal scale
- **Cloud**:
  - Vercel auto-scales
  - DB connection pooling
  - Consider read replicas if >1000 devices

---

## Known Limitations & Future Work

**Current Scope (MVP)**:
- Single device deployment (edge)
- Basic alerting (threshold-based)
- Manual device registration
- No OTA updates

**Future Enhancements**:
- Fleet management (multiple devices)
- Advanced analytics (anomaly detection, ML models)
- OTA firmware updates
- Mobile app
- Webhook integrations
- Advanced alerting (smart thresholds, ML-based)

---

## References

- **Sensirion SCD40**: https://sensirion.com/products/catalog/SCD40
- **Sensirion SGP40**: https://sensirion.com/products/catalog/SGP40
- **NMEA 0183**: https://www.nmea.org/nmea-0183.html
- **Ed25519 Signatures**: https://ed25519.cr.yp.to/
- **SQLite WAL**: https://www.sqlite.org/wal.html
- **Next.js App Router**: https://nextjs.org/docs/app
- **Vercel Deployment**: https://vercel.com/docs

---

## Success Criteria

This project is considered successful when:
1. Edge device runs continuously for 7+ days without manual intervention
2. Zero data loss during network outages (verified via trace IDs)
3. Dashboard displays live data with <30s latency
4. All sensors report health status accurately
5. End-to-end tests pass on CI
6. Documentation is complete and reproducible by a new developer
7. Code review by senior engineer confirms production-ready quality

---

## Contact & Support

- **GitHub Issues**: [Primary support channel]
- **Documentation**: See README.md in each subdirectory
- **Architecture Questions**: Refer to AGENTS.md for decision log
