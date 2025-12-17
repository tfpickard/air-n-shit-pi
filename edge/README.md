## Edge Sensor System

Production-ready sensor acquisition system for Raspberry Pi 4.

### Features

- **Multi-sensor support**: SCD40 (CO₂), SGP40 (VOC), presence, GPS
- **Reliable data persistence**: SQLite with WAL mode
- **Store-and-forward**: Offline-capable cloud sync with retry logic
- **Local API**: FastAPI REST endpoints for monitoring and configuration
- **Health monitoring**: Per-sensor health tracking and system metrics
- **Secure**: Ed25519 signed requests to cloud
- **Observable**: Structured JSON logs, Prometheus metrics

### Quick Start

#### 1. Install Dependencies

```bash
cd edge
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

#### 2. Initialize Database

```bash
# Run migrations
alembic upgrade head
```

#### 3. Configure

```bash
# Copy example config
cp config/example.yaml config/config.yaml

# Edit with your settings
nano config/config.yaml
```

#### 4. Provision Device

```bash
# Generate device ID and keypair
python scripts/provision.py

# This creates:
# - /var/lib/edge-sensors/device_id
# - /var/lib/edge-sensors/device_key.pem (private)
# - /var/lib/edge-sensors/device_key.pub (public)
```

#### 5. Run Services

**Development (simulator mode):**

```bash
# Enable simulator in config.yaml:
# sensors:
#   simulator_mode: true

# Run sensor poller
python -m edge.services.sensor_poller

# Run API (separate terminal)
python -m edge.services.api

