# Deployment Guide - Ubuntu VPS

This guide will help you deploy the Arbitrage Dashboard on an Ubuntu 20.04/22.04 VPS.

## 🚀 Quick Start (5-10 minutes)

### Step 1: Run Installation Script

```bash
# On your VPS
wget https://your-repo/scripts/install.sh
chmod +x install.sh
./install.sh
```

Or manually:

```bash
curl -sSL https://your-repo/scripts/install.sh | bash
```

### Step 2: Deploy Application Files

```bash
# From your local machine
cd arbitage-dex
rsync -avz --exclude '__pycache__' --exclude '*.pyc' . user@your-vps-ip:/opt/arbdex/
```

Or use SCP:

```bash
scp -r * user@your-vps-ip:/opt/arbdex/
```

### Step 3: Configure Environment

```bash
# On VPS
cd /opt/arbdex
cp .env.example .env
nano .env  # Edit configuration
```

Update these values:
```env
SECRET_KEY=your-random-secret-key-generate-with-openssl
REDIS_PASSWORD=your-strong-redis-password
AUTO_SCAN_ENABLED=true
SCAN_INTERVAL=120
```

Generate a secret key:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

### Step 4: Setup Services

```bash
# Copy systemd service
sudo cp /opt/arbdex/deployment/arbdex.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable arbdex
sudo systemctl start arbdex

# Check status
sudo systemctl status arbdex
```

### Step 5: Configure Nginx

```bash
# Copy nginx configuration
sudo cp /opt/arbdex/deployment/nginx.conf /etc/nginx/sites-available/arbdex

# Edit domain name
sudo nano /etc/nginx/sites-available/arbdex
# Change "your-domain.com" to your actual domain

# Enable site
sudo ln -s /etc/nginx/sites-available/arbdex /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default  # Remove default site

# Test configuration
sudo nginx -t

# Restart nginx
sudo systemctl restart nginx
```

### Step 6: Setup SSL (Recommended)

```bash
# Install certbot
sudo apt-get install -y certbot python3-certbot-nginx

# Get SSL certificate
sudo certbot --nginx -d your-domain.com

# Auto-renewal (should be automatic, verify with)
sudo certbot renew --dry-run
```

### Step 7: Configure Redis Security

```bash
# Set Redis password
sudo nano /etc/redis/redis.conf
# Add: requirepass your-strong-password

# Restart Redis
sudo systemctl restart redis-server
```

### Step 8: Access Dashboard

Open browser: `https://your-domain.com`

---

## 📋 Manual Installation Steps

### 1. Install System Dependencies

```bash
# Update system
sudo apt-get update && sudo apt-get upgrade -y

# Install Python
sudo apt-get install -y python3 python3-pip python3-venv

# Install Redis
sudo apt-get install -y redis-server
sudo systemctl enable redis-server
sudo systemctl start redis-server

# Install Nginx
sudo apt-get install -y nginx
sudo systemctl enable nginx
sudo systemctl start nginx
```

### 2. Setup Application

```bash
# Create directory
sudo mkdir -p /opt/arbdex
sudo chown $USER:$USER /opt/arbdex

# Create virtual environment
cd /opt/arbdex
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Test Application Locally

```bash
# Start Redis (if not running)
redis-server &

# Run Flask app
python app.py
```

Visit: `http://localhost:5000`

### 4. Production Deployment

Follow Steps 3-8 from Quick Start above.

---

## 🔧 Configuration Options

### Environment Variables (.env)

```env
# Flask
SECRET_KEY=                 # Secret key for Flask sessions
HOST=0.0.0.0               # Listen on all interfaces
PORT=5000                  # Application port
DEBUG=false                # Never true in production!

# Redis
REDIS_HOST=localhost       # Redis server host
REDIS_PORT=6379           # Redis server port
REDIS_PASSWORD=           # Redis password (required!)
REDIS_DB=0                # Redis database number

# Scanner
SCAN_INTERVAL=120         # Seconds between scans
AUTO_SCAN_ENABLED=true    # Start scanning on boot
```

### Scanner Settings (Web UI)

These can be changed from the web dashboard:

- **Min Price Difference**: Minimum % spread (default: 0.5%)
- **Min Volume**: Minimum 24h volume (default: $1,000)
- **Min Liquidity**: Minimum pool liquidity (default: $10,000)
- **Min Trade Size**: Minimum flashloan size (default: $1,000)
- **Scan Interval**: Time between scans (default: 120s)
- **Alert Threshold**: Profit threshold for alerts (default: $50)

---

## 🛠️ Maintenance & Troubleshooting

### View Logs

```bash
# Application logs
sudo journalctl -u arbdex -f

# Nginx logs
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log

# Redis logs
sudo tail -f /var/log/redis/redis-server.log
```

### Restart Services

