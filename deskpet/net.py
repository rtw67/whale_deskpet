# -*- coding: utf-8 -*-
"""给扩展用的 HTTPS GET：可以走代理（socks5 / http），只用标准库。

    from deskpet import net
    raw = net.get_bytes(url, proxy, headers={"Referer": ...})
    data = net.get_json(url, proxy)

proxy 是代理地址（socks5 或 http 开头的 URL），空就直连；socks5 只支持无认证。
证书只信系统根证书库（Windows ROOT）：有些机器的中间证书库里有过期的交叉证书，
默认上下文会选到它导致握手失败；只信根证书就绕开了。
出错抛 net.ERRORS 里的异常（调用方 except net.ERRORS 即可）。
"""

import http.client
import json
import socket
import ssl
import time
import urllib.parse

UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
ERRORS = (OSError, ValueError, KeyError, IndexError, TypeError, http.client.HTTPException)
_ctx = []


def _ssl_ctx():
    """建一次就够，枚举证书库挺慢。"""
    if not _ctx:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        try:
            ders = [d for d, e, _ in ssl.enum_certificates("ROOT") if e == "x509_asn"]
            ctx.load_verify_locations(cadata=b"".join(ders))
        except (AttributeError, ssl.SSLError):                     # 非 Windows
            ctx = ssl.create_default_context()
        _ctx.append(ctx)
    return _ctx[0]


def _socks5(host, port, target, tport, timeout):
    s = socket.create_connection((host, port), timeout=timeout)
    try:
        s.sendall(b"\x05\x01\x00")
        if s.recv(2) != b"\x05\x00":
            raise OSError("代理不接受无认证连接")
        h = target.encode("idna")
        s.sendall(b"\x05\x01\x00\x03" + bytes([len(h)]) + h + tport.to_bytes(2, "big"))
        head = s.recv(4)
        if head[1] != 0:
            raise OSError("代理连不上 %s（%d）" % (target, head[1]))
        n = {1: 4, 4: 16}.get(head[3])
        left = (n if n else s.recv(1)[0]) + 2
        while left:
            left -= len(s.recv(left))
        return s
    except Exception:
        s.close()
        raise


def _get_once(url, proxy, headers, timeout):
    u = urllib.parse.urlsplit(url)
    path = u.path + ("?" + u.query if u.query else "")
    ctx = _ssl_ctx()
    p = urllib.parse.urlsplit(proxy) if proxy else None
    if p and p.scheme.startswith("socks5"):
        conn = http.client.HTTPSConnection(u.hostname, 443, timeout=timeout, context=ctx)
        conn.sock = ctx.wrap_socket(_socks5(p.hostname, p.port or 1080, u.hostname, 443, timeout),
                                    server_hostname=u.hostname)
    elif p:
        conn = http.client.HTTPSConnection(p.hostname, p.port or 8080, timeout=timeout, context=ctx)
        conn.set_tunnel(u.hostname, 443)
    else:
        conn = http.client.HTTPSConnection(u.hostname, 443, timeout=timeout, context=ctx)
    try:
        conn.request("GET", path, headers=dict(UA, **(headers or {})))
        r = conn.getresponse()
        raw = r.read()
        if r.status != 200:
            raise OSError("接口返回 %d" % r.status)
        return raw
    finally:
        conn.close()


def get_bytes(url, proxy="", headers=None, timeout=10, retry=True):
    """GET 一个 https 地址，返回 bytes。retry=True 时失败隔一秒再试一次（代理偶尔抽风）。"""
    try:
        return _get_once(url, proxy, headers, timeout)
    except (OSError, http.client.HTTPException):
        if not retry:
            raise
        time.sleep(1)
        return _get_once(url, proxy, headers, timeout)


def get_json(url, proxy="", headers=None, timeout=10, retry=True):
    return json.loads(get_bytes(url, proxy, headers, timeout, retry).decode("utf-8", "replace"))