# Run uploader (separate terminal)
python -m edge.services.uploader
```

**Production (systemd):**

```bash
# Copy systemd units
sudo cp systemd/*.service /etc/systemd/system/

# Enable and start services
sudo systemctl enable edge-sensors edge-api edge-uploader
sudo systemctl start edge-sensors edge-api edge-uploader

# Check status
sudo systemctl status edge-sensors
sudo journalctl -u edge-sensors -f
```

### Architecture

```
┌─────────────────────────────────────────┐
│  Sensors (I2C/GPIO/USB)                 │
│  ├─ SCD40 (CO₂)                         │
│  ├─ SGP40 (VOC)                         │
│  ├─ Presence                            │
│  └─ GPS                                 │
└──────────────┬──────────────────────────┘
               │
┌──────────────▼──────────────────────────┐
│  edge-sensors Service                   │
│  ├─ Polling loops                       │
│  ├─ Health checks                       │
│  └─ Write to SQLite                     │
└──────────────┬──────────────────────────┘
               │
┌──────────────▼──────────────────────────┐
│  SQLite Database (WAL mode)             │
│  ├─ readings (time series)              │
│  ├─ gps_fixes                           │
│  ├─ device_state (health)               │
│  └─ config_history                      │
└──────────────┬──────────────────────────┘
               │
               ├──────────────────────┐
               │                      │
┌──────────────▼────────┐  ┌──────────▼──────────┐
│  edge-api Service     │  │  edge-uploader      │
│  FastAPI REST API     │  │  Cloud sync         │
│  ├─ GET /api/health   │  │  ├─ Batch readings  │
│  ├─ GET /api/latest   │  │  ├─ Retry logic     │
│  ├─ GET /api/readings │  │  └─ Sign requests   │
│  └─ POST /api/config  │  └─────────────────────┘
└───────────────────────┘           │
                                    │ HTTPS
                                    ▼
                             ┌──────────────┐
                             │  Cloud API   │
                             │  /api/ingest │
                             └──────────────┘
```

### Database Schema

See [src/edge/db/models.py](src/edge/db/models.py) for full schema.

**Key tables:**

- `readings`: Sensor data with upload tracking
- `gps_fixes`: GPS location history
- `device_state`: Device health (singleton)
- `config_history`: Configuration audit trail

**Migrations:**

```bash
# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback one version
alembic downgrade -1

# Show current version
alembic current
```

### Configuration

Configuration is loaded from `config/config.yaml` with environment variable overrides.

Example:

```yaml
device:
  id: "123e4567-e89b-12d3-a456-426614174000"
  name: "Living Room Sensor"

database:
  path: "/var/lib/edge-sensors/data.db"
  wal_mode: true

sensors:
  simulator_mode: false  # Set true for development
  scd40:
    enabled: true
    interval_seconds: 5
    timeout_seconds: 2
  sgp40:
    enabled: true
    interval_seconds: 5
  presence:
    enabled: true
    mode: polling
    interval_seconds: 1
  gps:
    enabled: true
    device_path: "/dev/ttyUSB0"

api:
  host: "0.0.0.0"
  port: 8000

uploader:
  cloud_url: "https://your-cloud.vercel.app/api/ingest"
  enabled: true
  batch_size: 100
  interval_seconds: 60

logging:
  level: INFO
  format: json
  destination: journald
```

### API Endpoints

**Health & Metrics:**

```bash
GET /api/health
GET /api/metrics  # Prometheus format
```

**Sensor Data:**

```bash
GET /api/latest                              # Latest readings (all sensors)
GET /api/readings?from=2025-12-17T00:00:00Z  # Historical query
GET /api/gps/latest                          # Latest GPS fix
GET /api/gps/track?from=...&to=...           # GPS track
```

**Configuration:**

```bash
GET  /api/config           # Current config
POST /api/config           # Update config (requires auth)
POST /api/actions/export   # Export to QuickFAT
```

**Network:**

```bash
GET /api/network  # Cellular modem status
```

Authentication: Use `Authorization: Bearer <admin_token>` header for protected endpoints.

### Testing

```bash
# Install dev dependencies
pip install -r requirements-dev.txt

# Run tests
pytest

# Run with coverage
pytest --cov=src/edge --cov-report=html

# Run specific test
pytest tests/unit/test_db.py -v

# Run integration tests
pytest tests/integration/ -v
```

### Monitoring

**Health Checks:**

```bash
# Local health check
curl http://localhost:8000/api/health

# Or use the script
./scripts/health-check.sh
```

**Logs:**

```bash
# View logs (systemd)
sudo journalctl -u edge-sensors -f

# View logs (JSON format)
sudo journalctl -u edge-sensors -o json-pretty
```

**Metrics:**

```bash
# Prometheus metrics
curl http://localhost:8000/api/metrics
```

### Backup & Export

**SQLite Backup:**

```bash
# Backup database
sqlite3 /var/lib/edge-sensors/data.db ".backup /backup/data_$(date +%Y%m%d).db"

# Or use online backup while running
sqlite3 /var/lib/edge-sensors/data.db ".backup /backup/data.db"
```

**Export to QuickFAT:**

```bash
# Via API
curl -X POST http://localhost:8000/api/actions/export \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"from": "2025-12-17T00:00:00Z", "to": "2025-12-17T23:59:59Z"}'

# Or use script
python scripts/export-to-quickfat.py --from 2025-12-17 --to 2025-12-18
```

### Troubleshooting

**Sensors not detected:**

```bash
# Check I2C devices
i2cdetect -y 1

# Expected addresses:
# 0x59 = SGP40
# 0x62 = SCD40

# Enable simulator mode for testing
# Set sensors.simulator_mode: true in config
```

**Permission errors:**

```bash
# Add user to i2c group
sudo usermod -a -G i2c,gpio $USER

# Ensure data directory exists
sudo mkdir -p /var/lib/edge-sensors
sudo chown edge:edge /var/lib/edge-sensors
sudo chmod 700 /var/lib/edge-sensors
```

**Upload failures:**

```bash
# Check uploader logs
sudo journalctl -u edge-uploader -n 100

# Check pending queue size
sqlite3 /var/lib/edge-sensors/data.db \
  "SELECT COUNT(*) FROM readings WHERE ingest_status='pending';"

# Manually retry failed
# (uploader will automatically retry with backoff)
```

### Performance

**Benchmarks (Raspberry Pi 4):**

- Sensor read: ~50-100ms per sensor
- DB write: <10ms (SQLite WAL)
- API latency: p95 <50ms
- Memory usage: ~100MB per service

**Optimization tips:**

- Use WAL mode (enabled by default)
- Batch uploads (100 readings per request)
- Adjust polling intervals based on needs
- Monitor queue size (should stay near 0 when online)

### Security

**Key Management:**

- Device private key: `/var/lib/edge-sensors/device_key.pem` (chmod 600)
- Admin token: `/var/lib/edge-sensors/admin_token` (chmod 600)
- All cloud communication over HTTPS
- Requests signed with Ed25519

**Hardening:**

- Bind API to 127.0.0.1 for local-only access
- Use firewall rules to restrict access
- Regular security updates
- Monitor logs for suspicious activity

### Development

**Simulator Mode:**

Set `sensors.simulator_mode: true` in config to use mock sensors (no hardware required).

**Adding a New Sensor:**

1. Create driver in `src/edge/sensors/new_sensor.py`
2. Implement `BaseSensor` interface
3. Add to sensor type enum in shared schemas
4. Update config schema
5. Register in sensor poller
6. Add tests

**Code Quality:**

```bash
# Format code
ruff format src/

# Lint
ruff check src/

# Type check
mypy src/
```

### Support

- **Documentation**: See `CLAUDE.MD` and `AGENTS.md` in repo root
- **Issues**: GitHub Issues
- **Logs**: Check systemd journals for errors
