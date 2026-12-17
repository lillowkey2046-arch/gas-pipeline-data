"""Reconstruct the optional local NPZ without changing any original or reference tables."""
from pathlib import Path
import shutil
import sys
import tempfile
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
dest = HERE/'results'
target = dest/'pressure.npz'
if __name__ == '__main__':
    if not target.exists():
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)/'derived'
            subprocess.run([sys.executable,'-B',str(HERE/'build.py'),str(ROOT),str(out)],check=True)
            for ref in dest.iterdir():
                if ref.is_file() and not ref.name.startswith('.') and ref.read_bytes() != (out/ref.name).read_bytes():
                    raise ValueError(f'Unexpected difference in {ref.name}')
            with target.open('xb') as f, (out/'pressure.npz').open('rb') as source:
                shutil.copyfileobj(source,f)
    subprocess.run([sys.executable,'-B',str(HERE/'read.py'),str(dest),'--verify'],check=True)

