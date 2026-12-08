"""Write plain-text GPSS World listings for the selected experiments."""

import argparse
import math
from pathlib import Path

from simulate import LAB1, TRACE, Case, hyper_parameters, network_case, split_case


ROOT = Path(__file__).resolve().parent


def number(value):
    return format(value, '.15g')


def expression(law, b, stream):
    x = number(b)
    if law == 'exp':
        return f'(Exponential({stream},0,{x}))'
    if law == 'det':
        return x
    if law == 'uniform':
        return f'(Uniform({stream},0,{number(2*b)}))'
    if law == 'erlang':
        return f'(Gamma({stream},0,{number(b/2)},2))'
    if law == 'hypo':
        return f'(Exponential(2,0,{number(LAB1["a"])})+Exponential(3,0,{number(LAB1["a"])})+Exponential(4,0,{number(LAB1["b"])}))'
    if law == 'trace':
        return '(TraceInterval())'
    probability, fast, slow = hyper_parameters(float(law[1:]))
    return f'(HyperTime({stream},{number(probability)},{number(b*fast)},{number(b*slow)}))'


HYPER = '''
* Balanced-mean two-branch hyperexponential time.
PROCEDURE HyperTime(Stream, Prob, Fast, Slow) BEGIN
    IF (Uniform(Stream,0,1) < Prob) THEN RETURN Exponential(Stream,0,Fast);
    RETURN Exponential(Stream,0,Slow);
END;
'''

def trace_reader():
    rows = '\n'.join(f'        INITIAL MX$TraceValues({i},1),{number(x)}'
                     for i, x in enumerate(TRACE, 1))
    return f'''\n* Cycle through the 300 original Lab 1 intervals.
TraceValues MATRIX ,{len(TRACE)},1
{rows}
TraceIndex EQU 0
PROCEDURE TraceInterval() BEGIN
    TraceIndex = TraceIndex + 1;
    IF (TraceIndex > {len(TRACE)}) THEN TraceIndex = 1;
    RETURN TraceValues[TraceIndex,1];
END;
'''


def sources(case):
    if case.population:
        return f'        GENERATE ,,,{case.population}\n'
    return f'        GENERATE {expression(case.arrival, case.interval, 2)}\n'


def table_spec(name, statistic, width, waiting=False, fine=False):
    lower = 0.000001 if fine and waiting else width
    bins = 220 if fine else 100 if name.startswith('Total') else 60
    return f'{name} TABLE {statistic},{number(lower)},{number(width)},{bins}'


def stations(case, network=False, fine=False):
    declarations = []
    blocks = []
    for i, (k, e, law, b) in enumerate(zip(case.servers, case.buffers, case.service, case.means), 1):
        width = b/10 if fine else b/2
        declarations += [f'Server{i} STORAGE {k}',
                         table_spec(f'Wait{i}', 'P$VisitWait', width, waiting=True, fine=fine),
                         table_spec(f'Stay{i}', 'MP$NodeClock', width, fine=fine)]
        if e is None:
            blocks.append(f'Node{i}   MARK NodeClock')
        else:
            declarations.append(f'Limit{i} STORAGE {k + e}')
            blocks += [f'Node{i}   GATE SNF Limit{i},Lost', f'        ENTER Limit{i}', '        MARK NodeClock']
        blocks += [f'        QUEUE Line{i}', f'        ENTER Server{i}', f'        DEPART Line{i}',
                   '        ASSIGN VisitWait,MP$NodeClock', '        ASSIGN TotalWait+,P$VisitWait',
                   f'        ADVANCE {expression(law, b, i + 4)}', f'        LEAVE Server{i}',
                   f'        TABULATE Wait{i}', f'        TABULATE Stay{i}']
        if e is not None:
            blocks.append(f'        LEAVE Limit{i}')
        if network and i == 1:
            blocks += ['        ASSIGN NextHop,(Uniform(1,0,1))',
                       '        TEST L P$NextHop,0.2,Route2', '        TRANSFER ,ExitCycle',
                       'Route2  TEST L P$NextHop,0.7,Route3', '        TRANSFER ,Node2',
                       'Route3  TEST L P$NextHop,0.8,Node4', '        TRANSFER ,Node3']
        else:
            blocks.append('        TRANSFER ,Node1' if network else '        TRANSFER ,ExitCycle')
    return '\n'.join(declarations) + '\n', '\n'.join(blocks) + '\n'


