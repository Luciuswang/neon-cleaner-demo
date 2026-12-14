"""Temporary private-subnet sharing for a Riverfall release folder (Python 3.10+)."""

import argparse
import http.client
import importlib
import ipaddress
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


ROOT = Path(__file__).resolve().parent
PACKAGES = {
    "Riverfall-Android-arm64.apk": ("安卓 ARM64", "application/vnd.android.package-archive"),
    "Riverfall-Windows-x64.zip": ("Windows x64", "application/zip"),
}
PRIVATE = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
LIFETIME = 20 * 60


def choose_interface():
    script = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$rows = @(foreach ($c in Get-NetIPConfiguration) {
    if ($c.NetAdapter.Status -eq 'Up' -and $c.IPv4DefaultGateway.NextHop) {
        foreach ($a in $c.IPv4Address) {
            if ($a.AddressState -eq 'Preferred' -and !$a.SkipAsSource) {
                [pscustomobject]@{name=$c.InterfaceAlias; ip=$a.IPAddress; prefix=$a.PrefixLength}
            }
        }
    }
})
ConvertTo-Json -InputObject $rows -Compress
"""
    output = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        encoding="utf-8-sig", timeout=30,
    )
    choices = []
    for row in json.loads(output):
        addr = ipaddress.IPv4Interface(f"{row['ip']}/{row['prefix']}")
        if any(addr.network.subnet_of(block) for block in PRIVATE):
            choices.append((row["name"], addr))
    if not choices:
        raise RuntimeError("未找到带网关的私有 IPv4 网卡。请连接可信局域网后重试。")
    for number, (name, addr) in enumerate(choices, 1):
        print(f"  {number}. {name}  {addr}")
    if len(choices) == 1:
        return choices[0][1]
    while True:
        value = input("请选择与队友在同一局域网的网卡编号，按回车取消共享 ").strip()
        if not value:
            raise SystemExit(0)
        if value in {str(i) for i in range(1, len(choices) + 1)}:
            return choices[int(value) - 1][1]


def package_size(name):
    info = (ROOT / name).lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_size == 0
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f"需要非空的普通安装包文件，不能使用链接或目录。请检查 {name}")
    return info.st_size


def page(content):
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>Riverfall · 4v4</title>
<style>
body{{margin:8vh auto;padding:0 22px;max-width:32rem;font:17px/1.6 system-ui;
background:#102128;color:#ecfbff;overflow-wrap:anywhere}}
a{{display:block;padding:16px;margin:14px 0;background:#86efd0;color:#08251f;
text-decoration:none;border-radius:10px;font-weight:bold}}
svg{{display:block;background:white;width:100%;max-width:330px;height:auto}}
</style><body><h1>Riverfall · 4v4</h1>{content}</body></html>"""


