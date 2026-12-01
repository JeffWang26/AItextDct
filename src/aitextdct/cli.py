"""Command-line entry point for the five-prompt experiment."""
import argparse
from contextlib import contextmanager
import fcntl
import json
from pathlib import Path
import re
import subprocess
import sys

from .protocol import ROOT, Run, settings


@contextmanager
def exclusive(run):
    with (run.work/'worker.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError(f'{run.name}: a worker is already active') from error
        yield


def run_name(value):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', value):
        raise argparse.ArgumentTypeError('use letters, numbers, underscores or hyphens')
    return value


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('must be positive')
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='step', required=True)
    prepare_parser = commands.add_parser('prepare', help='freeze requests and estimate cost offline')
    modes = prepare_parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--limit', type=positive, help='number of distinct authors per dataset')
    modes.add_argument('--full', action='store_true', help='all eligible distinct authors per dataset')
    source_dir = ROOT/'data/hf'/settings()['source']['repo_id'].split('/')[-1]
    prepare_parser.add_argument('--data-dir', type=Path, default=source_dir)
    for command in ('start', 'run'):
        sub = commands.add_parser(command, help='start in the background' if command == 'start' else 'run in this process')
        sub.add_argument('--workers', type=positive, default=8)
        sub.add_argument('--max-cost', type=float, required=True, help='estimated total cost cap in USD')
        sub.add_argument('--smoke', action='store_true', help='only the first author per dataset (45 calls)')
    commands.add_parser('status', help='read the latest progress')
    commands.add_parser('report', help='regenerate reports from final scores without API calls')
    for command in commands.choices.values():
        command.add_argument('name', type=run_name)
    args = parser.parse_args(argv)
    run = Run(args.name)
    try:
        dispatch(args, run)
    except (ValueError, FileNotFoundError) as error:
        parser.exit(1, f'{error}\n')


def dispatch(args, run):
    if args.step == 'prepare':
        from .prepare import prepare
        run.work.mkdir(parents=True, exist_ok=True)
        with exclusive(run):
            prepare(run, args.data_dir.resolve(), args.limit)
        return
    if args.step == 'report':
        from .report import regenerate
        protocol = json.loads((run.output/'protocol.json').read_text())
        regenerate(run.output, protocol)
        return
    if args.step == 'status':
        status = run.work/'status.json'
        prepared = run.work/'protocol.json'
        if status.exists() or prepared.exists():
            print((status if status.exists() else prepared).read_text())
        else:
            final = run.output/'protocol.json'
            print(json.dumps({'state': 'complete', 'calls': json.loads(final.read_text())['calls'],
                              'report': str(run.output/'report.md')}, indent=2))
        return
    if not 0 < args.max_cost < float('inf'):
        raise ValueError('--max-cost must be positive and finite')
    protocol = json.loads((run.work/'protocol.json').read_text())
    if args.step == 'run':
        from .runner import execute
        with exclusive(run):
            execute(run, protocol, args.workers, args.max_cost, args.smoke)
        return
    command = [sys.executable, '-u', str(ROOT/'run.py'), 'run', run.name,
               '--workers', str(args.workers), '--max-cost', str(args.max_cost)]
    if args.smoke:
        command.append('--smoke')
    if Path('/usr/bin/caffeinate').is_file():
        command = ['/usr/bin/caffeinate', '-i', *command]
    with exclusive(run), (run.work/'run.log').open('a', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    print(f'Background PID {process.pid}. Log: {run.work / "run.log"}', flush=True)
