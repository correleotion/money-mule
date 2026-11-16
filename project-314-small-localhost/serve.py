"""Serve the packaged HI-Small dashboard locally; Python 3, no dependencies."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import socket
from pathlib import Path
import webbrowser


def lan_addresses():
    addresses = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('8.8.8.8', 80))
            addresses.append(sock.getsockname()[0])
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith('127.') and ip not in addresses:
                addresses.append(ip)
    except OSError:
        pass
    return addresses


def main():
    parser = argparse.ArgumentParser(description='Project 314 local dashboard')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--host', default='127.0.0.1',
                        help='Bind address. Use 0.0.0.0 to open from iPad/phone on the same Wi-Fi')
    parser.add_argument('--lan', action='store_true',
                        help='Shortcut for --host 0.0.0.0 and print the Wi-Fi URL')
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    host = '0.0.0.0' if args.lan else args.host
    root = Path(__file__).resolve().parent
    handler = partial(SimpleHTTPRequestHandler, directory=str(root))
    try:
        server = ThreadingHTTPServer((host, args.port), handler)
    except OSError as error:
        print(f'Cannot start port {args.port}: {error}')
        print('Try: python3 serve.py --port 8766')
        return 1
    local_url = f'http://localhost:{args.port}/'
    print(f'Project 314 - HI-Small dashboard\nOpen on this Mac: {local_url}', flush=True)
    if host == '0.0.0.0':
        ips = lan_addresses()
        if ips:
            print('Open on iPad/phone (same Wi-Fi):')
            for ip in ips:
                print(f'  http://{ip}:{args.port}/')
        else:
            print('Could not detect Wi-Fi IP. Check System Settings → Network, then open http://<ip>:%s/' % args.port)
        print('If the iPad cannot connect, allow Python in macOS Firewall.', flush=True)
    if not args.no_browser:
        webbrowser.open(local_url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nServer stopped.')
    finally:
        server.server_close()
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
