"""Reproduce the two discrete-event experiments and export the measured data."""

import csv
import heapq
import json
import math
import random
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from statistics import mean, stdev


HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
PREVIOUS = HERE.parent
LAB1 = json.loads((PREVIOUS / "lab1/data/results.json").read_text(encoding="utf-8"))
LAB2 = json.loads((PREVIOUS / "lab2/data/results.json").read_text(encoding="utf-8"))
with (PREVIOUS / "lab1/data/measurements.csv").open(encoding="utf-8", newline="") as source:
    TRACE = tuple(float(row["x"]) for row in csv.DictReader(source))


@dataclass(frozen=True)
class Case:
    arrival: str
    interval: float
    means: tuple
    servers: tuple
    buffers: tuple
    service: tuple
    population: int = 0
    split: bool = False


def hyper_parameters(cv):
    p = (1 + math.sqrt((cv * cv - 1) / (cv * cv + 1))) / 2
    return p, 1 / (2 * p), 1 / (2 * (1 - p))


def sampler(kind, average, rng, offset=0):
    if kind == "exp":
        return lambda: rng.expovariate(1 / average)
    if kind == "erlang":
        return lambda: rng.gammavariate(2, average / 2)
    if kind.startswith("h") and kind != "hypo":
        p, fast, slow = hyper_parameters(float(kind[1:]))
        return lambda: rng.expovariate(1 / (average * (fast if rng.random() < p else slow)))
    if kind == "trace":
        intervals = TRACE[offset:] + TRACE[:offset]
        return iter_trace(intervals).__next__
    if kind == "hypo":
        rates = LAB1["rate_a"], LAB1["rate_a"], LAB1["rate_b"]
        return lambda: sum(rng.expovariate(rate) for rate in rates)
    if kind == "uniform":
        return lambda: rng.uniform(0, 2 * average)
    if kind == "det":
        return lambda: average
    raise ValueError(kind)


def iter_trace(intervals):
    while True:
        yield from intervals


@dataclass
class Job:
    born: float
    waiting: float = 0
    queued: float = 0
    visit_wait: float = 0


@dataclass
class Moments:
    count: int = 0
    total: float = 0
    square: float = 0

    def add(self, x):
        self.count += 1
        self.total += x
        self.square += x * x

    def summary(self, suffix):
        if not self.count:
            return {suffix: 0, f"sd_{suffix}": 0, f"cv_{suffix}": 0}
        avg = self.total / self.count
        sd = math.sqrt(max(0, self.square / self.count - avg * avg))
        return {suffix: avg, f"sd_{suffix}": sd, f"cv_{suffix}": sd / avg if avg else 0}


@dataclass
class DelayStats:
    w: Moments = field(default_factory=Moments)
    u: Moments = field(default_factory=Moments)
    samples: list | None = None

    def add(self, wait, duration):
        self.w.add(wait)
        self.u.add(duration)
        if self.samples is not None:
            self.samples.append((wait, duration))


@dataclass
class Node:
    servers: int
    buffer: int | None
    service: object
    busy: int = 0
    queue: deque = field(default_factory=deque)
    last: float = 0
    area_queue: float = 0
    area_busy: float = 0
    timing: DelayStats = field(default_factory=DelayStats)

    def integrate(self, t):
        dt = t - self.last
        self.area_queue += dt * len(self.queue)
        self.area_busy += dt * self.busy
        self.last = t


