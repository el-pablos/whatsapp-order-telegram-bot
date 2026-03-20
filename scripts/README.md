# TAM Store Bot - Deployment Guide

## Quick Start

### 1. Install Dependencies
```bash
./scripts/install.sh
```

### 2. Configure Environment
```bash
cp .env.example .env
nano .env  # Edit dengan nilai sebenarnya
```

### 3. Deploy
```bash
./scripts/deploy.sh
```

## Scripts

| Script | Description |
|--------|-------------|
| `scripts/install.sh` | Install Python & Node.js dependencies |
| `scripts/deploy.sh` | Deploy to production |
| `scripts/healthcheck.sh` | Check status of all services |

## Deploy Options

```bash
# Full deployment
./scripts/deploy.sh

# Skip dependency installation
./scripts/deploy.sh --skip-install

# Skip database backup
./scripts/deploy.sh --skip-backup

# Force deploy (ignore failures)
./scripts/deploy.sh --force

# Stop services
./scripts/deploy.sh stop

# Restart services
./scripts/deploy.sh restart
```

## Healthcheck

```bash
# Basic check
./scripts/healthcheck.sh

# Verbose output
./scripts/healthcheck.sh -v

# JSON output (untuk monitoring)
./scripts/healthcheck.sh --json
```

## Docker Deployment

```bash
# Build image
docker-compose build

# Start services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

## Systemd Services

### Installation
```bash
sudo cp systemd/tam-store-bot.service /etc/systemd/system/
sudo cp systemd/tam-store-wa-bridge.service /etc/systemd/system/
sudo systemctl daemon-reload
```

### Enable & Start
```bash
sudo systemctl enable tam-store-bot tam-store-wa-bridge
sudo systemctl start tam-store-bot tam-store-wa-bridge
```

### Status & Logs
```bash
sudo systemctl status tam-store-bot
sudo journalctl -u tam-store-bot -f
```

## Directory Structure

```
.
├── scripts/
│   ├── install.sh      # Install dependencies
│   ├── deploy.sh       # Deploy script
│   └── healthcheck.sh  # Health check
├── systemd/
│   ├── tam-store-bot.service       # Python bot service
│   └── tam-store-wa-bridge.service # Node.js bridge service
├── Dockerfile
├── docker-compose.yml
├── sessions/           # Login sessions (persistent)
├── data/              # Database (persistent)
├── logs/              # Log files
├── backups/           # Automatic backups
└── .pids/             # Process IDs
```

## Troubleshooting

### Services won't start
```bash
# Check logs
tail -f logs/bot.log
tail -f logs/wa-bridge.log

# Check for port conflicts
netstat -tulpn | grep -E '8000|3001'
```

### WhatsApp not connecting
1. Remove old session: `rm -rf sessions/wa/*`
2. Restart: `./scripts/deploy.sh restart`
3. Scan QR code again

### Database issues
```bash
# Check database
sqlite3 data/tam_store.db ".tables"

# Restore from backup
cp backups/db-backup-*.sqlite data/tam_store.db
```
