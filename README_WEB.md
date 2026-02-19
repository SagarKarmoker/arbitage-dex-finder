# 📊 Arbitrage Dashboard - Web Interface

![Dashboard](https://img.shields.io/badge/Status-Production%20Ready-success)
![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

Real-time web dashboard for monitoring DEX arbitrage opportunities on Base Chain with Redis caching and WebSocket updates.

## ✨ Features

- 🔄 **Real-Time Updates** - WebSocket-powered live data streaming
- 💾 **Redis Caching** - Fast data access with 30-60s TTL
- 📊 **Interactive Dashboard** - Filter, sort, and export opportunities
- 🚀 **Auto-Scanning** - Background scanner with configurable intervals
- 🔔 **Browser Notifications** - Alert on high-value opportunities
- 📈 **Statistics** - Track scan performance and profit potential
- ⚙️ **Live Configuration** - Adjust settings without restart
- 📥 **CSV Export** - Download opportunities for analysis
- 🔒 **Production Ready** - Systemd, Nginx, SSL support

## 🎯 Quick Start

### Local Development

```bash
# Install Redis
sudo apt-get install redis-server
redis-server &

# Install dependencies
pip install -r requirements.txt

# Run application
python app.py
```

Visit: http://localhost:5000

### VPS Deployment (Ubuntu)

```bash
# One-line installation
curl -sSL https://your-repo/scripts/install.sh | bash

# Deploy files
rsync -avz . user@vps:/opt/arbdex/

# Configure and start
cd /opt/arbdex
cp .env.example .env
nano .env  # Edit configuration
sudo systemctl start arbdex nginx
```

See **[DEPLOYMENT.md](DEPLOYMENT.md)** for detailed instructions.

## 🏗️ Architecture

```
┌─────────────┐
│  Browser    │ ← WebSocket + HTTP
└──────┬──────┘
       │
┌──────▼──────┐
│   Flask     │
│  + SocketIO │
└──┬────────┬─┘
   │        │
┌──▼───┐ ┌──▼──────┐
│Redis │ │ Scanner │
│Cache │ │ Service │
└──────┘ └─────────┘
           │
        ┌──▼──────┐
        │ DexAPI  │
        └─────────┘
```

## 📸 Screenshot

**Dashboard View:**
- Live opportunity table with color-coded profitability
- Real-time statistics (opportunities found, total profit, etc.)
- Configurable filters (min profit, trade size, quote currency)
- One-click manual scan trigger
- CSV export functionality

**Settings Panel:**
- Min price difference (%)
- Min volume/liquidity (USD)
- Min flashloan trade size
- Scan interval
- Alert threshold

## 🔧 Configuration

### Environment Variables (.env)

```env
# Flask
SECRET_KEY=your-secret-key
HOST=0.0.0.0
PORT=5000
DEBUG=false

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=your-password
REDIS_DB=0

# Scanner
SCAN_INTERVAL=120
AUTO_SCAN_ENABLED=true
```

### Scanner Defaults (config.py)

```python
DEFAULT_MIN_DIFF = 0.5           # 0.5% minimum spread
DEFAULT_MIN_VOLUME = 1000        # $1K minimum volume
DEFAULT_MIN_LIQUIDITY = 10000    # $10K minimum liquidity
DEFAULT_MIN_TRADE_SIZE = 1000    # $1K minimum flashloan
DEFAULT_ALERT_THRESHOLD = 50     # $50 profit threshold
```

## 📡 API Endpoints

### REST API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check status |
| GET | `/api/opportunities` | Get latest opportunities |
| GET | `/api/stats` | Get scan statistics |
| GET | `/api/config` | Get current configuration |
| POST | `/api/config` | Update configuration |
| POST | `/api/scan` | Trigger manual scan |

### WebSocket Events

| Event | Description |
|-------|-------------|
| `connect` | Client connected |
| `disconnect` | Client disconnected |
| `update` | Real-time data update |
| `scan_started` | Scan initiated |
| `scan_completed` | Scan finished |
| `scan_error` | Scan error occurred |

## 📦 Project Structure

```
arbitage-dex/
├── app.py                 # Flask web server
├── dex.py                # Core arbitrage logic
├── scanner.py            # Background scanner
├── cache.py              # Redis cache manager
├── config.py             # Configuration
├── requirements.txt      # Python dependencies
│
├── templates/
│   └── index.html        # Dashboard HTML
│
├── static/
│   ├── css/
│   │   └── style.css     # Custom styles
│   └── js/
│       └── dashboard.js  # Frontend logic
│
├── deployment/
│   ├── arbdex.service    # Systemd service
│   ├── nginx.conf        # Nginx configuration
│   └── redis.conf        # Redis configuration
│
├── scripts/
│   └── install.sh        # VPS installation script
│
└── docs/
    ├── DEPLOYMENT.md     # Deployment guide
    └── README_WEB.md     # This file
```

## 🚀 Usage Examples

### View Opportunities

The dashboard automatically loads and displays opportunities. Use filters to narrow results:

- **Min Profit**: Show only opportunities above certain profit threshold
- **Min Trade Size**: Filter by flashloan capacity
- **Quote Currency**: Filter by base currency (WETH, USDC, DAI, etc.)

### Trigger Manual Scan

Click "Scan Now" button in the header to immediately scan for new opportunities (bypasses scheduled interval).

### Adjust Settings

1. Click "Settings" button
2. Modify parameters:
   - Min price difference
   - Min volume/liquidity
   - Scan interval
   - Alert threshold
3. Click "Save Changes"

Changes apply to next scan (no restart required).

### Export Data

Click "Export CSV" to download current opportunities as CSV file for offline analysis.

## 🔒 Security

- **Redis Authentication**: Password-protected Redis instance
- **Secret Key**: Unique Flask secret key for sessions
- **HTTPS**: SSL/TLS encryption via nginx + Let's Encrypt
- **Firewall**: UFW firewall configuration
- **No Authentication**: Dashboard is publicly accessible (add auth if needed)

## 📊 Performance

### Benchmarks

- **Scan Duration**: 12-15 seconds (200 tokens)
- **Cache TTL**: 30-60 seconds
- **API Response**: <500ms
- **WebSocket Latency**: <1 second
- **Concurrent Users**: 100+ supported

### Optimization Tips

1. **Increase Workers**: Edit `arbdex.service` to add more Gunicorn workers
2. **Redis Memory**: Increase `maxmemory` in redis.conf
3. **Scan Interval**: Adjust based on your needs (60-300s recommended)
4. **Token Limit**: Reduce `max_tokens` to speed up scans

## 🐛 Troubleshooting

### Can't Connect to Dashboard

```bash
# Check service status
sudo systemctl status arbdex nginx redis-server

# View logs
sudo journalctl -u arbdex -n 50
```

### WebSocket Not Working

```bash
# Verify nginx websocket config
sudo nginx -t

# Check firewall
sudo ufw status
sudo ufw allow 80/tcp
```

### No Opportunities Showing

```bash
# Trigger manual scan
curl -X POST http://localhost:5000/api/scan

# Check Redis connection
redis-cli -a your-password ping

# View scanner logs
sudo journalctl -u arbdex -f | grep Scanner
```

## 📚 Documentation

- **[DEPLOYMENT.md](DEPLOYMENT.md)** - Complete VPS deployment guide
- **[FLASHLOAN_FILTERING.md](FLASHLOAN_FILTERING.md)** - Flashloan filtering logic
- **[CHANGELOG.md](CHANGELOG.md)** - Optimization history

## 🛠️ Development

### Run in Debug Mode

```bash
export DEBUG=true
python app.py
```

### Test API Endpoints

```bash
# Health check
curl http://localhost:5000/api/health

# Get opportunities
curl http://localhost:5000/api/opportunities

# Get stats
curl http://localhost:5000/api/stats

# Trigger scan
curl -X POST http://localhost:5000/api/scan
```

### Modify Frontend

Edit files in `templates/` and `static/` - changes apply immediately in debug mode.

## 🎯 Production Deployment

See **[DEPLOYMENT.md](DEPLOYMENT.md)** for:
- VPS setup instructions
- Systemd service configuration
- Nginx reverse proxy setup
- SSL certificate installation
- Redis security configuration
- Monitoring and maintenance
- Backup strategies

## 🔄 Updates

### Update Application

```bash
cd /opt/arbdex
sudo systemctl stop arbdex
git pull  # or rsync
source venv/bin/activate
pip install -r requirements.txt
sudo systemctl start arbdex
```

## 📝 License

MIT License - see LICENSE file for details.

## 🙏 Acknowledgments

- Flask & Flask-SocketIO for web framework
- Redis for caching
- Bootstrap for UI
- DexScreener for API data

---

**Status**: ✅ Production Ready

**Last Updated**: 2026-02-19

**Support**: Open an issue on GitHub for help
