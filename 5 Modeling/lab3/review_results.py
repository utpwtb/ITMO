"""Extract GPSS histogram bins and control measures for the revised reports."""

import csv
import math
import re
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, stdev

import matplotlib
import numpy as np

from gpss_followup import HORIZONS
from gpss_results import read_report, write_table
from simulate import hyper_parameters, open_exact


matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
RUNS = ROOT/'gpss'/'followup'
DATA = ROOT/'data'
FIGURES = ROOT/'report'/'figures'
COLORS = ('#205678', '#bb5428', '#327452')
LAWS = {'exp':'Эксп.', 'erlang':'Эрланг-2', 'h2': 'Гиперэксп.'}
plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
                     'grid.alpha': .2, 'pdf.fonttype': 42})


def native_files(name):
    files = sorted((RUNS/name).glob('*.gpr'), key=lambda path: tuple(map(int, re.findall(r'\.(\d+)', path.stem))))
    if not files:
        raise FileNotFoundError(name)
    return files


def output_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fmt(x, p=2):
    return f'{x:.{p}f}'.replace('.', ',')


@dataclass
class Histogram:
    mean: float
    sd: float
    low: np.ndarray
    high: np.ndarray
    counts: np.ndarray
    zero: int
    total: int


def histogram(path, table, wait, expected_count=None):
    raw = path.read_bytes().split(b'{\\rtf', 1)[1].decode('latin-1')
    lines = raw.splitlines()
    heading = re.compile(rf'^\s*{table}\s+([0-9.]+)\s+([0-9.]+)\s+[0-9]+\\par')
    row = re.compile(r'^\s*([0-9._]+)\s+-\s+([0-9._]+)\s+(\d+)\s+([0-9.]+)\\par')
    for i,line in enumerate(lines):
        header = heading.match(line)
        if header:
            break
    else:
        raise ValueError(f'{table} missing from {path}')
    avg, sd = map(float, header.groups())
    bins = []
    final_cumulative = None
    for line in lines[i+1:]:
        match = row.match(line)
        if not match:
            break
        low, high, count, final_cumulative = match.groups()
        bins.append((0 if low == '_' else float(low), math.inf if high == '_' else float(high), int(count)))
    total = sum(count for _, _, count in bins)
    if not math.isclose(float(final_cumulative), 100.0) or (expected_count and total != expected_count):
        raise ValueError(f'{table}: incomplete bins in {path}: {total}')
    zero = bins.pop(0)[2] if wait else 0
    if wait and bins[0][0] != 0:
        raise ValueError(f'{table}: expected a separate zero bin')
    matrix = np.array(bins)
    return Histogram(avg, sd, matrix[:,0], matrix[:,1], matrix[:,2].astype(int), zero, total)


def fit(hist):
    fraction = (hist.total-hist.zero)/hist.total
    average = hist.mean/fraction
    variance = (hist.sd**2+hist.mean**2)/fraction-average**2
    cv = math.sqrt(max(0,variance))/average
    z = hist.high[np.isfinite(hist.high)]/average
    empirical = np.cumsum(hist.counts)[:len(z)]/(hist.total-hist.zero)
    candidates = {'Exp': 1-np.exp(-z)}
    for k in range(2,9):
        candidates[f'E{k}'] = 1-np.exp(-k*z)*sum((k*z)**j/math.factorial(j) for j in range(k))
    if cv>1:
        p,a,b = hyper_parameters(cv)
        candidates['H2'] = 1-p*np.exp(-z/a)-(1-p)*np.exp(-z/b)
    distances = {key: float(np.max(np.abs(cdf-empirical))) for key,cdf in candidates.items()}
    best = min(distances,key=distances.get)
    return average,cv,best,distances


def density(t, average, cv, law):
    if law == 'Exp':
        return np.exp(-t/average)/average
    if law == 'H2':
        p,a,b = hyper_parameters(cv)
        return p*np.exp(-t/(a*average))/(a*average)+(1-p)*np.exp(-t/(b*average))/(b*average)
    k = int(law[1:])
    scale = average/k
    return (t/scale)**(k-1)*np.exp(-t/scale)/(scale*math.factorial(k-1))


def plot_distribution(ax, hist, result, label, color, limit):
    average,cv,law,_ = result
    mask = np.isfinite(hist.high) & (hist.low < limit) & (hist.high > hist.low)
    widths = hist.high[mask]-hist.low[mask]
    probability = hist.counts[mask]/(hist.total-hist.zero)
    ax.bar(hist.low[mask],probability/widths,width=widths,align='edge',color='none',
           edgecolor=color,linewidth=.65,alpha=.51)
    t = np.linspace(0,limit,300)
    ax.plot(t,density(t,average,cv,law),ls='--',color=color,label=f'{label} {law}')
    ax.set(xlim=(0,limit),xlabel='Время, с',ylabel='Плотность')
    ax.legend(fontsize=8)


def distribution_record(case, table, hist, result):
    _,cv,law,dist = result
    return dict(case=case,table=table,n=hist.total,p_zero=hist.zero/hist.total,
                cv=cv,fit=law,distance=dist[law],d_exp=dist['Exp'],d_e2=dist['E2'],d_h2=dist.get('H2',''))


