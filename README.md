# Air-N-Shit-Pi

Production-ready IoT sensor monitoring system for Raspberry Pi 4 with Next.js cloud dashboard.

## Overview

A comprehensive edge + cloud system for monitoring air quality and environmental sensors:
- **Edge**: Raspberry Pi 4 with multiple I2C/GPIO/USB sensors
- **Cloud**: Next.js dashboard hosted on Vercel
- **Architecture**: Secure, resilient, observable, production-grade

## Features

### Edge (Raspberry Pi)
- **Multi-sensor support**:
  - Sensirion SCD40 (CO₂, temperature, humidity)
  - Sensirion SGP40 (VOC air quality index)
  - Human presence sensor (GPIO/I2C)
  - GPS module (NMEA over USB)
- **Reliable persistence**: SQLite with WAL mode + Alembic migrations
- **Store-and-forward**: Offline-capable cloud sync with exponential backoff
- **Local API**: FastAPI REST endpoints for monitoring and config
- **Health monitoring**: Per-sensor health tracking + system metrics
- **Secure**: Ed25519 signed requests to cloud
- **Observable**: Structured JSON logs, Prometheus metrics, health endpoints

### Cloud (Vercel)
- **Dashboard**: Device overview, historical charts, alerts
- **Multi-device**: Track multiple edge devices
- **Traceability**: End-to-end reading correlation IDs
- **Secure ingest**: Ed25519 signature verification, replay protection
- **TypeScript**: Strict typing throughout

## Quick Start

### Prerequisites

**Edge (Raspberry Pi 4):**
- Ubuntu Server 25.04 LTS
- Python 3.10+
- I2C/GPIO enabled
- Sensors connected (or use simulator mode)

**Cloud:**
- Node.js 18+
- pnpm
- Vercel account (for deployment)

### 1. Clone Repository

```bash
git clone https://github.com/tfpickard/air-n-shit-pi.git
cd air-n-shit-pi
```

### 2. Setup Edge

```bash
# Install just task runner
curl --proto '=https' --tlsv1.2 -sSf https://just.systems/install.sh | bash -s -- --to ~/bin

# Install dependencies
just edge-install

# Copy and edit configuration
cp edge/config/example.yaml edge/config/config.yaml
nano edge/config/config.yaml
# Set simulator_mode: true for development without hardware

# Run database migrations
just edge-migrate

# Generate device keys
just edge-provision

# Run sensor poller (simulator mode)
just edge-run-poller
```

### 3. Setup Cloud

```bash
# Install dependencies
just cloud-install

# Setup environment
cp cloud/.env.example cloud/.env.local
nano cloud/.env.local
# Add DATABASE_URL and other secrets

# Run migrations
just cloud-migrate

# Start dev server
just cloud-dev
```

### 4. Deploy

**Edge (Production):**
```bash
# Copy systemd units
sudo cp edge/systemd/*.service /etc/systemd/system/

# Enable services
sudo systemctl enable edge-sensors edge-api edge-uploader
sudo systemctl start edge-sensors edge-api edge-uploader

# Check status
sudo systemctl status edge-sensors
```