def simulate(case, seed, warmup, checkpoints, collect=False):
    """Count outcomes at departures and refusals, or at the marked network exit."""
    events = []
    serial = 0
    streams = [random.Random(seed * 101 + i) for i in range(7)]
    gaps = sampler(case.arrival, case.interval, streams[0], seed % len(TRACE))
    route = streams[1].random
    nodes = [Node(k, e, sampler(law, b, streams[i + 2])) for i, (k, e, law, b)
             in enumerate(zip(case.servers, case.buffers, case.service, case.means))]
    network = len(nodes) == 4
    start_time = 0.0
    lost = 0
    outcomes = 0
    timing = DelayStats(samples=[] if collect else None)
    if collect:
        for node in nodes:
            node.timing.samples = []

    def schedule(t, i, job):
        nonlocal serial
        serial += 1
        # A service completion precedes a new arrival at the same model time.
        heapq.heappush(events, (t, i < 0, serial, i, job))

    def start(t, i, node, job):
        node.busy += 1
        job.visit_wait = t - job.queued
        job.waiting += job.visit_wait
        schedule(t + node.service(), i, job)

    def admit(t, i, job):
        node = nodes[i]
        if node.buffer is not None and node.busy + len(node.queue) >= node.servers + node.buffer:
            return False
        node.integrate(t)
        job.queued = t
        if node.busy < node.servers:
            start(t, i, node, job)
        else:
            node.queue.append(job)
        return True

    if case.population:
        for _ in range(case.population):
            admit(0, 0, Job(0))
    else:
        schedule(gaps(), -1, None)

    def snapshot(t):
        duration = t - start_time
        row = {"time": duration, "lost": lost, "pi": lost / (lost + timing.u.count),
               "x": timing.u.count / duration, **timing.w.summary("w"),
               **timing.u.summary("u")}
        queue_areas = []
        busy_areas = []
        for i, node in enumerate(nodes, 1):
            node.integrate(t)
            queue_areas.append(node.area_queue)
            busy_areas.append(node.area_busy)
            row.update({f"rho{i}": node.area_busy / (duration * node.servers),
                        f"l{i}": node.area_queue / duration,
                        f"m{i}": (node.area_queue + node.area_busy) / duration,
                        f"x{i}": node.timing.u.count / duration})
            for key, value in (node.timing.w.summary("w") | node.timing.u.summary("u")).items():
                row[f"{key}{i}"] = value
        row["rho"] = sum(busy_areas) / (duration * sum(case.servers))
        row["l"] = sum(queue_areas) / duration
        row["m"] = (sum(queue_areas) + sum(busy_areas)) / duration
        return row

    targets = iter(checkpoints)
    target = next(targets)
    rows = []
    while events:
        t, _, _, i, job = heapq.heappop(events)
        finished = False
        if i < 0:
            schedule(t + gaps(), -1, None)
            destination = int(route() >= 0.7) if case.split else 0
            if not admit(t, destination, Job(t)):
                lost += 1
                finished = True
        else:
            node = nodes[i]
            node.integrate(t)
            node.busy -= 1
            node.timing.add(job.visit_wait, t - job.queued)
            if node.queue:
                start(t, i, node, node.queue.popleft())
            if network and i > 0:
                admit(t, 0, job)
                continue
            if network:
                draw = route()
                if draw >= 0.2:
                    admit(t, 1 if draw < 0.7 else 2 if draw < 0.8 else 3, job)
                    continue
            timing.add(job.waiting, t - job.born)
            if case.population:
                admit(t, 0, Job(t))
            finished = True
        if not finished:
            continue
        outcomes += 1
        if outcomes == warmup:
            start_time = t
            lost = 0
            timing = DelayStats(samples=[] if collect else None)
            for node in nodes:
                node.last = t
                node.area_queue = node.area_busy = 0
                node.timing = DelayStats(samples=[] if collect else None)
        if outcomes == warmup + target:
            rows.append(snapshot(t))
            target = next(targets, None)
            if target is None:
                return rows, [timing.samples] + [node.timing.samples for node in nodes]
    raise RuntimeError("Event list exhausted")


def replicates(case, warmup, count, reps=5, collect=False):
    rows = []
    samples = None
    for i in range(reps):
        result, raw = simulate(case, 263 + 37 * i, warmup, (count,), collect and i == 0)
        rows.append(result[0])
        if i == 0:
            samples = raw
    row = average_rows(rows)
    row.update(count=count, warmup=warmup, replicates=reps,
               losses_total=sum(r["lost"] for r in rows))
    return row, samples


def average_rows(rows):
    row = {key: mean(r[key] for r in rows) for key in rows[0]}
    # Student two-sided 95% intervals for independently seeded run means.
    critical = {4: 3.182446, 5: 2.776445, 6: 2.570582, 16: 2.131450}[len(rows)]
    for key in ("w", "u", "pi", "x", "rho"):
        row[f"ci_{key}"] = critical * stdev(r[key] for r in rows) / math.sqrt(len(rows))
    return row


def add(rows, case, *, warm=5_000, count=30_000, reps=5, collect=False, **parameters):
    row, samples = replicates(case, warm, count, reps=reps, collect=collect)
    rows.append(parameters | row)
    return row, samples


def save(name, rows):
    with (DATA / f"{name}.csv").open("w", encoding="utf-8", newline="") as output:
        fields = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def split_case(load, arrival="exp", service=("h2.6", "exp"), buffers=(0, 2)):
    a = LAB1["mean"]
    b = load * a / 0.7
    return Case(arrival, a, (b, b), (1, 1), buffers, service, split=True)


