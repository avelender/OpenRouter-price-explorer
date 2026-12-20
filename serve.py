#!/usr/bin/env python3
"""Маленький статический сервер для orcache. Только stdlib, без зависимостей.

    python3 serve.py              # обновляет цены и запускает 0.0.0.0:8000
    python3 serve.py --port 8080
    python3 serve.py --host 127.0.0.1
    python3 serve.py --no-update  # без обновления, сразу с текущим data.js

Остановка — Ctrl+C. Обновление данных происходит при каждом запуске сервера.

Отдаёт файлы из папки рядом с этим скриптом: index.html, data.js, ...
"""
import argparse
import http.server
import os
import socket
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=HERE, **kwargs)

    def end_headers(self):
        # чтобы правки data.js/index.html подхватывались без Ctrl+F5
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("[orcache] %s %s\n" % (self.address_string(), fmt % args))


def lan_ip():
    """Адрес этой машины в локальной сети (без внешних запросов)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def update_data():
    """Запускает fetch.py и build_data.py. При ошибке оставляет текущие данные."""
    for script in ("fetch.py", "build_data.py"):
        print("[orcache] обновление данных: %s" % script, flush=True)
        r = subprocess.run([sys.executable, os.path.join(HERE, script)], cwd=HERE)
        if r.returncode != 0:
            print(
                "[orcache] %s завершился с кодом %d — остаюсь на текущих данных"
                % (script, r.returncode),
                file=sys.stderr,
                flush=True,
            )
            return False
    return True


def main():
    ap = argparse.ArgumentParser(description="orcache — локальный веб-сервер")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument(
        "--no-update",
        action="store_true",
        help="не обновлять данные при запуске (сразу использовать текущие data.js)",
    )
    a = ap.parse_args()

    if not a.no_update:
        try:
            update_data()
        except KeyboardInterrupt:
            print("\nобновление прервано")
            return

    try:
        srv = http.server.ThreadingHTTPServer((a.host, a.port), Handler)
    except OSError as e:
        sys.exit("Не могу занять %s:%s — %s" % (a.host, a.port, e))

    print("orcache: http://%s:%d/   (bind %s:%d)" % (lan_ip(), a.port, a.host, a.port))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nпока")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
