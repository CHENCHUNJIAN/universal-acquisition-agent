import ipaddress
import socket
from urllib.parse import urlparse

from app.core.config import settings


BLOCKED_HOSTS = {"localhost", "0.0.0.0"}
BLOCKED_IPS = {ipaddress.ip_address("169.254.169.254")}
BLOCKED_NETWORKS = [
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]
ALLOWED_SCHEMES = {"http", "https"}


def _is_blocked_ip(ip: str) -> bool:
    address = ipaddress.ip_address(ip)
    if address in BLOCKED_IPS:
        return True
    return any(address in network for network in BLOCKED_NETWORKS)


def validate_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise ValueError(f"URL scheme is not allowed: {parsed.scheme}")
    if not parsed.hostname:
        raise ValueError("URL hostname is required")
    host = parsed.hostname.lower()
    if host in BLOCKED_HOSTS:
        raise ValueError(f"Host is blocked: {host}")
    if settings.allow_private_networks:
        return
    try:
        addresses = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError(f"Host cannot be resolved: {host}") from exc
    for address in addresses:
        ip = address[4][0]
        if _is_blocked_ip(ip):
            raise ValueError(f"Resolved IP is blocked: {ip}")
