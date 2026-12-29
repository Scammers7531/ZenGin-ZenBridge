"""Punkt wejścia programu ZenBridge.

  python -m zenbridge            GUI w przeglądarce + interfejs HTTP
  python -m zenbridge serve      tylko interfejs HTTP (dla agentów); pierwsza linia wyjścia to {"url": ..., "token": ...}
  python -m zenbridge stdio      polecenia JSON po jednym w wierszu na stdin, odpowiedzi na stdout
  python -m zenbridge worldbuild --name WYSPA --seed 11 [--plan-only]
                                 cała wyspa z ziarna: plan, budowa w silniku, kontrola i zapis; postęp na stderr, wynik JSON na stdout
"""
import argparse
import json
import sys
import time
import webbrowser

from . import config as config_module, workdir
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


def run_worldbuild(core, name, seed, plan_only):
    say = lambda text: print(text, file=sys.stderr, flush=True)  # noqa: E731
    try:
        core.new_world(name)
        say("planowanie (ok. 2 minuty)")
        plan = core.wb_plan({"type": "island", "seed": seed})
        view = core.wb_plan_view(plan["plan"], name=f"worldbuild-{name}"[:64])
        out = {"plan": plan, "map": view["path"]}
        if plan["problems"]:
            raise ZbError("plan_has_problems", "plan ma problemy; użyj innego ziarna", {"problems": plan["problems"]})
        if not plan_only:
            say("budowa w silniku")
            out["apply"] = core.wb_apply(plan["plan"])
            out["check"] = core.wb_check(plan["plan"])
            out["saved"] = core.save_world(name)["path"]
        print(json.dumps({"ok": True, "result": out}, ensure_ascii=False))
        return 0
    except ZbError as e:
        print(json.dumps({"ok": False, "error": e.to_json()}, ensure_ascii=False))
        return 1
    finally:
        core.shutdown()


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
    parser.add_argument("mode", nargs="?", default="gui", choices=("gui", "serve", "stdio", "worldbuild"))
    parser.add_argument("--port", type=int, default=0, help="port HTTP (domyślnie wolny port)")
    parser.add_argument("--no-browser", action="store_true", help="tryb gui bez otwierania przeglądarki")
    parser.add_argument("--name", help="worldbuild: nazwa nowego świata i zapisu")
    parser.add_argument("--seed", type=int, help="worldbuild: ziarno")
    parser.add_argument("--plan-only", action="store_true", help="worldbuild: tylko plan i mapa, bez gry i zapisu")
    args = parser.parse_args(argv)
    if args.mode == "worldbuild" and (not args.name or args.seed is None):
        parser.error("worldbuild wymaga --name i --seed")
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        config = config_module.load()
        held = workdir.acquire(config.work_dir, args.mode)  # przed Core, które odkłada pliki przerwanej sesji; trwa do końca procesu  # noqa: F841
        core = build_core(config)
    except ZbError as e:
        print(f"zenbridge: {e.message}", file=sys.stderr)
        return 2
    if args.mode == "stdio":
        return run_stdio(core)
    if args.mode == "worldbuild":
        return run_worldbuild(core, args.name, args.seed, args.plan_only)
    return run_http(core, args.port, open_browser=args.mode == "gui" and not args.no_browser)


if __name__ == "__main__":
    sys.exit(main())
