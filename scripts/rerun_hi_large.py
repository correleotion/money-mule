"""Run notebook 11's September experiment unchanged in a fresh output folder.

Usage: .venv/Scripts/python.exe -u scripts/rerun_hi_large.py
"""
import contextlib
from datetime import datetime
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys
import traceback


def main():
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    sys.path.insert(0, str(root))
    logs = root / 'data/processed/hi_large_reruns'
    logs.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    runtime = {
        'python': sys.version, 'platform': platform.platform(),
        'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions()},
        'environment': {k: os.environ.get(k) for k in
                        ['PYTHONHASHSEED', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS']},
        'notebook': 'notebooks/11_hi_large_experiment.ipynb',
        'override': "MODE = 'experiment'",
    }
    (logs / f'{stamp}_runtime.json').write_text(json.dumps(runtime, indent=2), encoding='utf-8')
    notebook = json.loads((root / runtime['notebook']).read_text(encoding='utf-8'))
    namespace = {'__name__': '__main__'}
    with (logs / f'{stamp}.log').open('w', encoding='utf-8', buffering=1) as log:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            try:
                for index, cell in enumerate(notebook['cells']):
                    if cell['cell_type'] != 'code':
                        continue
                    source = ''.join(cell['source'])
                    source = source.replace("MODE = 'profile'", "MODE = 'experiment'", 1)
                    print(f'[{datetime.now().isoformat()}] Cell {index}: {cell.get("id", "")}', flush=True)
                    exec(compile(source, f'{runtime["notebook"]}:cell{index}', 'exec'), namespace)
                    if 'OUT' in namespace:
                        (logs / f'{stamp}_output.txt').write_text(str(namespace['OUT']), encoding='utf-8')
                output = namespace['OUT']
                (output / 'rerun_runtime.json').write_text(json.dumps(runtime, indent=2), encoding='utf-8')
                print(f'COMPLETE: {output}', flush=True)
            except BaseException:
                traceback.print_exc()
                raise


if __name__ == '__main__':
    main()