**Cloud:**
```bash
# Deploy to Vercel
just cloud-deploy
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     RASPBERRY PI 4 (Edge)                   │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Hardware Layer                                         │ │
│  │  • SCD40 (CO₂, Temp, Humidity) ─────┐                  │ │
│  │  • SGP40 (VOC/IAQ)          ────────┤─── I2C Bus       │ │
│  │  • Presence Sensor          ────────┤                  │ │
│  │  • GPS Module (USB/Serial NMEA)                        │ │
│  │  • Cellular Modem (USB/Network)                        │ │
│  └────────────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Edge Services (Python 3.10+/systemd)                  │ │
│  │                                                         │ │
│  │  [edge-sensors] ──────┬──> SQLite WAL DB               │ │
│  │    Polling loops      │      • readings                │ │
│  │    Health checks      │      • gps_fixes               │ │
│  │                       │      • device_state            │ │
│  │  [edge-api]           │      • config_history          │ │
│  │    FastAPI/Uvicorn    │                                │ │
│  │    REST API           │                                │ │
│  │                       │                                │ │
│  │  [edge-uploader] ─────┘                                │ │
│  │    Store-and-forward                                   │ │
│  │    Signed requests                                     │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────┬───────────────────────────────────────┘
                      │ HTTPS + Ed25519 signatures
                      ↓
┌─────────────────────────────────────────────────────────────┐
│                  VERCEL (Cloud)                             │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Next.js App Router (TypeScript)                       │ │
│  │  • POST /api/ingest (device data)                      │ │
│  │  • GET  /api/devices (list)                            │ │
│  │  • GET  /api/readings (historical query)               │ │
│  │  • Dashboard pages with charts                         │ │
│  └────────────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Vercel Postgres                                       │ │
│  │  • devices, readings, alerts                           │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

## Project Structure

```
air-n-shit-pi/
├── shared/              # Shared schemas & types
│   ├── schemas/         # JSON Schema definitions
│   ├── types/           # TypeScript types
│   ├── python/          # Pydantic models
│   └── constants/       # Shared constants
│
├── edge/                # Raspberry Pi (Python)
│   ├── src/edge/
│   │   ├── db/          # SQLAlchemy models, repositories
│   │   ├── sensors/     # Sensor drivers + simulators
│   │   ├── services/    # Poller, API, uploader
│   │   ├── crypto/      # Ed25519 signing
│   │   └── utils/       # Logging, correlation IDs
│   ├── alembic/         # Database migrations
│   ├── tests/           # pytest tests
│   ├── config/          # Configuration files
│   └── systemd/         # systemd service units
│
├── cloud/               # Next.js (Vercel)
│   ├── src/
│   │   ├── app/         # App Router pages & API routes
│   │   ├── components/  # React components
│   │   └── lib/         # Database, auth, utils
│   ├── prisma/          # Database schema & migrations
│   └── tests/           # Vitest tests
│
├── CLAUDE.MD            # Full project specification
├── AGENTS.MD            # Multi-agent collaboration guide
├── justfile             # Task runner
└── README.md            # This file
```

## Documentation

- **[CLAUDE.MD](CLAUDE.MD)**: Complete technical specification
- **[AGENTS.MD](AGENTS.MD)**: Multi-agent development guide with 20 specialized agent roles
- **[edge/README.md](edge/README.md)**: Edge setup and deployment
- **[cloud/README.md](cloud/README.md)**: Cloud deployment guide

## Development

### With Simulator (No Hardware Required)

```bash
# Edit config
nano edge/config/config.yaml
# Set: sensors.simulator_mode: true

# Run edge services
just edge-run-poller
just edge-run-api

# Run cloud
just cloud-dev
```

### With Real Hardware

See [edge/README.md](edge/README.md) for:
- Sensor wiring diagrams
- I2C configuration
- GPIO setup
- Permission requirements

### Task Runner (just)

```bash
just --list              # Show all available tasks
just install             # Install all dependencies
just lint                # Lint all code
just test                # Run all tests
just edge-run-poller     # Run sensor poller
just cloud-dev           # Run cloud dev server
```

## Testing

```bash
# Edge
just edge-test           # Run pytest
just edge-test-cov       # Run with coverage

# Cloud
just cloud-test          # Run Vitest

# All
just test               # Run all tests
```

## Monitoring

### Health Checks

```bash
# Edge
curl http://localhost:8000/api/health

# Cloud
curl https://your-app.vercel.app/api/health
```

### Logs

```bash
# Edge (systemd)
sudo journalctl -u edge-sensors -f

# Edge (JSON format)
sudo journalctl -u edge-sensors -o json-pretty
```

### Metrics

```bash
# Prometheus metrics
curl http://localhost:8000/api/metrics
```

## Security

- **Edge → Cloud**: Ed25519 signed requests
- **Replay Protection**: Timestamp window + nonce tracking
- **Secrets**: Private keys stored with chmod 600
- **TLS**: All HTTP traffic over HTTPS
- **Rate Limiting**: Per-device limits on cloud ingest

See [CLAUDE.MD](CLAUDE.MD) for full security model.

## Contributing

This project follows production-grade standards:
- 80%+ test coverage required
- Type hints (Python) / strict types (TypeScript)
- Structured logging with correlation IDs
- Error handling (no bare except)
- Security review for PRs

### Code Quality

```bash
# Python
just edge-lint           # ruff
just edge-typecheck      # mypy --strict

# TypeScript
just cloud-lint          # eslint + prettier
```

## License

MIT License - see [LICENSE](LICENSE)

## Support

- **Documentation**: See CLAUDE.MD and AGENTS.MD
- **Issues**: [GitHub Issues](https://github.com/tfpickard/air-n-shit-pi/issues)
- **Logs**: Check systemd journals for errors

## Roadmap

**Current (v1.0.0):**
- Single device deployment
- Core sensor support
- Basic alerting
- Manual device registration

**Future:**
- Fleet management (multiple devices)
- Advanced analytics (anomaly detection)
- OTA firmware updates
- Mobile app
- Webhook integrations
- ML-based smart thresholds

## Acknowledgments

Built with:
- FastAPI, SQLAlchemy, Pydantic (Python)
- Next.js, Prisma, Zod (TypeScript)
- Sensirion sensors (SCD40, SGP40)
- pynmea2 (GPS parsing)
- Alembic (migrations)
- Vercel (hosting)

---

**Status**: Production-ready foundation (Agents 1-4 complete)
**Version**: 1.0.0
**Last Updated**: 2025-12-17
