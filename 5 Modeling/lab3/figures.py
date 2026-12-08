"""Make the report tables, charts, and moment-matched distribution checks."""

import csv
import math
from collections import defaultdict

import matplotlib
import numpy as np

from simulate import DATA, HERE, LAB2, hyper_parameters, open_exact

matplotlib.use('Agg')
import matplotlib.pyplot as plt


PLOTS = HERE / 'report' / 'figures'
TABLES = HERE / 'report' / 'tables'
COLORS = ['#205678', '#c3652b', '#36714d', '#9b4766', '#75559a']
LABEL = {'exp': 'Эксп.', 'trace': 'Трасса', 'hypo': 'Аппрокс.', 'uniform': 'Равномерный',
         'erlang': 'Эрланг-2', 'h2': 'Гиперэксп.', 'h2.6': 'Гиперэксп.', 'det': 'Детерм.'}
plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 10,
                     'axes.grid': True, 'grid.alpha': .22, 'pdf.fonttype': 42})


def read(name):
    def value(x):
        try:
            return float(x)
        except ValueError:
            return x
    with (DATA / f'{name}.csv').open(encoding='utf-8') as file:
        return [{key: value(x) for key, x in row.items()} for row in csv.DictReader(file)]


def num(value, digits=2):
    return f'{value:.{digits}f}'.replace('.', ',')


def table(name, columns, headings, rows):
    lines = [r'\begin{tabular}{' + columns + '}', r'\toprule',
             ' & '.join(headings) + r' \\', r'\midrule']
    lines.extend(' & '.join(map(str, row)) + r' \\' for row in rows)
    lines.extend([r'\bottomrule', r'\end{tabular}'])
    (TABLES / f'{name}.tex').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def finish(fig, name):
    fig.savefig(PLOTS / f'{name}.pdf', bbox_inches='tight')
    plt.close(fig)


def line(ax, rows, key, y, label, color, **options):
    ax.plot([r[key] for r in rows], [r[y] for r in rows], marker='o', ms=3,
            color=color, label=label, **options)


