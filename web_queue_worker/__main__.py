"""Локальный интерфейс модели. Python 3.10+, без внешних библиотек."""
import argparse
import csv
import json
import webbrowser
from dataclasses import asdict, fields
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Timer
from .experiments import PRESETS, RESULTS
from .model import Config, simulate
from .input_data import read_arrivals


class Handler(BaseHTTPRequestHandler):
    def send_data(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200):
        self.send_data(status, "application/json; charset=utf-8",
                       json.dumps(data, ensure_ascii=False).encode())

    def do_GET(self):
        if self.path == "/api/presets":
            return self.send_json({"presets": PRESETS, "defaults": asdict(Config())})
        if self.path == "/api/experiments":
            with (RESULTS / "summary.csv").open(newline="", encoding="utf-8") as file:
                return self.send_json(list(csv.DictReader(file)))
        if self.path == "/data/arrival_demo.csv":
            demo = RESULTS.parent / "data" / "arrival_demo.csv"
            return self.send_data(200, "text/csv; charset=utf-8", demo.read_bytes())
        if self.path == "/":
            page = Path(__file__).with_name("web") / "index.html"
            return self.send_data(200, "text/html; charset=utf-8", page.read_bytes())
        filename = self.path.removeprefix("/results/")
        if self.path.startswith("/results/") and filename in {
            "summary.csv", "replications.csv", "baseline.csv", "timeline.csv", "analytical.csv"
        }:
            return self.send_data(200, "text/csv; charset=utf-8", (RESULTS / filename).read_bytes())
        self.send_error(404)

    def do_POST(self):
        if self.path != "/api/run":
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_100_000:
                raise ValueError("Недопустимый размер запроса")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Требуется объект параметров")
            trace_csv = data.pop("arrival_csv", None)
            compare = data.pop("compare", False)
            if type(compare) is not bool:
                raise ValueError("Некорректный режим сравнения")
            types = {f.name: f.type for f in fields(Config)}
            if set(data) - types.keys():
                raise ValueError("Неизвестный параметр")
            for key, value in data.items():
                if types[key] is int and type(value) is not int:
                    raise ValueError(f"{key}: требуется целое число")
                if types[key] is float and type(value) not in (int, float):
                    raise ValueError(f"{key}: требуется число")
            cfg = Config(**data)
            arrivals = read_arrivals(trace_csv, cfg.horizon) if trace_csv is not None else None
            summary, timeline = simulate(cfg, trace=True, arrivals=arrivals)
            reference = None
            if compare:
                base = Config(rate=cfg.rate, seed=cfg.seed, horizon=cfg.horizon)
                reference, _ = simulate(base, arrivals=arrivals)
            result = {"summary": summary, "timeline": timeline, "reference": reference,
                      "inputs": asdict(cfg), "source": "csv" if arrivals is not None else "generator"}
        except (ValueError, TypeError, OverflowError, csv.Error) as error:
            return self.send_json({"error": str(error)}, 400)
        self.send_json(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0, help="0 — выбрать свободный порт")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Модель открывается по адресу {url}. Остановка — Ctrl+C.", flush=True)
        if not args.no_browser:
            Timer(.2, webbrowser.open, args=(url,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
