# Cloud Dashboard

Next.js dashboard for monitoring IoT sensor devices.

## Overview

Cloud dashboard hosted on Vercel with:
- Device management
- Real-time sensor data visualization
- Historical data queries
- Threshold alerts
- Ed25519 signature verification
- PostgreSQL database

## Quick Start

### Prerequisites

- Node.js 18+
- pnpm
- PostgreSQL database (Vercel Postgres recommended)

### Installation

```bash
# Install dependencies
pnpm install

# Setup environment
cp .env.example .env.local
nano .env.local
# Add DATABASE_URL and other secrets

# Generate Prisma client
pnpm db:generate

# Run migrations
pnpm db:migrate:deploy

# Start dev server
pnpm dev
```

Visit http://localhost:3000

## Environment Variables

Required variables in `.env.local`:

```bash
# Database
DATABASE_URL="postgresql://..."

# Optional
NEXTAUTH_URL="http://localhost:3000"
NEXTAUTH_SECRET="your-secret"
NEXT_PUBLIC_APP_NAME="Air Quality Monitor"
```

## API Routes

### Device Management

- `POST /api/devices/register` - Register new device
- `GET /api/devices` - List all devices
- `GET /api/devices/:id` - Get device detail

### Data Ingestion

- `POST /api/ingest` - Ingest sensor readings (signed)
- `GET /api/readings` - Query historical readings

### Health

- `GET /api/health` - Health check

## Database Schema

Key tables:
- `devices` - Device registry
- `device_keys` - Public keys for authentication
- `readings` - Sensor data
- `gps_fixes` - GPS locations
- `alerts` - Threshold alerts
- `request_nonces` - Replay protection

## Authentication

Device authentication uses Ed25519 signatures:

1. Device signs request with private key
2. Cloud verifies signature with public key
3. Timestamp checked (±5 minute window)
4. Nonce checked for replay protection

## Development

### Database Operations

```bash
# Generate Prisma client
pnpm db:generate

# Create migration
pnpm db:migrate

# Push schema without migration
pnpm db:push

# Open Prisma Studio
pnpm db:studio
```

### Testing

```bash
# Run tests
pnpm test

# With coverage
pnpm test:coverage

# Type check
pnpm type-check

# Lint
pnpm lint
```

### Building

```bash
# Build for production
pnpm build

# Start production server
pnpm start
```

## Deployment

### Vercel (Recommended)

1. Connect repository to Vercel
2. Set environment variables in Vercel dashboard
3. Deploy automatically on push to main

```bash
# Or deploy via CLI
vercel deploy --prod
```

### Environment Setup

1. Create Vercel Postgres database
2. Copy `DATABASE_URL` to environment variables
3. Run migrations in production:
   ```bash
   pnpm db:migrate:deploy
   ```

## Pages

- `/` - Devices overview
- `/devices/:id` - Device detail with latest readings
- `/devices/:id/trace/:readingId` - Reading traceability

## Security

- Ed25519 signature verification
- Replay protection with nonces
- Timestamp window validation
- Per-device rate limiting
- Public keys stored securely
- HTTPS required in production

## Monitoring

### Health Check

```bash
curl https://your-app.vercel.app/api/health
```

### Database

Monitor via Vercel dashboard:
- Connection pool usage
- Query performance
- Storage usage

## Troubleshooting

### Signature verification failures

1. Verify device public key is registered
2. Check clock synchronization on edge device
3. Ensure nonce hasn't been reused
4. Verify body hash matches

### Database connection issues

1. Check DATABASE_URL is correct
2. Verify connection pool isn't exhausted
3. Check Vercel Postgres quotas

### Missing readings

1. Check edge device is uploading
2. Verify signature verification is passing
3. Check cloud ingest API logs

## Architecture

```
┌───────────────────────────────────┐
│  Next.js App Router               │
│  • Server Components              │
│  • API Routes                     │
│  • React Client Components        │
└──────────────┬────────────────────┘
               │
┌──────────────┴────────────────────┐
│  API Handlers                     │
│  • /api/ingest                    │
│  • /api/devices                   │
│  • /api/readings                  │
└──────────────┬────────────────────┘
               │
┌──────────────┴────────────────────┐
│  Prisma ORM                       │
│  • Type-safe queries              │
│  • Migrations                     │
└──────────────┬────────────────────┘
               │
┌──────────────┴────────────────────┐
│  Vercel Postgres                  │
│  • devices, readings, alerts      │
│  • Connection pooling             │
└───────────────────────────────────┘
```

## Performance

- Server-side rendering for initial page load
- Streaming for real-time data updates
- Database indexes on high-query columns
- Connection pooling for scalability

## License

MIT License - see LICENSE file
