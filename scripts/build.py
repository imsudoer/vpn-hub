import os
import sys
import json
import base64
import shutil
import asyncio
import logging
from typing import Any, Dict, List, Optional
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parser import fetch_all_sources
from checker import filter_alive_configs

try:
    import yaml
except ImportError:
    yaml = None

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("build")

SINGBOX_BIN = os.environ.get("SINGBOX_BIN", "./sing-box")
DIST_DIR = os.environ.get("DIST_DIR", "dist")
FRONTEND_DIR = os.environ.get("FRONTEND_DIR", "frontend")

PROXY_PROTOS = {"socks5", "socks4", "http", "https"}
PROTO_ALIASES = {
    "hy2": "hysteria2",
    "hysteria": "hysteria2",
    "shadowsocks": "ss",
    "socks": "socks5",
}


def normalize_proto(proto: str) -> str:
    p = (proto or "").lower().strip()
    return PROTO_ALIASES.get(p, p)


def node_to_clash_proxy(node: Dict[str, Any], tag: str) -> Optional[Dict[str, Any]]:
    proto = normalize_proto(node.get("proto", ""))
    outbound = node.get("outbound", {})
    server = node.get("server")
    port = node.get("server_port")
    if not server or not port:
        return None

    try:
        port = int(port)
    except Exception:
        return None

    if proto == "vless":
        transport = outbound.get("transport", {})
        net = transport.get("type", "tcp")
        cp: Dict[str, Any] = {
            "name": tag,
            "type": "vless",
            "server": server,
            "port": port,
            "uuid": outbound.get("uuid", ""),
            "network": net,
            "udp": True
        }
        if outbound.get("flow"):
            cp["flow"] = outbound["flow"]
        if net == "ws":
            cp["ws-opts"] = {
                "path": transport.get("path", "/"),
                "headers": transport.get("headers", {})
            }
        elif net == "grpc":
            cp["grpc-opts"] = {
                "grpc-service-name": transport.get("service_name", "")
            }
        tls = outbound.get("tls", {})
        if tls.get("enabled"):
            cp["tls"] = True
            cp["servername"] = tls.get("server_name", server)
            if tls.get("reality", {}).get("enabled"):
                cp["reality-opts"] = {
                    "public-key": tls["reality"].get("public_key", ""),
                    "short-id": tls["reality"].get("short_id", "")
                }
                cp["client-fingerprint"] = tls.get("utls", {}).get("fingerprint", "chrome")
        return cp

    if proto == "hysteria2":
        return {
            "name": tag,
            "type": "hysteria2",
            "server": server,
            "port": port,
            "password": outbound.get("password", ""),
            "sni": outbound.get("tls", {}).get("server_name", server),
            "skip-cert-verify": outbound.get("tls", {}).get("insecure", False),
            "udp": True
        }

    if proto == "trojan":
        return {
            "name": tag,
            "type": "trojan",
            "server": server,
            "port": port,
            "password": outbound.get("password", ""),
            "sni": outbound.get("tls", {}).get("server_name", server),
            "skip-cert-verify": outbound.get("tls", {}).get("insecure", False),
            "udp": True
        }

    if proto == "ss":
        return {
            "name": tag,
            "type": "ss",
            "server": server,
            "port": port,
            "cipher": outbound.get("method", "aes-128-gcm"),
            "password": outbound.get("password", ""),
            "udp": True
        }

    if proto == "vmess":
        transport = outbound.get("transport", {})
        net = transport.get("type", "tcp")
        cp = {
            "name": tag,
            "type": "vmess",
            "server": server,
            "port": port,
            "uuid": outbound.get("uuid", ""),
            "alterId": outbound.get("alter_id", 0),
            "cipher": outbound.get("security", "auto"),
            "network": net,
            "tls": outbound.get("tls", {}).get("enabled", False),
            "servername": outbound.get("tls", {}).get("server_name", server),
            "udp": True
        }
        if net == "ws":
            cp["ws-opts"] = {
                "path": transport.get("path", "/"),
                "headers": transport.get("headers", {})
            }
        elif net == "grpc":
            cp["grpc-opts"] = {
                "grpc-service-name": transport.get("service_name", "")
            }
        return cp

    if proto in ["socks5", "socks4"]:
        return {
            "name": tag,
            "type": "socks5" if proto == "socks5" else "socks4",
            "server": server,
            "port": port,
            "udp": True
        }

    if proto in ["http", "https"]:
        return {
            "name": tag,
            "type": "http",
            "server": server,
            "port": port,
            "tls": proto == "https"
        }

    return None