```bash
# Restart application
sudo systemctl restart arbdex

# Restart nginx
sudo systemctl restart nginx

# Restart Redis
sudo systemctl restart redis-server
```

### Update Application

```bash
# Stop service
sudo systemctl stop arbdex

# Update files
cd /opt/arbdex
git pull  # or rsync from local

# Install new dependencies (if any)
source venv/bin/activate
pip install -r requirements.txt

# Restart service
sudo systemctl start arbdex
```

### Check Service Status

```bash
sudo systemctl status arbdex
sudo systemctl status nginx
sudo systemctl status redis-server
```

### Common Issues

**Issue**: Can't connect to Redis
```bash
# Check Redis is running
sudo systemctl status redis-server

# Check Redis password matches .env
redis-cli -a your-password ping
```

**Issue**: Application won't start
```bash
# Check logs
sudo journalctl -u arbdex -n 50

# Verify permissions
ls -la /opt/arbdex/
sudo chown -R www-data:www-data /opt/arbdex/
```

**Issue**: WebSocket not connecting
```bash
# Verify nginx websocket config
sudo nginx -t

# Check firewall
sudo ufw status
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
```

**Issue**: High CPU/Memory usage
```bash
# Check scanner interval (increase if needed)
# Edit /opt/arbdex/.env
SCAN_INTERVAL=300  # 5 minutes

# Restart application
sudo systemctl restart arbdex
```

---

## 🔒 Security Checklist

- [ ] Strong Redis password set
- [ ] Strong SECRET_KEY generated
- [ ] Firewall enabled (ufw)
- [ ] SSL certificate installed
- [ ] Default nginx site disabled
- [ ] Application runs as www-data (not root)
- [ ] Debug mode disabled
- [ ] Regular security updates enabled

```bash
# Enable automatic security updates
sudo apt-get install -y unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades
```

---

## 📊 Performance Optimization

### For High Traffic

```bash
# Increase Gunicorn workers
sudo nano /etc/systemd/system/arbdex.service
# Change: --workers 4  to  --workers 8

# Reload and restart
sudo systemctl daemon-reload
sudo systemctl restart arbdex
```

### For Large Data Sets

```bash
# Increase Redis memory
sudo nano /etc/redis/redis.conf
# Change: maxmemory 256mb  to  maxmemory 512mb

sudo systemctl restart redis-server
```

### Enable Gzip Compression

Add to nginx.conf:
```nginx
gzip on;
gzip_vary on;
gzip_types text/plain text/css application/json application/javascript;
```

---

## 🔄 Backup & Recovery

### Backup Redis Data

```bash
# Manual backup
redis-cli -a your-password BGSAVE

# Copy dump file
cp /var/lib/redis/dump.rdb /backups/redis-$(date +%Y%m%d).rdb
```

### Automated Backup Script

```bash
#!/bin/bash
# /opt/arbdex/scripts/backup.sh
redis-cli -a your-password BGSAVE
sleep 5
cp /var/lib/redis/dump.rdb /backups/redis-$(date +%Y%m%d).rdb
# Keep only last 7 days
find /backups -name "redis-*.rdb" -mtime +7 -delete
```

Add to crontab:
```bash
0 2 * * * /opt/arbdex/scripts/backup.sh
```

---

## 📱 Monitoring

### Setup Basic Monitoring

```bash
# Install monitoring tools
sudo apt-get install -y htop iotop

# Check resource usage
htop
```

### Health Check Endpoint

The application provides a health check endpoint:

```bash
curl http://localhost:5000/api/health
```

Response:
```json
{
  "status": "healthy",
  "redis": true,
  "scanner": true
}
```

### Monitor with Uptime Robot or Similar

Setup external monitoring pointing to:
- URL: `https://your-domain.com/api/health`
- Check interval: 5 minutes
- Alert on: status != "healthy"

---

## 🎯 Production Checklist

Before going live:

- [ ] All dependencies installed
- [ ] .env file configured
- [ ] Redis password secured
- [ ] SSL certificate active
- [ ] Services auto-start enabled
- [ ] Firewall configured
- [ ] Logs rotating properly
- [ ] Backups scheduled
- [ ] Health monitoring setup
- [ ] Domain DNS configured
- [ ] Test WebSocket connection
- [ ] Test manual scan trigger
- [ ] Verify data persistence

---

## 📞 Support

If you encounter issues:

1. Check logs: `sudo journalctl -u arbdex -n 100`
2. Verify Redis: `redis-cli -a password ping`
3. Test nginx: `sudo nginx -t`
4. Check firewall: `sudo ufw status`

For development mode testing:
```bash
cd /opt/arbdex
source venv/bin/activate
DEBUG=true python app.py
```

---

## 🎉 Success!

Your arbitrage dashboard should now be running at:

**https://your-domain.com**

Monitor logs in real-time:
```bash
sudo journalctl -u arbdex -f
```