def p1():
    base, = read('p1_baseline')
    markov = LAB2['system2'] | {'rho1': LAB2['system2']['rho'][0],
                               'rho2': LAB2['system2']['rho'][1], 'x': LAB2['system2']['throughput'],
                               'rho': LAB2['system2']['rho_mean']}
    metrics = [('rho1', r'$\rho_1$', 5), ('rho2', r'$\rho_2$', 5), ('rho', r'$\rho$', 5),
               ('l', r'$l$', 5), ('m', r'$m$', 5), ('pi', r'$\pi$', 5),
               ('x', r'$\lambda^\prime$, с$^{-1}$', 6), ('w', r'$w$, с', 3), ('u', r'$u$, с', 3)]
    table('baseline', 'lrrr', ['Показатель', 'Расчёт УИР 2', 'Имитация', r'Отличие, \%'],
          [(label, num(markov[key], precision), num(base[key], precision),
            num(100*(base[key]/markov[key]-1))) for key, label, precision in metrics])

    tr = read('p1_transient')
    trans = []
    fig, ax = plt.subplots(1, 2, figsize=(9, 3), layout='constrained')
    for load in (.1, .3, .5, .7, .9):
        variants = ('exp', 'trace', 'hypo') if load in (.5, .9) else ('exp',)
        for kind in variants:
            group = [r for r in tr if r['load'] == load and r['arrival'] == kind]
            long = group[-1]
            steady = next(r for i, r in enumerate(group) if all(
                abs(later[key]/long[key] - 1) <= .05 for later in group[i:] for key in ('w','pi','u')))
            precise = next(r for i, r in enumerate(group) if all(
                later['ci_w'] <= .10*later['w'] for later in group[i:]))
            trans.append((num(load, 1), LABEL[kind], int(steady['count']), int(precise['count']),
                          num(long['w']), num(long['ci_w']), num(long['pi'], 4)))
    for i, target in enumerate((.5, .9)):
        for color, kind in zip(COLORS, ('exp', 'trace', 'hypo')):
            group = [r for r in tr if r['load'] == target and r['arrival'] == kind]
            line(ax[i], group, 'count', 'w', LABEL[kind], color)
            ax[i].fill_between([r['count'] for r in group], [r['w']-r['ci_w'] for r in group],
                               [r['w']+r['ci_w'] for r in group], color=color, alpha=.12)
        ax[i].set(xscale='log', xlabel='Число исходов', ylabel='Ожидание, с', title=f'Нагрузка {num(target, 1)}')
    ax[1].legend()
    finish(fig, 'transient')
    table('transient', 'rlrrrrr', [r'$\rho_\star$', 'Поток', r'$N_{\rm ст}$', r'$N_{\rm точн}$',
                                 r'$w$, с', 'ДИ, с', r'$\pi$'], trans)

    samples = read('p1_distributions')
    for experiment in ('arrival', 'service'):
        group = [r for r in samples if r['experiment'] == experiment]
        labels = ('trace','hypo','exp','uniform') if experiment == 'arrival' else ('exp','erlang','h2.6')
        fig, axes = plt.subplots(1, 3, figsize=(10, 3.1), layout='constrained')
        for color, varying in zip(COLORS, labels):
            subset = [r for r in group if r[experiment] == varying]
            for ax, metric, name in zip(axes, ('w','u','pi'), ('Ожидание, с','Пребывание, с','Вероятность потери')):
                line(ax, subset, 'load', metric, LABEL[varying], color)
                ax.set(xlabel='Предложенная нагрузка', ylabel=name)
        axes[-1].legend(fontsize=8)
        finish(fig, experiment)
        table(experiment, 'rlrrrrr', [r'$\rho_\star$', 'Распределение', r'$w$, с', r'$\sigma_w$, с',
                                      r'$u$, с', r'$\sigma_u$, с', r'$\pi$'],
              [(num(r['load']), LABEL[r[experiment]], num(r['w']), num(r['sd_w']), num(r['u']),
                num(r['sd_u']), num(r['pi'], 4)) for r in group])

    buffers = read('p1_buffers')
    fig, axes = plt.subplots(1, 2, figsize=(8.7, 2.8), layout='constrained')
    for color, load in zip(COLORS, (.5, .9)):
        subset = [r for r in buffers if r['load'] == load]
        for ax, metric, label in zip(axes, ('pi', 'w'), ('Вероятность потери', 'Ожидание, с')):
            line(ax, subset, 'buffer', metric, num(load, 1), color)
            ax.set(xscale='symlog', xlabel='Мест ожидания у каждого прибора', ylabel=label)
    axes[0].legend(title='Нагрузка')
    finish(fig, 'buffers')
    table('servers', 'rlrrrrr', [r'$\rho_\star$', 'Условие', r'$K$', r'$\rho$', r'$w$, с', r'$u$, с', r'$\pi$'],
          [(num(r['load']), r'$a,b$ постоянны' if r['mode']=='fixed_input' else r'$b/(Ka)$ постоянно',
            int(r['servers']), num(r['rho'], 3), num(r['w']), num(r['u']), num(r['pi'], 4))
           for r in read('p1_servers') if r['load'] in (.5,.99)])
    table('validation', 'rlrrrrr', [r'$\rho$', 'Закон', r'$w_{\rm расч}$', r'$w_{\rm им}$',
                                    r'$u_{\rm расч}$', r'$u_{\rm им}$', 'ДИ для $w$'],
          [(num(r['load']), LABEL[r['service']], num(r['exact_w']), num(r['w']), num(r['exact_u']),
            num(r['u']), num(r['ci_w'])) for r in read('p1_validation')])