def transient(rows):
    checkpoints = (10, 50, 100, 200, 300, 600, 1000, 2000, 5000, 10000, 20000, 40000, 80000)
    for load in (0.1, 0.3, 0.5, 0.7, 0.9):
        for arrival in (("exp", "trace", "hypo") if load in (0.5, 0.9) else ("exp",)):
            data = [simulate(split_case(load, arrival), 263 + 37 * i, 0, checkpoints)[0]
                    for i in range(16)]
            for count, measures in zip(checkpoints, zip(*data)):
                rows.append(dict(load=load, arrival=arrival, count=count) | average_rows(measures))


def part1():
    baseline = Case("exp", 10, (40, 40), (1, 1), (0, 2), ("h2.6", "exp"), split=True)
    rows = []
    add(rows, baseline, warm=10_000, count=150_000, reps=6, experiment="baseline")
    save("p1_baseline", rows)
    rows = []
    transient(rows)
    save("p1_transient", rows)
    rows = []
    for load in (0.5, 0.75, 0.95, 0.99):
        for arrival in ("trace", "hypo", "exp", "uniform"):
            add(rows, split_case(load, arrival), experiment="arrival", load=load, arrival=arrival,
                service="h2.6")
        for law in ("exp", "erlang", "h2.6"):
            add(rows, split_case(load, service=(law, law)), experiment="service", load=load,
                arrival="exp", service=law)
    save("p1_distributions", rows)
    rows = []
    for load in (0.5, 0.9):
        for buffer in (0, 2, 5, 10, 20, 40, 80, 160, 320, 640):
            row, _ = add(rows, split_case(load, buffers=(buffer, buffer)), load=load, buffer=buffer)
            if not row["losses_total"]:
                break
    save("p1_buffers", rows)
    server_experiment()
    rows = []
    for load in (0.5, 0.75):
        for law, cv in (("exp", 1), ("erlang", 1 / math.sqrt(2)), ("h2.6", 2.6)):
            b = load * LAB1["mean"]
            exact_wait = load * b * (1 + cv * cv) / (2 * (1 - load))
            add(rows, Case("exp", LAB1["mean"], (b,), (1,), (None,), (law,)), count=150_000,
                load=load, service=law, exact_w=exact_wait, exact_u=exact_wait+b)
    save("p1_validation", rows)


def server_experiment():
    rows = []
    for load in (0.5, 0.75, 0.95, 0.99):
        for k in (1, 2, 3):
            for mode, interval, b in (("fixed_input", LAB1["mean"], load * LAB1["mean"]),
                                      ("fixed_load", LAB1["mean"] / math.sqrt(k),
                                       load * LAB1["mean"] * math.sqrt(k))):
                add(rows, Case("exp", interval, (b,), (k,), (2,), ("exp",)),
                    load=load, servers=k, mode=mode, interval=interval, service_mean=b)
    save("p1_servers", rows)


VISITS = (5, 2.5, 0.5, 1)
SERVERS = (1, 2, 1, 1)
MEANS = (10, 12, 15.5, 25)
CAPACITY = min(k / (v * b) for k, v, b in zip(SERVERS, VISITS, MEANS))


def network_case(pop=0, x=CAPACITY / 2, law="exp", arrival="exp", servers=SERVERS, means=MEANS):
    return Case(arrival, 1 / x, means, servers, (None,) * 4,
                ("exp", "exp", law, "exp"), population=pop)


def closed_exact(max_population, servers=SERVERS, means=MEANS):
    # Gordon-Newell factors; unit of throughput is a traversal through edge 1 -> 0.
    factors = []
    for k, d in zip(servers, (v * b for v, b in zip(VISITS, means))):
        f = [1.0]
        for j in range(1, max_population + 1):
            f.append(f[-1] * d / min(j, k))
        factors.append(f)

    def convolution(left, right):
        return [sum(left[j] * right[n - j] for j in range(n + 1))
                for n in range(max_population + 1)]

    def normalizers(groups):
        g = [1] + [0] * max_population
        for f in groups:
            g = convolution(g, f)
        return g

    g = normalizers(factors)
    others = [normalizers(factors[:i] + factors[i+1:]) for i in range(4)]
    rows = {}
    for m in range(1, max_population + 1):
        x = g[m - 1] / g[m]
        q = [sum(max(0, j - k) * f[j] * g_others[m-j] / g[m] for j in range(m + 1))
             for k, f, g_others in zip(servers, factors, others)]
        rows[m] = {"exact_x": x, "exact_u": m / x, "exact_w": sum(q) / x,
                   **{f"exact_rho{i}": x * v * b / k for i, (v, b, k)
                      in enumerate(zip(VISITS, means, servers), 1)}}
    return rows


