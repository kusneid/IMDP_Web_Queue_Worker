"""Дискретно-событийная модель. Все времена выражены в секундах."""
from collections import deque
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from random import Random

EVENT_PRIORITY = {"worker": 0, "front": 1, "cdn": 2, "in": 3}


@dataclass(frozen=True)
class Config:
    rate: float = 8
    workers: int = 3
    capacity: int = 10
    mean: float = 3
    horizon: int = 3600
    seed: int = 1
    front_channels: int = 2
    front_capacity: int = 8
    static_share: float = .30
    hit_probability: float = .70
    heavy_share: float = .15
    loss_probability: float = .01

    def __post_init__(self):
        if not (0 < self.rate <= 30 and 1 <= self.workers <= 20
                and 0 <= self.capacity <= 100 and 0 < self.mean <= 30
                and 1 <= self.horizon <= 7200 and 0 <= self.seed < 2**32
                and 1 <= self.front_channels <= 20
                and 0 <= self.front_capacity <= 100
                and all(0 <= p <= 1 for p in (self.static_share, self.hit_probability,
                                              self.heavy_share, self.loss_probability))):
            raise ValueError("Параметры вне допустимого диапазона")


def simulate(cfg, trace=False, arrivals=None):
    # Отдельные потоки сохраняют входные запросы при смене числа воркеров.
    arrival, route, cdn, front, job, service = [
        Random(cfg.seed * 8 + i) for i in range(6)
    ]
    events, order = [], count()
    queues = {"front": deque(), "worker": deque()}
    busy = {"front": 0, "worker": 0, "cdn": 0}
    limits = {"front": cfg.front_channels, "worker": cfg.workers}
    totals = dict.fromkeys(("arrivals", "static", "dynamic", "cdn_done",
                           "front_done", "front_rejected", "heavy", "lost",
                           "queue_rejected", "worker_done", "cache_hit", "cache_miss"), 0)
    response = dict.fromkeys(busy, 0.0)
    area = dict.fromkeys(queues, 0.0)
    queue_area = dict.fromkeys(queues, 0.0)
    timeline = []
    now = 0.0

    def schedule(t, kind, created):
        heappush(events, (t, EVENT_PRIORITY[kind], next(order), kind, created))

    def start(kind, created):
        busy[kind] += 1
        if kind == "front":
            hit = front.random() < cfg.hit_probability
            totals["cache_hit" if hit else "cache_miss"] += 1
            delay = front.uniform(.1, .3) if hit else front.uniform(.3, .5)
        elif kind == "worker":
            delay = service.uniform(cfg.mean / 3, 5 * cfg.mean / 3)
        else:
            delay = cdn.uniform(.01, .03)
        schedule(now + delay, kind, created)

    def integrate(target):
        nonlocal now
        for kind in queues:
            area[kind] += busy[kind] * (target - now)
            queue_area[kind] += len(queues[kind]) * (target - now)
        now = target

    def snapshot(t):
        return {"time": t, **totals, **{k + "_busy": v for k, v in busy.items()},
                **{k + "_queue": len(q) for k, q in queues.items()}}

    def offer(kind, created, capacity, rejected):
        if busy[kind] < limits[kind] and now < cfg.horizon:
            start(kind, created)
        elif len(queues[kind]) < capacity:
            queues[kind].append(created)
        else:
            totals[rejected] += 1

    arrival_times = iter(arrivals) if arrivals is not None else None

    def next_arrival():
        t = (next(arrival_times, None) if arrival_times is not None
             else now + arrival.expovariate(cfg.rate))
        if t is not None and t < cfg.horizon:
            schedule(t, "in", 0)

    next_arrival()
    if trace:
        timeline.append(snapshot(0))
    tick = 10
    while events and events[0][0] <= cfg.horizon:
        t, _, _, kind, created = heappop(events)
        if trace:
            while tick < t:
                timeline.append(snapshot(tick))
                tick += 10
        integrate(t)
        if kind == "in":
            if t >= cfg.horizon:
                continue
            totals["arrivals"] += 1
            if route.random() < cfg.static_share:
                totals["static"] += 1
                start("cdn", t)
            else:
                totals["dynamic"] += 1
                offer("front", t, cfg.front_capacity, "front_rejected")
            next_arrival()
            continue

        busy[kind] -= 1
        totals[kind + "_done"] += 1
        response[kind] += t - created
        if kind == "front" and job.random() < cfg.heavy_share:
            totals["heavy"] += 1
            if job.random() < cfg.loss_probability:
                totals["lost"] += 1
            else:
                offer("worker", created, cfg.capacity, "queue_rejected")
        if kind in queues and queues[kind] and t < cfg.horizon:
            start(kind, queues[kind].popleft())

    integrate(cfg.horizon)
    if trace:
        while tick < cfg.horizon:
            timeline.append(snapshot(tick))
            tick += 10
        timeline.append(snapshot(cfg.horizon))

    final = snapshot(cfg.horizon)
    if not (final["arrivals"] == final["static"] + final["dynamic"]
            and final["static"] == final["cdn_done"] + final["cdn_busy"]
            and final["dynamic"] == final["front_done"] + final["front_rejected"]
            + final["front_busy"] + final["front_queue"]
            and final["cache_hit"] + final["cache_miss"] == final["front_done"] + final["front_busy"]
            and 0 <= final["front_queue"] <= cfg.front_capacity
            and 0 <= final["worker_queue"] <= cfg.capacity
            and all(0 <= busy[k] <= limits[k] for k in limits)
            and final["heavy"] == final["lost"] + final["queue_rejected"]
            + final["worker_done"] + final["worker_busy"] + final["worker_queue"]):
        raise RuntimeError("Нарушен баланс запросов или сообщений")

    def ratio(a, b):
        return a / b if b else 0.0

    return {**final,
            **{k + "_response": ratio(v, totals[k + "_done"]) for k, v in response.items()},
            **{k + "_util": area[k] / (limits[k] * now) for k in queues},
            **{k + "_queue_mean": queue_area[k] / now for k in queues},
            "front_loss": ratio(totals["front_rejected"], totals["dynamic"]),
            "queue_loss": ratio(totals["queue_rejected"], totals["heavy"] - totals["lost"]),
            "message_loss": ratio(totals["lost"], totals["heavy"]),
            "cache_hit_rate": ratio(totals["cache_hit"], totals["cache_hit"] + totals["cache_miss"]),
            "background_per_s": totals["worker_done"] / now}, timeline