def p1():
    cases = {'p1_base95': ('Раздельная', '0,95', '0/2', '2'),
             'p1_buf95': ('Раздельная', '0,95', '640/2', '2'),
             'p1_buf99': ('Раздельная', '0,99', '640/2', '2'),
             'p1_k1': ('Общая', '0,99', '2', '1'), 'p1_k3': ('Общая', '0,33', '2', '3')}
    measured = {name: read_report(native_files(name)[-1]) for name in cases}
    assert measured['p1_buf95']['rho1'] > .9 and measured['p1_buf99']['rho1'] > .9
    write_table('p1_high_native',['Система',r'$\rho_\star$','$E$','$K$',r'$\rho_1$',r'$\pi$',r'$w$, с',r'$u$, с'],
                [[*info,fmt(r['rho1'],3),fmt(r['pi'],4),fmt(r['w'],1),fmt(r['u'],1)]
                 for name,info in cases.items() for r in [measured[name]]])
    warmup = [read_report(native_files(f'p1_warm09_{n}')[-1]) for n in HORIZONS]
    assert tuple(r['count'] for r in warmup) == HORIZONS
    output_csv(DATA/'p1_gpss_transient.csv',warmup)
    fig,axes = plt.subplots(1,2,figsize=(8.5,2.6),layout='constrained')
    for ax,key,label in zip(axes,('w','pi'),('Ожидание, с','Вероятность потери')):
        ax.plot([r['count'] for r in warmup],[r[key] for r in warmup],'o-',ms=4,color=COLORS[0])
        ax.set(xscale='log',xlabel='Число исходов',ylabel=label)
    fig.savefig(FIGURES/'p1_gpss_transient.pdf',bbox_inches='tight')
    plt.close(fig)

    filename = native_files('p1_hist_trace')[-1]
    served = read_report(filename)['served']
    fits = []
    fig,axes = plt.subplots(1,2,figsize=(8.5,2.6),layout='constrained')
    for ax,name,key,limit,label in zip(axes,('TotalW','TotalU'),('w','u'),(2100,2200),
                                     ('Положительное ожидание','Пребывание')):
        hist = histogram(filename,name.upper(),key=='w',served)
        result = fit(hist)
        plot_distribution(ax,hist,result,'',COLORS[0],limit)
        fits.append(distribution_record('p1_hist_trace',name,hist,result))
        ax.set_title(label)
    fig.savefig(FIGURES/'p1_gpss_densities.pdf',bbox_inches='tight')
    plt.close(fig)
    output_csv(DATA/'p1_gpss_fit.csv',fits)
    write_table('p1_gpss_fit',['Время', '$p_0$', '$v$', r'$D(\mathrm{Exp})$', '$D(E_2)$', '$D(H_2)$', 'Лучшая модель', r'$D_{\min}$'],
                [[label,fmt(r['p_zero'],3),fmt(r['cv'],3),fmt(r['d_exp'],3),fmt(r['d_e2'],3),
                  fmt(r['d_h2'],3) if r['d_h2']!='' else '---',r['fit'],fmt(r['distance'],3)]
                 for label,r in zip(('Ожидание','Пребывание'),fits)])


def p2_hist():
    records = []
    native_bins = []
    for topology in ('c','o'):
        fig,axes = plt.subplots(2,2,figsize=(9,5),layout='constrained')
        for table,ax,limit,label in zip(('TotalW','TotalU','Wait3','Stay3'),axes.flat,
                                       (650,650,110,110) if topology=='c' else (1600,1600,150,150),
                                       ('Сеть · ожидание','Сеть · пребывание','Узел 3 · ожидание','Узел 3 · пребывание')):
            for color,(law,description) in zip(COLORS,LAWS.items()):
                case = f'p2_hist_{topology}_{law}'
                path = native_files(case)[-1]
                wait = table in ('TotalW','Wait3')
                hist = histogram(path,table.upper(),wait,65000 if table.startswith('Total') else None)
                result = fit(hist)
                plot_distribution(ax,hist,result,description,color,limit)
                records.append(distribution_record(case,table,hist,result))
                if wait:
                    native_bins.append(dict(case=case,table=table,low=0,high=0,count=hist.zero))
                native_bins.extend(dict(case=case,table=table,low=low,high=high,count=count)
                                   for low,high,count in zip(hist.low,hist.high,hist.counts))
            ax.set_title(label)
        fig.savefig(FIGURES/f'p2_gpss_hist_{topology}.pdf',bbox_inches='tight')
        plt.close(fig)
    output_csv(DATA/'p2_gpss_fit.csv',records)
    output_csv(DATA/'p2_gpss_bins.csv',native_bins)
    rows = []
    for topology in ('c','o'):
        for law in LAWS:
            case = f'p2_hist_{topology}_{law}'
            selected = {r['table']:r for r in records if r['case']==case}
            rows.append(['ЗСеМО' if topology=='c' else 'РСеМО',LAWS[law],fmt(selected['TotalW']['p_zero'],3),
                         *(f"{selected[name]['fit']} ({fmt(selected[name]['distance'],3)})"
                           for name in ('TotalW','TotalU','Wait3','Stay3'))])
    write_table('p2_gpss_fit',['Сеть','Закон У3','$p_0(w)$','$w$','$u$','$w_3$','$u_3$'],rows)


def near():
    with (DATA/'p2_near_replications.csv').open(encoding='utf-8-sig') as source:
        values = list(csv.DictReader(source))
    rows = []
    for law in LAWS:
        group = [r for r in values if r['law']==law]
        assert len(group)==16
        observed = [float(r['mean_sojourn']) for r in group]
        average = mean(observed)
        half_width = 2.1314495*stdev(observed)/4
        exact = open_exact(float(group[0]['rate']))['exact_u'] if law=='exp' else None
        rows.append([LAWS[law],fmt(average,0),fmt(half_width,0),fmt(100*half_width/average,1),
                     fmt(exact,0) if exact else '---'])
    write_table('p2_near_precise',['Закон в У3','$u$, с','Полуширина ДИ, с',r'Отн. ДИ, \%', 'Джексон, с'],rows)


if __name__=='__main__':
    p1()
    p2_hist()
    near()