def model(case, fine=False):
    network = len(case.servers) == 4
    declarations, blocks = stations(case, network, fine)
    width = (10 if fine else 50) if network else max(1, sum(case.means) / 30)
    text = '* Lab 3 - time in seconds, equal-priority FIFO.\n'
    text += '* Use START warmup, RESET, START observed in the simulation window.\n'
    text += '* Read entries of Served/Lost/Cycle, the clock interval, storages, queues and tables.\n'
    if case.arrival == 'trace':
        text += trace_reader()
    if any(law.startswith('h') for law in case.service):
        text += HYPER
    text += '\n' + declarations
    text += table_spec('TotalW', 'P$TotalWait', width, waiting=True, fine=fine) + '\n'
    text += table_spec('TotalU', 'M1', width, fine=fine) + '\n\n'
    text += '* Mark the start of the network cycle or of a system visit.\n'
    text += sources(case) + 'BeginCycle MARK\n        ASSIGN TotalWait,0\n'
    text += ('        TRANSFER .3,Node1,Node2\n' if case.split else '        TRANSFER ,Node1\n')
    text += '\n' + blocks + '\nExitCycle TABULATE TotalW\n        TABULATE TotalU\n'
    if case.population:
        text += '* Count one traversal of edge 1->0, preserving the circulating population.\n'
        text += 'Cycle   SPLIT 1,BeginCycle\n        TERMINATE 1\n'
    else:
        text += 'Served  TERMINATE 1\n'
        if any(e is not None for e in case.buffers):
            text += 'Lost    TERMINATE 1\n'
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=('baseline', 'part1', 'shared', 'closed', 'open'))
    parser.add_argument('--arrival', choices=('exp', 'det', 'trace', 'hypo', 'uniform'), default='exp')
    parser.add_argument('--load', type=float, default=0.75)
    parser.add_argument('--service', choices=('base', 'exp', 'erlang', 'h2', 'h2.6'), default='base')
    parser.add_argument('--population', type=int, default=8)
    parser.add_argument('--rate', type=float, default=0.016994511)
    parser.add_argument('--buffers', type=int, nargs=2, default=(0, 2))
    parser.add_argument('--servers', type=int, default=1)
    parser.add_argument('--fixed-load', action='store_true')
    parser.add_argument('--unlimited', action='store_true')
    parser.add_argument('--design', choices=('base', 'fast', 'two'), default='base')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    target = ROOT / 'gpss'
    target.mkdir(exist_ok=True)
    baseline = Case('exp', 10, (40, 40), (1, 1), (0, 2), ('h2.6', 'exp'), split=True)
    if args.kind:
        if args.kind == 'baseline':
            case = baseline
        elif args.kind == 'part1':
            laws = ('h2.6', 'exp') if args.service == 'base' else (args.service,) * 2
            case = split_case(args.load, args.arrival, laws, tuple(args.buffers))
        elif args.kind == 'shared':
            scale = math.sqrt(args.servers) if args.fixed_load else 1
            law = 'exp' if args.service == 'base' else args.service
            case = Case('exp', LAB1['mean']/scale, (LAB1['mean']*args.load*scale,),
                        (args.servers,), (None if args.unlimited else 2,), (law,))
        else:
            law = 'exp' if args.service == 'base' else args.service
            design = {'base': {}, 'fast': {'means': (5, 12, 15.5, 25)},
                      'two': {'servers': (2, 2, 1, 1)}}[args.design]
            case = network_case(args.population if args.kind == 'closed' else 0, args.rate,
                                law, args.arrival, **design)
        filename = args.out or target / f'{args.kind}_custom.txt'
        filename.write_text(model(case), encoding='ascii')
        if case.arrival == 'trace':
            (filename.parent / 'lab1_trace.txt').write_text(''.join(f'{x:.17g}\n' for x in TRACE), encoding='ascii')
        return
    examples = {'p1_baseline': baseline, 'p1_trace': split_case(.75, 'trace'),
                'p1_fitted': split_case(.75, 'hypo'), 'p1_poisson': split_case(.75),
                'p2_closed_exp': network_case(pop=8), 'p2_open_exp': network_case(x=.019898303)}
    for law in ('erlang', 'h2'):
        examples[f'p2_closed_{law}'] = network_case(pop=8, law=law)
        examples[f'p2_open_{law}'] = network_case(x=.016994511, law=law)
    for name, case in examples.items():
        (target / f'{name}.txt').write_text(model(case), encoding='ascii')
    (target / 'lab1_trace.txt').write_text(''.join(f'{x:.17g}\n' for x in TRACE), encoding='ascii')


if __name__ == '__main__':
    main()
