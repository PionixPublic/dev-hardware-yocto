# SPDX-License-Identifier: MIT
"""Serve the evcc optimizer's charge-schedule endpoint on loopback only."""

import json
import logging
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from optimizer.optimizer import (
    BatteryConfig, CircuitConfig, GridConfig, OptimizationStrategy,
    Optimizer, TimeSeriesData, UncertaintyConfig,
    CHARGING_STRATEGIES, DISCHARGING_STRATEGIES,
)


def schedule(data):
    strategy = OptimizationStrategy(**{
        "charging_strategy": "none", "discharging_strategy": "none",
        **data.get("strategy", {}),
    })
    if (strategy.charging_strategy not in CHARGING_STRATEGIES
            or strategy.discharging_strategy not in DISCHARGING_STRATEGIES):
        raise ValueError("unsupported strategy")
    grid = GridConfig(**{
        "p_max_imp": None, "p_max_exp": None, "prc_p_exc_imp": None,
        **data.get("grid", {}),
    })
    series = TimeSeriesData(**data["time_series"])
    steps = len(series.dt)
    if not 1 <= steps <= 672 or any(len(v) != steps for v in vars(series).values()):
        raise ValueError("invalid forecast length")
    if not 1 <= len(data["batteries"]) <= 16:
        raise ValueError("invalid battery count")
    batteries = []
    for item in data["batteries"]:
        battery = BatteryConfig(**{
            "charge_from_grid": False, "discharge_to_grid": False,
            "s_capacity": item["s_max"], **item,
        })
        if any(v is not None and len(v) != steps
               for v in (battery.p_demand, battery.s_goal, battery.s_cap)):
            raise ValueError("battery and forecast lengths differ")
        batteries.append(battery)
    optimizer = Optimizer(
        strategy, grid, batteries, series,
        eta_c=data.get("eta_c", 0.95), eta_d=data.get("eta_d", 0.95),
        uncertainty=UncertaintyConfig(**(data.get("uncertainty") or {})),
        circuits=[CircuitConfig(**c) for c in data.get("circuits", [])],
    )
    start = time.monotonic()
    result = optimizer.solve()
    print(f"{result['status']}: {steps} steps, {len(batteries)} batteries, "
          f"{time.monotonic() - start:.2f}s", flush=True)
    return result


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def reply(self, status, result):
        body = json.dumps(result, default=lambda value: value.item(), allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.reply(200, {"status": "healthy"})
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/optimize/charge-schedule":
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 1024 * 1024:
                return self.send_error(413)
            data = json.loads(self.rfile.read(length))
            self.reply(200, schedule(data))
        except (ValueError, KeyError, TypeError) as error:
            self.reply(400, {"message": str(error)})
        except Exception:
            logging.exception("Scheduling failed")
            self.reply(500, {"message": "Scheduling failed"})


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 7050), Handler) as server:
        server.serve_forever()
