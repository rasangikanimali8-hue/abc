# Traffic Generator CLI - Server-Friendly Version

## Overview
This is the CLI (Command Line Interface) version of the traffic generator, optimized for Ubuntu/VPS deployment. All GUI components have been removed and replaced with terminal-based logging and configuration files.

## Key Changes from GUI Version
- **Removed**: All tkinter GUI components
- **Replaced**: GUI logging with terminal print statements
- **Replaced**: Windows paths with Linux-only paths
- **Added**: config.json file for settings
- **Enabled**: Headless mode by default (required for servers)
- **Removed**: All Windows-specific code

## System Requirements (Ubuntu/Linux)

### 1. Install Chrome Browser
```bash
# For Ubuntu/Debian
wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | sudo apt-key add -
echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" | sudo tee /etc/apt/sources.list.d/google-chrome.list
sudo apt update
sudo apt install google-chrome-stable

# Alternative: Using snap
sudo snap install chromium
```

### 2. Install ChromeDriver
```bash
# Method 1: Using package manager
sudo apt install chromium-chromedriver

# Method 2: Download manually (ensure version matches Chrome)
# Check Chrome version first:
google-chrome --version

# Download matching ChromeDriver from:
# https://chromedriver.chromium.org/downloads

# Install to system path
sudo mv chromedriver /usr/local/bin/chromedriver
sudo chmod +x /usr/local/bin/chromedriver
```

### 3. Install Python Dependencies
```bash
pip3 install selenium fake-useragent requests
```

### 4. Verify Installation
```bash
# Check Chrome
which google-chrome
google-chrome --version

# Check ChromeDriver
which chromedriver
chromedriver --version

# Verify they match (same major version)
```

## Configuration

### config.json File
Edit `config.json` to configure your settings:

```json
{
    "urls": [
        "https://example1.com",
        "https://example2.com",
        "https://example3.com"
    ],
    "concurrent_tabs": 5,
    "settings": {
        "max_requests_per_batch": 10,
        "delay_between_batches": 1.0,
        "page_load_timeout": 60,
        "human_simulation": true
    }
}
```

### Settings Explanation
- **urls**: List of target URLs (one per line)
- **concurrent_tabs**: Number of parallel browser tabs
- **max_requests_per_batch**: Maximum requests before agent switch
- **delay_between_batches**: Delay between batches (seconds)
- **page_load_timeout**: Page load timeout (seconds)
- **human_simulation**: Enable/disable human-like delays

## Usage

### Running the Traffic Generator
```bash
python3 traffic_generator_cli.py
```

### Interactive Commands (while running)
- `stop` - Stop traffic generation gracefully
- `stats` - Show current statistics
- `force` - Force close all browsers immediately
- `Ctrl+C` - Emergency stop

### Running in Background (for 24/7 operation)
```bash
# Using nohup
nohup python3 traffic_generator_cli.py > traffic.log 2>&1 &

# Using screen/tmux
screen -S traffic
python3 traffic_generator_cli.py
# Press Ctrl+A, then D to detach
```

## Monitoring

### Log Output
The generator provides real-time logs in terminal format:
```
[2024-01-01 12:00:00] Chrome path: /usr/bin/google-chrome
[2024-01-01 12:00:01] ChromeDriver path: /usr/local/bin/chromedriver
[2024-01-01 12:00:02] Loaded 3 URLs from config.json
[2024-01-01 12:00:03] Starting batch 1 - 5 concurrent tabs
[2024-01-01 12:00:04] Tab Batch1-Tab1: Visiting https://example1.com
```

### Statistics Display
```
=== STATISTICS ===
Total Requests: 150 | Batch: 30 | Batch Requests: 5 | Active Tabs: 3
==================
```

## Troubleshooting

### Common Issues

#### 1. ChromeDriver Version Mismatch
**Error**: `session not created: Chrome version mismatch`
**Solution**: Ensure ChromeDriver version matches Chrome version
```bash
google-chrome --version
chromedriver --version
# Download matching version if needed
```

#### 2. Display Errors
**Error**: `cannot open display: :0`
**Solution**: This is normal - the CLI version uses headless mode

#### 3. Permission Denied
**Error**: `permission denied: chromedriver`
**Solution**: 
```bash
sudo chmod +x /usr/local/bin/chromedriver
```

#### 4. Chrome Not Found
**Error**: `google-chrome: command not found`
**Solution**: Install Chrome or check path in detect_chrome_path()

### Debug Mode
To enable debug logging, modify the script:
```python
# Change these lines at the top
logging.getLogger('selenium').setLevel(logging.DEBUG)
logging.getLogger('urllib3').setLevel(logging.DEBUG)
```

## Performance Tips

### 1. Optimize for VPS
- Use `--single-process` option (already included)
- Disable GPU (already included)
- Block images (already configured)
- Use appropriate concurrent_tabs (start with 3-5)

### 2. Memory Management
- Monitor memory usage: `htop`
- Reduce concurrent_tabs if memory is low
- Use `force` command if browsers hang

### 3. Network Optimization
- Ensure good network connectivity
- Monitor with: `iftop` or `nethogs`

## Security Considerations

### 1. Run as Non-Root User
```bash
# Create dedicated user
sudo useradd -m trafficgen
sudo su - trafficgen
# Run the script as this user
```

### 2. Firewall Rules
```bash
# Allow outbound traffic only if needed
sudo ufw allow out 80,443
sudo ufw enable
```

## Migration from GUI Version

### What's Preserved
- Threading logic
- Selenium automation
- URL cycling
- Human simulation (simplified for headless)
- User agent rotation
- Batch processing

### What's Changed
- No GUI window
- Config file instead of text fields
- Terminal logs instead of GUI log
- Linux paths only
- Headless mode always on

## Example Output
```
=== Traffic Generator CLI Mode ===
Server-friendly version for Ubuntu/VPS deployment
==================================================
[2024-01-01 12:00:00] Chrome path: /usr/bin/google-chrome
[2024-01-01 12:00:01] ChromeDriver path: /usr/local/bin/chromedriver
[2024-01-01 12:00:02] Loaded 3 URLs from config.json
[2024-01-01 12:00:03] Concurrent tabs: 5
[2024-01-01 12:00:04] Starting multi-URL traffic generation with 3 URLs
[2024-01-01 12:00:05] Starting batch 1 (Cycle batch 1/1)
[2024-01-01 12:00:06] Waiting for all 5 tabs to finish loading...

=== STATISTICS ===
Total Requests: 5 | Batch: 1 | Batch Requests: 5 | Active Tabs: 0
==================
```

## Support
For issues specific to the CLI version, ensure:
1. Chrome and ChromeDriver are installed and versions match
2. config.json is properly formatted
3. All Python dependencies are installed
4. Sufficient system resources (RAM, CPU)
