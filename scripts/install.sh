#!/bin/bash
# VPS Installation Script for Arbitrage Dashboard
# Run on fresh Ubuntu 20.04/22.04 VPS

set -e

echo "=================================="
echo "  Arbitrage Dashboard Installer"
echo "=================================="
echo ""

# Update system
echo "[1/8] Updating system..."
sudo apt-get update
sudo apt-get upgrade -y

# Install Python 3 and pip
echo "[2/8] Installing Python 3..."
sudo apt-get install -y python3 python3-pip python3-venv

# Install Redis
echo "[3/8] Installing Redis..."
sudo apt-get install -y redis-server
sudo systemctl enable redis-server
sudo systemctl start redis-server

# Install Nginx
echo "[4/8] Installing Nginx..."
sudo apt-get install -y nginx
sudo systemctl enable nginx

# Create app directory
echo "[5/8] Setting up application directory..."
sudo mkdir -p /opt/arbdex
sudo chown $USER:$USER /opt/arbdex
cd /opt/arbdex

# Create virtual environment
echo "[6/8] Creating Python virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
echo "[7/8] Installing Python packages..."
pip install --upgrade pip
pip install flask==3.0.0 flask-socketio==5.3.6 flask-cors==4.0.0 redis==5.0.1 \
    python-socketio==5.10.0 python-engineio==4.8.0 gunicorn==21.2.0 requests==2.31.0

# Configure firewall
echo "[8/8] Configuring firewall..."
sudo ufw allow 22/tcp  # SSH
sudo ufw allow 80/tcp  # HTTP
sudo ufw allow 443/tcp # HTTPS
sudo ufw --force enable

echo ""
echo "=================================="
echo "  Installation Complete!"
echo "=================================="
echo ""
echo "Next steps:"
echo "1. Copy your application files to /opt/arbdex/"
echo "2. Configure environment variables in /opt/arbdex/.env"
echo "3. Copy systemd service: sudo cp deployment/arbdex.service /etc/systemd/system/"
echo "4. Copy nginx config: sudo cp deployment/nginx.conf /etc/nginx/sites-available/arbdex"
echo "5. Enable site: sudo ln -s /etc/nginx/sites-available/arbdex /etc/nginx/sites-enabled/"
echo "6. Start services: sudo systemctl start arbdex && sudo systemctl start nginx"
echo ""
