"""Punkt wejścia programu ZenBridge.

  python -m zenbridge            GUI w przeglądarce + interfejs HTTP
  python -m zenbridge serve      tylko interfejs HTTP (dla agentów); pierwsza linia wyjścia to {"url": ..., "token": ...}
  python -m zenbridge stdio      polecenia JSON po jednym w wierszu na stdin, odpowiedzi na stdout
"""
import argparse
import json
import sys
import time
import webbrowser

from . import config as config_module
from .api import Dispatcher
from .core import Core
from .engine_backend import EngineBackend
from .errors import ZbError
from .offline_backend import OfflineBackend
from .server import AppServer


def build_core(config):
    offline = OfflineBackend(config.offline_exe)
    engine = EngineBackend(config.game_dir, config.plugin_dll, config.original_game_dir)
    return Core(config, offline, engine)


def run_stdio(core):
    finished = []
    dispatcher = Dispatcher(core, on_shutdown=lambda: finished.append(True))
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
            except ValueError:
                response = {"ok": False, "error": {"code": "invalid_request", "message": "wiersz nie jest poprawnym JSON", "details": {}}}
            else:
                response = dispatcher.handle(request, client="stdio")
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            if finished:
                break
    finally:
        core.shutdown()
    return 0


def run_http(core, port, open_browser):
    server = None
    dispatcher = Dispatcher(core, on_shutdown=lambda: server.stop())
    server = AppServer(dispatcher, core, port=port)
    print(json.dumps({"url": server.url, "token": server.token}), flush=True)
    if open_browser:
        address = f"{server.url}#token={server.token}"
        print(f"GUI: {address}\nZakończenie: przycisk Zakończ w GUI albo Ctrl+C.", file=sys.stderr, flush=True)
        webbrowser.open(address)
    try:
        server.serve_forever()
        time.sleep(0.3)  # daj odpowiedzi na `shutdown` opuścić gniazdo
    except KeyboardInterrupt:
        pass
    finally:
        core.shutdown()
        server.httpd.server_close()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="zenbridge", description="Edytor światów Gothic II dla agentów AI")
    parser.add_argument("mode", nargs="?", default="gui", choices=("gui", "serve", "stdio"))
    parser.add_argument("--port", type=int, default=0, help="port HTTP (domyślnie wolny port)")
    parser.add_argument("--no-browser", action="store_true", help="tryb gui bez otwierania przeglądarki")
    args = parser.parse_args(argv)
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        core = build_core(config_module.load())
    except ZbError as e:
        print(f"zenbridge: {e.message}", file=sys.stderr)
        return 2
    if args.mode == "stdio":
        return run_stdio(core)
    return run_http(core, args.port, open_browser=args.mode == "gui" and not args.no_browser)


if __name__ == "__main__":
    sys.exit(main())