def build_clash_yaml(nodes: List[Dict[str, Any]], split_ru: bool = False) -> str:
    clash_proxies = []
    proxy_names = []
    seen_names = set()

    for i, n in enumerate(nodes):
        raw_tag = n.get("tag", f"Node-{i+1}").replace(":", " ").replace('"', '')
        tag = raw_tag
        c = 1
        while tag in seen_names:
            c += 1
            tag = f"{raw_tag} ({c})"
        seen_names.add(tag)

        cp = node_to_clash_proxy(n, tag)
        if cp:
            clash_proxies.append(cp)
            proxy_names.append(tag)

    if not clash_proxies:
        dummy = {
            "name": "DIRECT-FALLBACK",
            "type": "socks5",
            "server": "127.0.0.1",
            "port": 1080
        }
        clash_proxies = [dummy]
        proxy_names = ["DIRECT-FALLBACK"]

    groups = [
        {
            "name": "PROXY-AUTO",
            "type": "select",
            "proxies": ["AUTO-SELECT"] + proxy_names
        },
        {
            "name": "AUTO-SELECT",
            "type": "url-test",
            "proxies": proxy_names,
            "url": "https://www.google.com/generate_204",
            "interval": 180,
            "tolerance": 50
        }
    ]

    rules = []
    if split_ru:
        rules.extend([
            "DOMAIN-SUFFIX,ru,DIRECT",
            "DOMAIN-SUFFIX,su,DIRECT",
            "DOMAIN-SUFFIX,xn--p1ai,DIRECT",
            "DOMAIN-KEYWORD,yandex,DIRECT",
            "DOMAIN-KEYWORD,vk.com,DIRECT",
            "DOMAIN-KEYWORD,mail.ru,DIRECT",
            "DOMAIN-KEYWORD,sberbank,DIRECT",
            "DOMAIN-KEYWORD,tinkoff,DIRECT",
            "DOMAIN-KEYWORD,gosuslugi,DIRECT",
            "DOMAIN-KEYWORD,ozon.ru,DIRECT",
            "DOMAIN-KEYWORD,wildberries.ru,DIRECT",
            "GEOIP,RU,DIRECT,no-resolve"
        ])

    rules.extend([
        "GEOIP,LAN,DIRECT",
        "MATCH,PROXY-AUTO"
    ])

    clash_cfg = {
        "port": 7890,
        "socks-port": 7891,
        "allow-lan": False,
        "mode": "rule",
        "log-level": "info",
        "proxies": clash_proxies,
        "proxy-groups": groups,
        "rules": rules
    }

    if yaml:
        return yaml.dump(clash_cfg, allow_unicode=True, sort_keys=False)
    return json.dumps(clash_cfg, indent=2)


