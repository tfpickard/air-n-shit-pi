# Justfile for air-n-shit-pi monorepo
# Install just: https://github.com/casey/just

# Default recipe (list all recipes)
default:
    @just --list

# ============================================================================
# Edge (Python)
# ============================================================================

# Install edge dependencies
edge-install:
    cd edge && python3 -m venv venv
    cd edge && venv/bin/pip install -r requirements.txt

# Install edge dev dependencies
edge-install-dev:
    cd edge && venv/bin/pip install -r requirements-dev.txt

# Run edge linter
edge-lint:
    cd edge && venv/bin/ruff check src/ tests/

# Format edge code
edge-format:
    cd edge && venv/bin/ruff format src/ tests/

# Type check edge code
edge-typecheck:
    cd edge && venv/bin/mypy src/

# Run edge tests
edge-test:
    cd edge && venv/bin/pytest

# Run edge tests with coverage
edge-test-cov:
    cd edge && venv/bin/pytest --cov=src/edge --cov-report=html --cov-report=term

# Run database migrations
edge-migrate:
    cd edge && venv/bin/alembic upgrade head

# Create new migration
edge-migration name:
    cd edge && venv/bin/alembic revision --autogenerate -m "{{name}}"

# Provision edge device (generate keys)
edge-provision:
    cd edge && venv/bin/python scripts/provision.py

# Run edge sensor poller (simulator mode)
edge-run-poller:
    cd edge && venv/bin/python -m edge.services.sensor_poller

# Run edge API server
edge-run-api:
    cd edge && venv/bin/python -m edge.services.api

# Run edge uploader
edge-run-uploader:
    cd edge && venv/bin/python -m edge.services.uploader

# Health check
edge-health:
    curl http://localhost:8000/api/health

# ============================================================================
# Cloud (Next.js)
# ============================================================================

# Install cloud dependencies
cloud-install:
    cd cloud && pnpm install

# Run cloud dev server
cloud-dev:
    cd cloud && pnpm dev

# Build cloud for production
cloud-build:
    cd cloud && pnpm build

# Run cloud linter
cloud-lint:
    cd cloud && pnpm lint

# Format cloud code
cloud-format:
    cd cloud && pnpm format

# Run cloud tests
cloud-test:
    cd cloud && pnpm test

# Run cloud database migrations
cloud-migrate:
    cd cloud && pnpm db:migrate

# Deploy cloud to Vercel
cloud-deploy:
    cd cloud && vercel deploy --prod

# ============================================================================
# All (monorepo)
# ============================================================================

# Install all dependencies
install: edge-install cloud-install

# Lint all code
lint: edge-lint cloud-lint

# Format all code
format: edge-format cloud-format

# Test all code
test: edge-test cloud-test

# Clean all build artifacts
clean:
    rm -rf edge/venv edge/.pytest_cache edge/htmlcov edge/**/__pycache__
    rm -rf cloud/.next cloud/node_modules cloud/out

# Run all CI checks
ci: lint typecheck test

# Type check all code
typecheck: edge-typecheck

# ============================================================================
# Development
# ============================================================================

# Run full development environment
dev:
    @echo "Starting edge services and cloud dev server..."
    just edge-run-poller &
    just edge-run-api &
    just edge-run-uploader &
    just cloud-dev

# ============================================================================
# Docker (optional)
# ============================================================================

# Build edge Docker image
docker-build-edge:
    docker build -t air-n-shit-pi-edge -f edge/Dockerfile edge/

# Run edge in Docker
docker-run-edge:
    docker run -d --name edge-sensors \
        -v /var/lib/edge-sensors:/var/lib/edge-sensors \
        -v /dev/i2c-1:/dev/i2c-1 \
        --device /dev/ttyUSB0 \
        --privileged \
        air-n-shit-pi-edge

# ============================================================================
# Deployment
# ============================================================================

# Deploy edge to Raspberry Pi
deploy-edge host:
    @echo "Deploying edge to {{host}}..."
    rsync -avz --exclude venv --exclude __pycache__ edge/ {{host}}:/opt/edge-sensors/
    ssh {{host}} "cd /opt/edge-sensors && python3 -m venv venv && venv/bin/pip install -r requirements.txt"
    ssh {{host}} "sudo systemctl restart edge-sensors edge-api edge-uploader"

# Setup systemd services on Raspberry Pi
setup-systemd host:
    scp edge/systemd/*.service {{host}}:/tmp/
    ssh {{host}} "sudo mv /tmp/*.service /etc/systemd/system/"
    ssh {{host}} "sudo systemctl daemon-reload"
    ssh {{host}} "sudo systemctl enable edge-sensors edge-api edge-uploader"

# ============================================================================
# Utilities
# ============================================================================

# Show system status
status:
    @echo "=== Edge Services ==="
    @systemctl is-active edge-sensors edge-api edge-uploader || echo "Services not running"
    @echo ""
    @echo "=== Database Stats ==="
    @sqlite3 /var/lib/edge-sensors/data.db "SELECT COUNT(*) as total_readings FROM readings;" || echo "Database not found"
    @echo ""
    @echo "=== Recent Logs ==="
    @journalctl -u edge-sensors --no-pager -n 5 || echo "No logs"

# Backup database
backup:
    @mkdir -p /var/backups/edge-sensors
    @sqlite3 /var/lib/edge-sensors/data.db ".backup /var/backups/edge-sensors/data_$(date +%Y%m%d_%H%M%S).db"
    @echo "Database backed up to /var/backups/edge-sensors/"

# Show version info
version:
    @echo "Edge version: $(cd edge && venv/bin/python -c 'import edge; print(edge.__version__)')"
    @echo "Cloud version: $(cd cloud && cat package.json | grep version | head -1 | awk -F: '{ print $2 }' | sed 's/[\",]//g' | xargs)"
