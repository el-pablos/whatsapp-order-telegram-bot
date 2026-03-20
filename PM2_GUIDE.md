# PM2 Management Guide - TAM STORE BOT

## Quick Start

### Install PM2
```bash
npm install -g pm2
```

### Start All Services
```bash
pm2 start ecosystem.config.js
```

### Check Status
```bash
pm2 status
```

## Common Commands

### View Logs
```bash
# All logs
pm2 logs

# Specific app
pm2 logs tam-wa-bridge
pm2 logs tam-bot

# Last 100 lines
pm2 logs --lines 100
```

### Restart Services
```bash
# Restart all
pm2 restart all

# Restart specific
pm2 restart tam-wa-bridge
pm2 restart tam-bot

# Reload (zero downtime)
pm2 reload all
```

### Stop Services
```bash
# Stop all
pm2 stop all

# Stop specific
pm2 stop tam-wa-bridge
pm2 stop tam-bot
```

### Delete from PM2
```bash
pm2 delete all
pm2 delete tam-wa-bridge
pm2 delete tam-bot
```

### Monitor Resources
```bash
pm2 monit
```

### Save Process List
```bash
# Save current process list
pm2 save

# Auto-start on system boot
pm2 startup
# Then run the command it outputs
```

## Logs Location

- **WA Bridge Logs:**
  - Error: `./logs/wa-bridge-error.log`
  - Output: `./logs/wa-bridge-out.log`

- **Bot Logs:**
  - Error: `./logs/bot-error.log`
  - Output: `./logs/bot-out.log`

## Troubleshooting

### Services won't start
```bash
# Check logs
pm2 logs --err

# Delete and restart
pm2 delete all
pm2 start ecosystem.config.js
```

### High memory usage
```bash
# Check memory
pm2 list

# Restart if needed
pm2 restart all
```

### Permission issues
```bash
# Run as root if needed
sudo pm2 start ecosystem.config.js
sudo pm2 save
sudo pm2 startup
```

## Configuration

Edit `ecosystem.config.js` to change:
- Memory limits
- Log locations
- Environment variables
- Restart behavior

## Health Check

```bash
# Check if services are running
pm2 list

# Check uptime
pm2 show tam-bot

# Monitor real-time
pm2 monit
```