def build_singbox_json(nodes: List[Dict[str, Any]], split_ru: bool = False) -> str:
    outbounds = []
    tags = []
    seen_names = set()

    for i, n in enumerate(nodes):
        raw_out = n.get("outbound")
        if not raw_out:
            continue
        out = dict(raw_out)
        raw_tag = n.get("tag", f"Node-{i+1}")
        tag = raw_tag
        c = 1
        while tag in seen_names:
            c += 1
            tag = f"{raw_tag} ({c})"
        seen_names.add(tag)
        out["tag"] = tag
        outbounds.append(out)
        tags.append(tag)

    cfg: Dict[str, Any] = {
        "outbounds": [
            {
                "type": "selector",
                "tag": "PROXY-AUTO",
                "outbounds": ["AUTO-SELECT"] + tags if tags else ["DIRECT"],
                "default": "AUTO-SELECT" if tags else "DIRECT"
            },
            {
                "type": "urltest",
                "tag": "AUTO-SELECT",
                "outbounds": tags if tags else ["DIRECT"],
                "url": "https://www.google.com/generate_204",
                "interval": "3m"
            }
        ] + outbounds + [
            {"type": "direct", "tag": "DIRECT"},
            {"type": "block", "tag": "BLOCK"}
        ]
    }

    if split_ru:
        cfg["route"] = {
            "rules": [
                {"protocol": "dns", "outbound": "DIRECT"},
                {
                    "geosite": [
                        "category-gov-ru", "yandex", "vk", "mailru", "sberbank", "tinkoff",
                        "avito", "ozon", "wildberries", "rutube", "kinopoisk", "gosuslugi"
                    ],
                    "outbound": "DIRECT"
                },
                {"geoip": ["ru"], "outbound": "DIRECT"},
                {"outbound": "AUTO-SELECT"}
            ],
            "auto_detect_interface": True,
            "final": "AUTO-SELECT"
        }

    return json.dumps(cfg, ensure_ascii=False, indent=2)


def build_base64_sub(nodes: List[Dict[str, Any]]) -> str:
    uris = [n["uri"] for n in nodes]
    raw = "\n".join(uris)
    return base64.b64encode(raw.encode("utf-8")).decode("utf-8")


def build_raw_sub(nodes: List[Dict[str, Any]]) -> str:
    uris = [n["uri"] for n in nodes]
    return "\n".join(uris)


def write_bundle(prefix: str, nodes: List[Dict[str, Any]], is_dir: bool = False) -> None:
    if not nodes:
        return

    if is_dir:
        os.makedirs(prefix, exist_ok=True)
        paths = {
            "base64": os.path.join(prefix, "sub.txt"),
            "raw": os.path.join(prefix, "raw.txt"),
            "clash": os.path.join(prefix, "clash.yaml"),
            "singbox": os.path.join(prefix, "singbox.json"),
            "clash_ru": os.path.join(prefix, "clash-bypass-ru.yaml"),
            "singbox_ru": os.path.join(prefix, "singbox-bypass-ru.json"),
        }
    else:
        os.makedirs(os.path.dirname(prefix), exist_ok=True)
        paths = {
            "base64": f"{prefix}.txt",
            "raw": f"{prefix}-raw.txt",
            "clash": f"{prefix}.yaml",
            "singbox": f"{prefix}.json",
            "clash_ru": f"{prefix}-bypass-ru.yaml",
            "singbox_ru": f"{prefix}-bypass-ru.json",
        }

    writers = [
        (paths["base64"], build_base64_sub(nodes)),
        (paths["raw"], build_raw_sub(nodes)),
        (paths["clash"], build_clash_yaml(nodes, split_ru=False)),
        (paths["singbox"], build_singbox_json(nodes, split_ru=False)),
        (paths["clash_ru"], build_clash_yaml(nodes, split_ru=True)),
        (paths["singbox_ru"], build_singbox_json(nodes, split_ru=True)),
    ]

    for path, content in writers:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)


