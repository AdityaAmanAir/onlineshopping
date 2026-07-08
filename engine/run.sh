#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Recommendation Engine -- Startup Script
#
# Usage:
#   ./run.sh          -- development mode (single worker, auto-reload)
#   ./run.sh prod     -- production mode (multi-worker, no reload)
#   ./run.sh seed     -- seed the database only (no server)
#   ./run.sh train    -- force model retraining only (no server)
# ---------------------------------------------------------------------------

set -euo pipefail
cd "$(dirname "$0")"

# Colors for terminal output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; }

# ---------------------------------------------------------------------------
# 1. Ensure Python and pip are available
# ---------------------------------------------------------------------------

if ! command -v python3 &>/dev/null; then
    error "python3 not found. Install Python 3.10+ first."
    exit 1
fi

PYTHON=$(command -v python3)
PY_VERSION=$($PYTHON --version 2>&1 | awk '{print $2}')
info "Python: $PYTHON ($PY_VERSION)"

# ---------------------------------------------------------------------------
# 2. Create virtual environment if it doesn't exist
# ---------------------------------------------------------------------------

VENV_DIR=".venv"
if [ ! -d "$VENV_DIR" ]; then
    info "Creating virtual environment..."
    $PYTHON -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"
info "Virtual environment activated: $VENV_DIR"

# After activation, use the venv's python3 (not the system $PYTHON)
VPYTHON="$VENV_DIR/bin/python3"

# ---------------------------------------------------------------------------
# 3. Install / upgrade dependencies
# ---------------------------------------------------------------------------

info "Upgrading pip, setuptools, and wheel..."
"$VPYTHON" -m pip install --upgrade pip setuptools wheel -q

info "Installing dependencies from requirements.txt..."
"$VPYTHON" -m pip install -r requirements.txt -q
info "Dependencies installed successfully"

# ---------------------------------------------------------------------------
# 4. Create model output directory
# ---------------------------------------------------------------------------

mkdir -p trained_models

# ---------------------------------------------------------------------------
# 5. Handle subcommands
# ---------------------------------------------------------------------------

MODE="${1:-dev}"

case "$MODE" in
    seed)
        info "Seeding database..."
        "$VPYTHON" -m app.seeder.seed
        info "Done."
        exit 0
        ;;
    train)
        info "Running model training..."
        "$VPYTHON" -c "
from app.database import engine
from app.models.tables import Base
Base.metadata.create_all(bind=engine)
from app.recommendations.trainer import trainer
result = trainer.force_retrain()
print(result)
"
        info "Done."
        exit 0
        ;;
    prod)
        info "Starting in PRODUCTION mode"
        info "Binding to [::]:${PORT:-8000} (IPv4 + IPv6 dual-stack)"
        info "Workers: ${WORKERS:-4}"
        exec "$VPYTHON" -m uvicorn app.main:app \
            --host :: \
            --port "${PORT:-8000}" \
            --workers "${WORKERS:-4}" \
            --log-level info \
            --access-log
        ;;
    dev|*)
        info "Starting in DEVELOPMENT mode"
        info "Binding to [::]:${PORT:-8000} (IPv4 + IPv6 dual-stack)"
        info "Auto-reload enabled"
        exec "$VPYTHON" -m uvicorn app.main:app \
            --host :: \
            --port "${PORT:-8000}" \
            --reload \
            --reload-dir app \
            --log-level debug
        ;;
esac
