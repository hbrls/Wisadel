import ipaddress
import json
from dataclasses import dataclass

import qrcode
from PySide6.QtNetwork import QAbstractSocket, QNetworkInterface


@dataclass(frozen=True, slots=True)
class ConnectionDetails:
    base_url: str | None
    payload: str | None
    message: str
    candidates: tuple[str, ...]


def unavailable_connection(message: str) -> ConnectionDetails:
    return ConnectionDetails(None, None, message, ())


def _interface_priority(interface) -> tuple[int, str]:
    name = interface.name().lower()
    description = interface.humanReadableName().lower()
    virtual_prefixes = (
        "utun",
        "ipsec",
        "ppp",
        "tun",
        "tap",
        "bridge",
        "vboxnet",
        "vmnet",
        "docker",
        "awdl",
        "llw",
        "anpi",
    )
    if name.startswith(virtual_prefixes):
        return 100, name
    if name.startswith("en") or "wi-fi" in description or "wifi" in description or "ethernet" in description:
        return 0, name
    return 50, name


def discover_connection(port: int | None) -> ConnectionDetails:
    if port is None:
        return unavailable_connection("HTTP 服务尚未就绪，暂无可用端口")

    candidates = []
    for interface in QNetworkInterface.allInterfaces():
        flags = interface.flags()
        if not flags & QNetworkInterface.InterfaceFlag.IsUp:
            continue
        if not flags & QNetworkInterface.InterfaceFlag.IsRunning:
            continue
        if flags & QNetworkInterface.InterfaceFlag.IsLoopBack:
            continue

        priority = _interface_priority(interface)
        for entry in interface.addressEntries():
            host = entry.ip()
            if host.protocol() != QAbstractSocket.NetworkLayerProtocol.IPv4Protocol:
                continue
            try:
                address = ipaddress.ip_address(host.toString())
            except ValueError:
                continue
            if not isinstance(address, ipaddress.IPv4Address):
                continue
            if address.is_loopback or address.is_unspecified or address.is_link_local or address.is_multicast:
                continue
            candidates.append((priority[0], priority[1], int(address), interface.name(), str(address)))

    if not candidates:
        return unavailable_connection("未发现活动网卡上的可用局域网 IPv4 地址")

    candidates.sort(key=lambda item: item[:3])
    diagnostics = tuple(f"{item[3]}: {item[4]}" for item in candidates)
    selected = candidates[0]
    base_url = f"http://{selected[4]}:{port}"
    payload = json.dumps(
        {"type": "typemore.connect", "payload": {"baseUrl": base_url}},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    message = "已自动选择局域网地址；请以手机实际连通结果为准"
    return ConnectionDetails(base_url, payload, message, diagnostics)


def build_qr_matrix(payload: str) -> list[list[bool]]:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=1,
        border=4,
    )
    qr.add_data(payload.encode("utf-8"))
    qr.make(fit=True)
    return qr.get_matrix()