def open_exact(x):
    node_wait = []
    for v, b, k in zip(VISITS, MEANS, SERVERS):
        offered = x * v * b
        rho = offered / k
        tail = offered**k / (math.factorial(k) * (1 - rho))
        p_wait = tail / (sum(offered**j / math.factorial(j) for j in range(k)) + tail)
        node_wait.append(p_wait * b / (k - offered))
    wait = sum(v * w for v, w in zip(VISITS, node_wait))
    return {"exact_w": wait, "exact_u": wait + sum(v * b for v, b in zip(VISITS, MEANS))}


def part2():
    exact = closed_exact(24)
    critical = next(m for m, row in exact.items() if row["exact_x"] >= 0.99 * CAPACITY)
    rows = []
    populations = sorted(set(range(1, critical + 2)) | {12, 16, 24})
    for m in populations:
        add(rows, network_case(pop=m), count=20_000, reps=4, pop=m, law="exp", **exact[m])
    for law in ("erlang", "h2"):
        for m in sorted({1, 3, 5, critical, 12, 24}):
            add(rows, network_case(pop=m, law=law), count=20_000, reps=4, pop=m, law=law)
    save("p2_closed", rows)
    closed = {(r["pop"], r["law"]): r for r in rows}
    rows = []
    for label, k, b in (("base", SERVERS, MEANS), ("fast", SERVERS, (5, *MEANS[1:])),
                        ("two", (2, *SERVERS[1:]), MEANS)):
        add(rows, network_case(pop=critical, servers=k, means=b), count=40_000, reps=4,
            design=label, pop=critical, **closed_exact(critical, k, b)[critical])
    save("p2_bottleneck", rows)
    rows = []
    for fraction in (0.5, 0.7, 0.8, 0.85, 0.9, 0.95):
        x = fraction * CAPACITY
        add(rows, network_case(x=x), warm=8_000, count=50_000, reps=4,
            load=fraction, rate=x, **open_exact(x))
    save("p2_open", rows)
    rows = []
    sample_rows = []
    for m in (3, critical):
        for law in ("exp", "erlang", "h2"):
            x = closed[m, law]["x"] if law != "exp" else exact[m]["exact_x"]
            row, raw = add(rows, network_case(pop=m, law=law), warm=10_000, count=50_000,
                           reps=4, collect=m == 3, topology="closed", pop=m, law=law,
                           arrival="closed", rate=x)
            if m == 3:
                store_samples(sample_rows, law, "closed", raw)
            for arrival in ("exp", "det"):
                row, raw = add(rows, network_case(x=x, law=law, arrival=arrival),
                               warm=15_000 if m == critical else 8_000,
                               count=180_000 if m == critical else 45_000, reps=4,
                               collect=m == 3 and arrival == "exp", topology="open", pop=m,
                               law=law, arrival=arrival, rate=x)
                if arrival == "exp" and m == 3:
                    store_samples(sample_rows, law, "open", raw)
    save("p2_matched", rows)
    save("p2_samples", sample_rows)
    (DATA / "p2_parameters.json").write_text(json.dumps({"critical": critical, "capacity": CAPACITY}),
                                             encoding="utf-8")
    common_rate_experiment()


def common_rate_experiment():
    rows = []
    x = closed_exact(3)[3]["exact_x"]
    for law in ("exp", "erlang", "h2"):
        for arrival in ("exp", "det"):
            add(rows, network_case(x=x, law=law, arrival=arrival), warm=8_000, count=45_000,
                reps=4, law=law, arrival=arrival, rate=x)
    save("p2_common_rate", rows)


def store_samples(rows, law, topology, samples):
    for node, timings in enumerate(samples):
        stride = max(1, len(timings) // 10_000)
        for w, u in timings[::stride]:
            rows.append(dict(law=law, topology=topology, node=node, w=w, u=u))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=("1", "2", "all"), default="all", nargs="?")
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)
    if args.part in ("1", "all"):
        part1()
    if args.part in ("2", "all"):
        part2()