def fitting(name, cases):
    rows = []
    best_laws = {}
    for law, topology, node, key, observations in cases:
        raw = np.asarray(observations)
        positive = np.sort(raw[raw > 1e-8])
        p0 = 1 - len(positive)/len(raw)
        avg, cv = positive.mean(), positive.std()/positive.mean()
        z = positive/avg
        choices = {'Exp': 1-np.exp(-z)}
        for k in range(2, 9):
            choices[f'E{k}'] = 1-np.exp(-k*z)*sum((k*z)**j/math.factorial(j) for j in range(k))
        if cv > 1:
            p, a, b = hyper_parameters(cv)
            choices['H2'] = 1-p*np.exp(-z/a)-(1-p)*np.exp(-z/b)
        n = len(positive)
        distances = {label: max(np.max(np.arange(1,n+1)/n-cdf), np.max(cdf-np.arange(n)/n))
                     for label, cdf in choices.items()}
        best = min(distances, key=distances.get)
        rows.append(dict(law=law, topology=topology, node=node, metric=key, p0=p0,
                         mean_positive=avg, cv_positive=cv, fit=best, ks=distances[best]))
        best_laws[law,topology,node,key] = (avg,cv,best,p0)
    with (DATA / f'{name}.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return best_laws


def density(t, average, cv, law):
    if law == 'Exp':
        return np.exp(-t/average)/average
    if law == 'H2':
        p, a, b = hyper_parameters(cv)
        return p*np.exp(-t/(a*average))/(a*average)+(1-p)*np.exp(-t/(b*average))/(b*average)
    k = int(law[1:])
    scale = average/k
    return (t/scale)**(k-1)*np.exp(-t/scale)/(scale*math.factorial(k-1))


def p2():
    closed = read('p2_closed')
    fig, axes = plt.subplots(1, 2, figsize=(9, 3), layout='constrained')
    for color, law in zip(COLORS, ('exp','erlang','h2')):
        subset = [r for r in closed if r['law'] == law]
        line(axes[0], subset, 'pop', 'x', LABEL[law], color)
        line(axes[1], subset, 'pop', 'w', f"$w$ {LABEL[law]}", color)
    line(axes[1], [r for r in closed if r['law']=='exp'], 'pop', 'u', '$u$ Эксп.', '#676767', ls='--')
    axes[0].axhline(.02, color='#777777', ls=':')
    axes[0].axvline(8, color='#777777', ls=':')
    axes[0].set(xlabel='Число заявок', ylabel='Производительность сети, заявок/с')
    axes[1].set(xlabel='Число заявок', ylabel='Время, с')
    for ax in axes:
        ax.legend(fontsize=8)
    finish(fig, 'closed')
    bottleneck = read('p2_bottleneck')
    table('bottleneck', 'lrrrrrrr', ['Модель', r'$X$', r'$w$, с', r'$u$, с',
                                   r'$\rho_1$',r'$\rho_2$', r'$\rho_3$',r'$\rho_4$'],
          [(dict(base='Исходная', fast=r'$b_1=5$ с', two=r'$K_1=2$')[r['design']], num(r['x'], 5),
            num(r['w']), num(r['u']), *(num(r[f'rho{i}'], 3) for i in range(1,5))) for r in bottleneck])
    opened = read('p2_open')
    fig, axes = plt.subplots(1, 2, figsize=(9, 3), layout='constrained')
    for color, metric, name in zip(COLORS, ('w','u'), ('Ожидание','Пребывание')):
        axes[0].errorbar([r['rate'] for r in opened], [r[metric] for r in opened],
                         yerr=[r[f'ci_{metric}'] for r in opened], fmt='o-', ms=3, color=color, label=name)
        fine = np.linspace(.01,.019,91)
        axes[0].plot(fine, [open_exact(x)[f'exact_{metric}'] for x in fine], color=color, ls=':')
    for i,c in enumerate(COLORS[:4],1):
        line(axes[1], opened, 'rate', f'rho{i}', f'Узел {i}', c)
    axes[0].set(xlabel='Внешняя интенсивность, заявок/с', ylabel='Время, с')
    axes[1].set(xlabel='Внешняя интенсивность, заявок/с', ylabel='Загрузка')
    for ax in axes:
        ax.legend(fontsize=8)
    finish(fig,'open')

    matched = read('p2_matched')
    for pop in (3, 8):
        subset = [r for r in matched if r['pop']==pop]
        table(f'matched{pop}', 'llrrrrr', ['Сеть и поток', 'Узел 3', r'$\lambda^\dagger$', r'$w$, с',
                                           r'$u$, с',r'$v_u$',r'$\rho_1$'],
              [('Замкнутая' if r['topology']=='closed' else LABEL[r['arrival']], LABEL[r['law']],
                num(r['rate'], 6), num(r['w'],1),num(r['u'],1),num(r['cv_u']),num(r['rho1'],3)) for r in subset])
    table('common_rate', 'llrrrrrrrr', ['Поток', 'Узел 3', r'$\rho_1$', r'$\rho_3$', r'$w_3$', r'$u_3$',
                                      r'$v_{w3}$', r'$v_{u3}$', r'$w$', r'$v_w$'],
          [(LABEL[r['arrival']], LABEL[r['law']], num(r['rho1'],3), num(r['rho3'],3),
            num(r['w3']), num(r['u3']), num(r['cv_w3']), num(r['cv_u3']), num(r['w'],1), num(r['cv_w']))
           for r in read('p2_common_rate')])
    def panel(ax, rows, location, metric):
        for color, r in zip(COLORS, rows):
            sign = 'З' if r['topology']=='closed' else 'Р'
            label = f"{sign} {LABEL.get(r['arrival'], 'СеМО')}" if r['topology']=='open' else 'ЗСеМО'
            value = r[metric]
            err = r.get(f'ci_{metric}', 0)
            ax.errorbar(location, value, yerr=err, fmt='o', ms=4, color=color, capsize=2, label=label)
            location += .16
    fig, axes = plt.subplots(1,2,figsize=(9,3),layout='constrained')
    for ax, pop in zip(axes,(3,8)):
        for index, law in enumerate(('exp','erlang','h2')):
            panel(ax,[r for r in matched if r['pop']==pop and r['law']==law],index-.16,'u')
        ax.set(xticks=range(3), xticklabels=['Эксп.', 'Эрланг-2','Гиперэксп.'],
               ylabel='Время пребывания, с', title=f'Сопоставление при M={pop}')
        ax.legend(*[items[:3] for items in ax.get_legend_handles_labels()],fontsize=8)
    finish(fig, 'matched')

    raw = defaultdict(list)
    for r in read('p2_samples'):
        for metric in ('w','u'):
            raw[r['law'],r['topology'],int(r['node']),metric].append(r[metric])
    fits = fitting('p2_fits', [(k[0], k[1], k[2], k[3], v) for k,v in raw.items()])
    for topology in ('closed','open'):
        fig, axes = plt.subplots(2, 2, figsize=(9, 5), layout='constrained')
        for node, group in zip((0,3),axes):
            for metric, ax in zip(('w','u'),group):
                for color, law in zip(COLORS,('exp','erlang','h2')):
                    key = law,topology,node,metric
                    values = np.asarray(raw[key])
                    values = values[values>1e-8]
                    limit = (1000 if node==0 else 160) if topology=='open' else (650 if node==0 else 110)
                    b = np.linspace(0,limit,31)
                    widths = np.diff(b)
                    count, _ = np.histogram(values, bins=b)
                    avg, cv, code, p0 = fits[key]
                    ax.stairs(count/(values.size*widths), b, color=color, alpha=.75, label=f'{LABEL[law]} → {code}')
                    grid = np.arange(0,limit,.8)
                    ax.plot(grid,density(grid,avg,cv,code),':',color=color)
                ax.set(ylabel='Плотность', xlabel='Время, с', title=f"{'Сеть' if node==0 else 'Узел 3'} · {'ожидание' if metric=='w' else 'пребывание'}")
                ax.legend(fontsize=7)
        finish(fig, 'hist_'+topology)
    table('fits', 'llrrrrrr', ['Сеть', 'Закон в узле 3', r'$p_0(w)$', r'$v(w\mid w>0)$', 'Модель',
                              r'$v(u)$', 'Модель', r'$D_u$'],
          [(('ЗСеМО' if t=='closed' else 'РСеМО'), LABEL[law], num(fits[law,t,0,'w'][3]),
            num(fits[law,t,0,'w'][1]),fits[law,t,0,'w'][2],num(fits[law,t,0,'u'][1]),
            fits[law,t,0,'u'][2],num(next(r['ks'] for r in read('p2_fits') if r['law']==law and
                                         r['topology']==t and r['node']==0 and r['metric']=='u'),3))
           for t in ('closed','open') for law in ('exp','erlang','h2')])


if __name__ == '__main__':
    PLOTS.mkdir(parents=True,exist_ok=True)
    TABLES.mkdir(parents=True,exist_ok=True)
    p1()
    p2()
