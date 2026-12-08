"""Extract the control results for the reports from native GPSS Core files."""

import csv
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / 'gpss' / 'reports'
TABLES = ROOT / 'report' / 'tables'


def read_report(path):
    report = path.read_bytes().split(b'{\\rtf', 1)[1].decode('latin-1')
    begin, end = map(float, re.search(r'START TIME[^\n]*\n\s+([0-9.]+)\s+([0-9.]+)', report).groups())

    def matches(pattern):
        return re.search(pattern, report, re.MULTILINE)

    def table_mean(label):
        return float(matches(rf'^\s*{label}\s+([0-9.]+)\s+[0-9.]+\s+\d+\\par').group(1))

    served = matches(r'^\s*(?:SERVED\s+\d+\s+TERMINATE|CYCLE\s+\d+\s+SPLIT)\s+(\d+)')
    lost = matches(r'^\s*LOST\s+\d+\s+TERMINATE\s+(\d+)')
    served = int(served.group(1))
    lost = int(lost.group(1)) if lost else 0
    utilization = matches(r'^\s*SERVER1\s+(?:\d+\s+){6}[\d.]+\s+([\d.]+)')
    return dict(case=path.stem, count=served+lost, served=served, lost=lost,
                pi=lost/(served+lost), x=served/(end-begin), rho1=float(utilization.group(1)),
                w=table_mean('TOTALW'), u=table_mean('TOTALU'))


def write_table(name, headings, rows):
    lines = [r'\begin{tabular}{l' + 'r'*(len(headings)-1) + '}', r'\toprule',
             ' & '.join(headings) + r' \\', r'\midrule']
    lines.extend(' & '.join(row) + r' \\' for row in rows)
    lines.extend([r'\bottomrule', r'\end{tabular}'])
    (TABLES / f'{name}.tex').write_text('\n'.join(lines)+'\n', encoding='utf-8')


def fmt(x, digits):
    return f'{x:.{digits}f}'.replace('.', ',')


P1 = {'p1_baseline': 'Условия УИР 2', 'p1_trace': 'Трасса',
      'p1_fitted': 'Аппроксимирующий', 'p1_poisson': 'Простейший'}
P2 = {'p2_closed_exp_m8': 'Замкн., эксп., $M=8$',
      'p2_closed_erlang': 'Замкн., Эрланг-2 в У3', 'p2_closed_h2': 'Замкн., $H_2$ в У3',
      'p2_open_exp': r'Разомкн., эксп., $\lambda=0{,}0198983$',
      'p2_open_erlang': 'Разомкн., Эрланг-2 в У3', 'p2_open_h2': 'Разомкн., $H_2$ в У3'}


if __name__ == '__main__':
    data = {name: read_report(REPORTS / f'{name}.gpr') for name in (P1 | P2)}
    rows = list(data.values())
    with (ROOT / 'data' / 'gpss_control.csv').open('w', encoding='utf-8', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_table('gpss_p1', ['Условия', 'Исходов', 'Потерь', r'$\pi$', r'$w$, с', r'$u$, с'],
                [[label, str(row['count']), str(row['lost']), fmt(row['pi'], 4),
                  fmt(row['w'], 3), fmt(row['u'], 3)] for key, label in P1.items() for row in [data[key]]])
    write_table('gpss_p2', ['Сеть и закон обслуживания', 'Циклов', r'$X$, с$^{-1}$', r'$\rho_1$', r'$w$, с', r'$u$, с'],
                [[label, str(row['count']), fmt(row['x'], 6), fmt(row['rho1'], 3), fmt(row['w'], 1),
                  fmt(row['u'], 1)] for key, label in P2.items() for row in [data[key]]])