class Downloads(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Keep bearer URLs out of request logs.

    def do_HEAD(self):
        self.do_GET()

    def headers_for(self, mime, length, name=None):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        if name:
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.end_headers()

    def do_GET(self):
        server = self.server
        if time.monotonic() >= server.deadline:
            return self.send_error(404)
        if self.path == server.base:
            self.headers_for("text/html; charset=utf-8", len(server.landing))
            if self.command == "GET":
                self.wfile.write(server.landing)
            return
        name = server.routes.get(self.path)
        if not name:
            return self.send_error(404)
        try:
            size = package_size(name)
            stream = (ROOT / name).open("rb")
        except (OSError, ValueError):
            return self.send_error(404)
        with stream:
            self.headers_for(PACKAGES[name][1], size, name)
            if self.command == "GET":
                try:
                    shutil.copyfileobj(stream, self.wfile, 256 * 1024)
                except (ConnectionError, TimeoutError):
                    pass


class Share(ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, interface):
        self.network = interface.network
        self.base = "/" + secrets.token_urlsafe(32) + "/"
        self.routes = {self.base + name: name for name in PACKAGES}
        links = "".join(
            f'<a href="{name}">{label} · {Path(name).suffix.upper()[1:]}'
            f' · {package_size(name) / 1048576:.1f} MiB</a>'
            for name, (label, _) in PACKAGES.items()
        )
        self.landing = page(
            "<p>请选择设备下载安装包。请保持连接当前局域网，分享开启 20 分钟后链接失效。</p>"
            + links + "<p>安卓请打开 APK 安装。Windows 请先完整解压，再运行游戏。</p>"
            "<p>仅供队友使用，请勿转发链接。下载中断时，请联系分享者重新开启。</p>"
        ).encode("utf-8")
        self.deadline = time.monotonic() + LIFETIME
        super().__init__((str(interface.ip), 0), Downloads)

    def verify_request(self, request, client_address):
        request.settimeout(30)
        return ipaddress.IPv4Address(client_address[0]) in self.network


def show_invite(url, directory):
    qr = ""
    tools = ROOT / "share-tools"
    if tools.is_dir():
        sys.path.insert(0, str(tools))
        try:
            segno = importlib.import_module("segno")
            qr = segno.make(url, micro=False).svg_inline(scale=6)
        except (ImportError, AttributeError, ValueError, OSError):
            pass
        finally:
            sys.path.pop(0)
    invite = Path(directory) / "Riverfall.html"
    invite.write_text(page(
        "<p>让队友连接同一可信局域网，" + ("用手机扫码或" if qr else "")
        + "在浏览器打开以下链接。</p>" + qr + f"<p>{url}</p>"
        "<p>HTTP 传输未加密。请勿公开二维码或链接。保持控制台开启，"
        "20 分钟后自动停止。关闭控制台会立即中断下载。</p>"
    ), encoding="utf-8")
    try:
        os.startfile(invite.as_uri())
    except OSError:
        print("无法打开本地说明页，请使用控制台中的链接。")


def self_test():
    with Share(ipaddress.IPv4Interface("127.0.0.1/32")) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            def check(method, path, status, name=None):
                conn = http.client.HTTPConnection(*server.server_address, timeout=5)
                try:
                    conn.request(method, path)
                    response = conn.getresponse()
                    if response.status != status:
                        raise RuntimeError(f"{method} {name or 'page'} HTTP {response.status}")
                    body = response.read()
                    if name:
                        expected = {
                            "Content-Type": PACKAGES[name][1],
                            "Content-Length": str(package_size(name)),
                            "Content-Disposition": f'attachment; filename="{name}"',
                        }
                        if body or any(response.getheader(k) != v for k, v in expected.items()):
                            raise RuntimeError(f"HEAD 校验失败 {name}")
                    elif status == 200 and any(n.encode() not in body for n in PACKAGES):
                        raise RuntimeError("下载页缺少安装包链接")
                finally:
                    conn.close()

            check("GET", server.base, 200)
            for route, name in server.routes.items():
                check("HEAD", route, 200, name)
                check("HEAD", "/invalid/" + name, 404)
            check("GET", "/", 404)
            check("GET", server.base + "Share-Riverfall.py", 404)
        finally:
            server.shutdown()
            worker.join()
    print("Self-test OK")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    if parser.parse_args().self_test:
        return self_test()
    print("仅在可信的私有局域网中分享。HTTP 传输未加密。")
    interface = choose_interface()
    with tempfile.TemporaryDirectory() as directory, Share(interface) as server:
        url = f"http://{interface.ip}:{server.server_port}{server.base}"
        print(f"仅限 {interface.network} 内的队友访问\n{url}")
        print("请保持窗口开启。20 分钟后自动停止，按 Ctrl+C 可提前结束。")
        show_invite(url, directory)
        server.timeout = 0.5
        while time.monotonic() < server.deadline:
            server.handle_request()
    print("分享已结束。")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n分享已取消或停止。")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f"无法分享，请检查安装包与网络。{exc}")
