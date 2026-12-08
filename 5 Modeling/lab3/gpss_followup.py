"""Prepare the native GPSS runs used for the additional checks in both reports."""

import argparse
from pathlib import Path
from shutil import copyfile

from make_gpss import model
from simulate import Case, LAB1, closed_exact, network_case, split_case


ROOT = Path(__file__).resolve().parent
DEFAULT_WORK = ROOT / 'gpss' / 'followup'
LAUNCHER = ROOT / 'gpss' / 'projects' / 'p1_baseline' / 'p1_baseline.gps'
PART1 = {
    'p1_base95': (split_case(.95), False, 15_000, [150_000], True),
    'p1_buf95': (split_case(.95, buffers=(640, 2)), False, 50_000, [300_000], True),
    'p1_buf99': (split_case(.99, buffers=(640, 2)), False, 80_000, [500_000], True),
    'p1_k1': (Case('exp', LAB1['mean'], (.99*LAB1['mean'],), (1,), (2,), ('exp',)),
              False, 5_000, [60_000], True),
    'p1_k3': (Case('exp', LAB1['mean'], (.99*LAB1['mean'],), (3,), (2,), ('exp',)),
              False, 5_000, [60_000], True),
    'p1_hist_trace': (split_case(.75, 'trace'), True, 5_000, [90_000], True),
}
HORIZONS = (10, 50, 100, 600, 5000, 30000)
for n in HORIZONS:
    PART1[f'p1_warm09_{n}'] = (split_case(.9), False, 0, [n], False)

EXACT = closed_exact(8)
HIST = {}
for law in ('exp', 'erlang', 'h2'):
    HIST[f'p2_hist_c_{law}'] = (network_case(pop=3, law=law), True, 10_000, [65_000], True)
    HIST[f'p2_hist_o_{law}'] = (network_case(x=EXACT[3]['exact_x'], law=law), True, 10_000, [65_000], True)


def prepare(target, cases):
    for name, (case, fine, warm, counts, reset_between) in cases.items():
        directory = target / name
        directory.mkdir(parents=True, exist_ok=True)
        copyfile(LAUNCHER, directory / f'{name}.gps')
        source = model(case, fine)
        if warm:
            source += f'        START {warm},NP\n'
        for index, count in enumerate(counts):
            if reset_between and (warm or index):
                source += '        RESET\n'
            source += f'        START {count}\n'
        (directory/'run_model.txt').write_text(source, encoding='ascii', newline='\r\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=('part1','hist','all'), default='all', nargs='?')
    parser.add_argument('--directory', type=Path, default=DEFAULT_WORK)
    args = parser.parse_args()
    prepare(args.directory, {'part1': PART1, 'hist': HIST, 'all': PART1 | HIST}[args.group])