async def main():
    logger.info("starting build")

    candidates = await fetch_all_sources()
    logger.info(f"collected {len(candidates)} candidates")

    singbox_bin = SINGBOX_BIN
    if not os.path.exists(singbox_bin):
        found = shutil.which("sing-box")
        if found:
            singbox_bin = found
        else:
            logger.error(f"binary not found: {singbox_bin}")
            sys.exit(1)

    alive_nodes = await filter_alive_configs(candidates, singbox_path=singbox_bin, max_concurrent=35)
    logger.info(f"active nodes: {len(alive_nodes)}")

    if not alive_nodes:
        logger.warning("no alive nodes found")
        sys.exit(1)

    for n in alive_nodes:
        n["proto"] = normalize_proto(n.get("proto", ""))

    countries = Counter(n.get("country_code", "").lower() for n in alive_nodes if len(n.get("country_code", "")) == 2)
    protocols = Counter(n.get("proto", "") for n in alive_nodes if n.get("proto"))
    speeds = [n.get("speed_mbps", 0) for n in alive_nodes if n.get("speed_mbps", 0) > 0]

    logger.info(f"countries: {len(countries)}")
    logger.info(f"protocols: {dict(protocols)}")
    if speeds:
        logger.info(f"speed: min={min(speeds):.1f}, avg={sum(speeds)/len(speeds):.1f}, max={max(speeds):.1f}")

    os.makedirs(DIST_DIR, exist_ok=True)
    os.makedirs(os.path.join(DIST_DIR, "country"), exist_ok=True)
    os.makedirs(os.path.join(DIST_DIR, "dpi"), exist_ok=True)
    os.makedirs(os.path.join(DIST_DIR, "proto"), exist_ok=True)

    if os.path.exists(FRONTEND_DIR):
        for item in os.listdir(FRONTEND_DIR):
            s = os.path.join(FRONTEND_DIR, item)
            d = os.path.join(DIST_DIR, item)
            if os.path.isdir(s):
                shutil.copytree(s, d, dirs_exist_ok=True)
            else:
                shutil.copy2(s, d)

    with open(os.path.join(DIST_DIR, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")

    frontend_nodes = []
    for n in alive_nodes:
        proto = n.get("proto", "")
        frontend_nodes.append({
            "uri": n.get("uri"),
            "rtt": n.get("rtt"),
            "speed_mbps": n.get("speed_mbps", 0.0),
            "tag": n.get("tag"),
            "proto": proto,
            "flag": n.get("flag"),
            "country": n.get("country"),
            "country_code": n.get("country_code"),
            "exit_ip": n.get("exit_ip"),
            "server": n.get("server"),
            "server_port": n.get("server_port"),
            "is_reality": n.get("is_reality", False),
            "dpi_resilience": n.get("dpi_resilience", "standard"),
            "is_proxy": proto in PROXY_PROTOS
        })

    with open(os.path.join(DIST_DIR, "nodes.json"), "w", encoding="utf-8") as f:
        json.dump(frontend_nodes, f, ensure_ascii=False, indent=2)

    vpn_nodes = [n for n in alive_nodes if n.get("proto") not in PROXY_PROTOS]
    top100_vpn = vpn_nodes[:100]

    write_bundle(DIST_DIR, top100_vpn, is_dir=True)
    write_bundle(os.path.join(DIST_DIR, "all"), vpn_nodes, is_dir=True)
    write_bundle(os.path.join(DIST_DIR, "proxies"), alive_nodes[:100], is_dir=True)

    reality_nodes = [n for n in alive_nodes if n.get("is_reality")][:100]
    write_bundle(os.path.join(DIST_DIR, "dpi", "reality"), reality_nodes, is_dir=False)

    high_dpi = [n for n in alive_nodes if n.get("dpi_resilience") == "high"][:100]
    write_bundle(os.path.join(DIST_DIR, "dpi", "high"), high_dpi, is_dir=False)

    for proto in protocols:
        p_nodes = [n for n in alive_nodes if n.get("proto") == proto][:100]
        write_bundle(os.path.join(DIST_DIR, "proto", proto), p_nodes, is_dir=False)

    for cc in countries:
        c_nodes = [n for n in vpn_nodes if n.get("country_code", "").lower() == cc][:100]
        if not c_nodes:
            c_nodes = [n for n in alive_nodes if n.get("country_code", "").lower() == cc][:100]
        write_bundle(os.path.join(DIST_DIR, "country", cc), c_nodes, is_dir=False)

    logger.info("build completed")


if __name__ == "__main__":
    asyncio.run(main())
