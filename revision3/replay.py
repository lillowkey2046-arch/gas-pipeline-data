"""Rebuild and check the supplementary analysis from the repository root. Original files are read only."""
import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def run(script, *args):
    print('Running', script.relative_to(ROOT), flush=True)
    subprocess.run([sys.executable, '-B', str(script), *map(str, args)], cwd=ROOT,
                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'), check=True)


def check(path):
    refs = {}
    for row in (HERE/'REFERENCE.sha256').read_text(encoding='utf-8').splitlines():
        digest, name = row.split('  ', 1)
        if name in refs or not (path/name).resolve().is_relative_to(path.resolve()):
            raise ValueError(name)
        refs[name] = digest
    observed = {p.relative_to(path).as_posix() for p in path.rglob('*') if p.is_file() and p.name!='.DS_Store'}
    if path.resolve() == HERE.resolve():
        observed = observed.intersection(refs)
    if set(refs) != observed:
        raise ValueError(f'Unexpected or missing result files {set(refs)^observed}')
    failed = []
    for name, h in refs.items():
        with (path/name).open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest()!=h:
                failed.append(name)
    if failed:
        raise ValueError(f'Results differ from the reference run in {failed}. Check environment and per-case values before use.')
    print(f'All {len(refs)} supplementary result files match the reference run byte for byte.')


def main(args):
    d = args.output.resolve()
    if args.check_only:
        check(d)
        return
    d.mkdir(parents=True, exist_ok=False)
    if args.workers < 1:
        raise ValueError('Use a positive number of CPU workers')
    run(ROOT/'release/verify.py')
    run(ROOT/'examples/quickstart.py','--predict')
    run(HERE/'model_data/build.py', ROOT, d/'model_data/results')
    run(HERE/'model_data/read.py', d/'model_data/results','--verify')
    run(HERE/'science/analyze.py', ROOT, d/'science/tables')
    run(HERE/'science/paired_peaks.py', ROOT, d/'science/paired', '--tables', d/'science/tables')
    run(HERE/'robustness/buffer.py', ROOT, d/'robustness/tables')
    e = d/'evaluation'
    run(HERE/'evaluation/run.py', ROOT, e/'raw', '--workers', args.workers)
    run(HERE/'evaluation/score.py', e/'raw', e/'scores')
    run(HERE/'evaluation/verify.py', ROOT, e/'raw', e/'ambiguity.csv')
    check(d)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,help='New result folder or existing results with --check-only')
    parser.add_argument('--workers',type=int,default=1,help='Concurrent single-thread GRU jobs')
    parser.add_argument('--check-only',action='store_true',help='Check existing results without refitting')
    main(parser.parse_args())

