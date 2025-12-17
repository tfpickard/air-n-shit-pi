# Shared Schemas and Types

This directory contains shared data structures used by both edge (Python) and cloud (TypeScript) components.

## Version: 1.0.0

## Structure

```
shared/
├── schemas/           # JSON Schema definitions (source of truth)
├── types/            # TypeScript type definitions
├── python/           # Python Pydantic models
└── constants/        # Shared constants and metadata
```

## Usage

### TypeScript (Cloud)

```typescript
import { Reading, GPSFix, Device } from '../shared/types';
import { SENSOR_METADATA, getMeasurementUnit } from '../shared/constants/sensor_types';

const reading: Reading = {
  id: '123e4567-e89b-12d3-a456-426614174000',
  device_id: '123e4567-e89b-12d3-a456-426614174001',
  ts: '2025-12-17T10:30:00Z',
  ts_epoch: 1734432600,
  sensor_type: 'scd40',
  values: {
    co2_ppm: 450,
    temperature_c: 22.5,
    humidity_percent: 45.0,
  },
  schema_version: '1.0.0',
};

const unit = getMeasurementUnit('scd40', 'co2_ppm'); // 'ppm'
```

### Python (Edge)

```python
from shared.python import Reading, SCD40Values, SensorType
from shared.constants.sensor_types import get_measurement_unit

reading = Reading(
    id=uuid.uuid4(),
    device_id=uuid.uuid4(),
    ts=datetime.now(timezone.utc),
    ts_epoch=int(datetime.now().timestamp()),
    sensor_type=SensorType.SCD40,
    values=SCD40Values(
        co2_ppm=450,
        temperature_c=22.5,
        humidity_percent=45.0,
    ),
    schema_version="1.0.0",
)

unit = get_measurement_unit("scd40", "co2_ppm")  # "ppm"
```

## Schema Files

### reading.schema.json
Defines the structure for sensor readings with support for:
- SCD40 (CO₂, temperature, humidity)
- SGP40 (VOC index, IAQ)
- Presence (detection, confidence, distance)

### gps.schema.json
Defines GPS fix data structure with:
- Coordinates (latitude, longitude, altitude)
- Speed and course
- Fix quality and satellite count
- HDOP (horizontal dilution of precision)

### device.schema.json
Defines device metadata:
- Device identification
- Registration and health status
- Location information
- Custom metadata

### ingest-request.schema.json
Defines authenticated upload requests:
- Ed25519 signature
- Timestamp and nonce (replay protection)
- Batch of readings and GPS fixes

### ingest-response.schema.json
Defines server responses:
- Ingestion status
- Acknowledged reading IDs
- Rejected readings with reasons

### config.schema.json
Defines edge device configuration:
- Sensor settings (intervals, timeouts)
- Database configuration
- API and uploader settings
- Logging configuration

## Validation

All schemas follow JSON Schema Draft 7 specification and include:
- Type constraints
- Format validation (UUID, date-time, patterns)
- Range constraints (min/max values)
- Required fields
- Enum values

## Versioning

Schema version follows semantic versioning (MAJOR.MINOR.PATCH):
- **MAJOR**: Breaking changes (incompatible with previous versions)
- **MINOR**: Backward-compatible additions
- **PATCH**: Backward-compatible bug fixes

Current version: **1.0.0**

## Testing

Validate schemas using JSON Schema validators:

```bash
# Python
pip install jsonschema
python -m jsonschema -i example.json schemas/reading.schema.json

# Node.js
npm install ajv ajv-cli
ajv validate -s schemas/reading.schema.json -d example.json
```

## Contributing

When updating schemas:
1. Update the JSON schema file first (source of truth)
2. Regenerate TypeScript types
3. Update Python Pydantic models
4. Update constants if needed
5. Increment schema version appropriately
6. Update this README
7. Add migration guide if breaking changes
