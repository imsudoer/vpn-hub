# vpn-hub

Automated VPN subscription aggregator and health-checker. Collects public xray and v2ray configs from Telegram channels and GitHub sources, tests latency and throughput with sing-box, resolves GeoIP exits, and exports static subscriptions for Clash, Sing-box, and standard v2ray clients.

Runs directly on GitHub Actions and GitHub Pages without external servers.

## Web Interface

Live hub and static subscription constructor:
https://imsudoer.github.io/vpn-hub/

Repository:
https://github.com/imsudoer/vpn-hub

## Subscription Endpoints

All endpoints are static files rebuilt hourly by GitHub Actions and served from `https://imsudoer.github.io/vpn-hub`:

| Format | Client | URL |
|---|---|---|
| Base64 (top 100) | v2rayNG, Streisand, NekoBox, Happ | `https://imsudoer.github.io/vpn-hub/sub.txt` |
| Raw URIs (top 100) | Generic / manual import | `https://imsudoer.github.io/vpn-hub/raw.txt` |
| Clash Meta (top 100) | Clash Verge Rev, Mihomo Party, Clash for Android | `https://imsudoer.github.io/vpn-hub/clash.yaml` |
| Sing-box (top 100) | Sing-box, Karing, GUI.for.SingBox | `https://imsudoer.github.io/vpn-hub/singbox.json` |
| Clash (Bypass RU) | Clash with direct rules for Russian services | `https://imsudoer.github.io/vpn-hub/clash-bypass-ru.yaml` |
| Sing-box (Bypass RU) | Sing-box with direct rules for Russian services | `https://imsudoer.github.io/vpn-hub/singbox-bypass-ru.json` |
| All VPN nodes | Uncapped clean VPN nodes | `https://imsudoer.github.io/vpn-hub/all/sub.txt` |
| With open proxies | Top 100 including SOCKS/HTTP proxies | `https://imsudoer.github.io/vpn-hub/proxies/sub.txt` |
| Reality only | VLESS Reality nodes | `https://imsudoer.github.io/vpn-hub/dpi/reality.txt` |
| High DPI resilience | Reality, Hysteria2, and TUIC nodes | `https://imsudoer.github.io/vpn-hub/dpi/high.txt` |
| Protocol shards | Filtered by protocol (`vless`, `hysteria2`, `ss`, `trojan`, `vmess`, `tuic`, `socks5`, `socks4`, `http`) | `https://imsudoer.github.io/vpn-hub/proto/{proto}.txt` |
| Country shards | Filtered by ISO-2 country code (`ru`, `de`, `nl`, `us`, `gb`, etc.) | `https://imsudoer.github.io/vpn-hub/country/{code}.txt` |
| Node registry JSON | Metadata used by the web interface | `https://imsudoer.github.io/vpn-hub/nodes.json` |

Directory bundles (`all/` and `proxies/`) provide `sub.txt`, `raw.txt`, `clash.yaml`, `singbox.json`, `clash-bypass-ru.yaml`, and `singbox-bypass-ru.json`.

Shard bundles (`dpi/{name}`, `proto/{proto}`, and `country/{code}`) provide `.txt`, `-raw.txt`, `.yaml`, `.json`, `-bypass-ru.yaml`, and `-bypass-ru.json`.

## How It Works

1. `parser.py` collects configs from 14 Telegram channels, public v2ray/proxy repositories, and country shards.
2. `checker.py` launches concurrent `sing-box` instances, verifies connectivity, downloads a test payload from Cloudflare to measure bandwidth, and resolves exit country via GeoIP.
3. `scripts/build.py` generates all static subscription bundles, `nodes.json`, and copies `frontend/` into `dist/`.
4. `.github/workflows/update.yml` runs hourly via cron, installs `sing-box`, executes the build, and deploys `dist/` to GitHub Pages.

## Project Structure

```
.github/
  workflows/
    update.yml
frontend/
  css/
  js/
  index.html
scripts/
  build.py
checker.py
parser.py
requirements.txt
```

## Running Locally

Requirements: Python 3.10+, `sing-box` binary in PATH or working directory.

```bash
pip install -r requirements.txt
python scripts/build.py
```

The generated site and subscription files are written to `dist/`.
