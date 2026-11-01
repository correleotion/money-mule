"""Run the AML investigation workspace on your own computer from the demo bundle (Windows, macOS, Linux).

    python scripts/run_demo.py            # Windows: py scripts/run_demo.py

Needs Python 3.11+, the unzipped demo bundle (catalog + built frontend) and internet on the first run only.
Optional: --neo4j also starts the graph database (needs Docker Desktop with about 6 GB of memory and ~2.5 GB disk).
Creates .venv-demo, installs deploy/requirements.txt, starts the local server and opens the browser.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_PYTHON = (3, 11)
REQUIREMENTS = ROOT / 'deploy/requirements.txt'
MIN_DOCKER_BYTES = 6 * 10**9      # the Neo4j import container is capped at 5 GB, the running graph at 4 GB
BUNDLE_HINT = ('Unzip aml-demo-bundle.zip at the repository root (the data/ and app/ folders must merge into the '
               'project). If you only have the repository, ask the person who shared this for the zip.')


def required_files(root=ROOT):
    return [(root / 'data/processed/investigation_catalog/catalog.sqlite', 'the demo catalog'),
            (root / 'app/web/dist/index.html', 'the built web app')]


def missing_files(root=ROOT):
    return [f'{label}: {path}' for path, label in required_files(root) if not path.exists()]


def venv_python(venv_dir):
    return Path(venv_dir) / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def requirements_fingerprint(path=REQUIREMENTS):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ensure_environment(venv_dir, requirements=REQUIREMENTS):
    python = venv_python(venv_dir)
    if not python.exists():
        print(f'Creating virtual environment {venv_dir} ...', flush=True)
        venv.EnvBuilder(with_pip=True).create(str(venv_dir))
    marker = Path(venv_dir) / '.requirements-installed'
    fingerprint = requirements_fingerprint(requirements)
    if not marker.exists() or marker.read_text() != fingerprint:
        print('Installing packages (first run only, needs internet) ...', flush=True)
        subprocess.check_call([str(python), '-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-r', str(requirements)])
        marker.write_text(fingerprint)
    return python


def docker_status():
    """(ready, message). Never raises: a missing/stopped Docker only means the app uses its catalog fallback."""
    if shutil.which('docker') is None:
        return False, 'Docker is not installed. Install Docker Desktop (https://www.docker.com/products/docker-desktop/), start it, then rerun with --neo4j.'
    try:
        result = subprocess.run(['docker', 'info', '--format', '{{.MemTotal}}'], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False, 'Docker did not respond. Start Docker Desktop and wait until it reports "running".'
    if result.returncode != 0:
        return False, 'Docker Desktop is installed but not running. Start it, wait until it reports "running", then rerun with --neo4j.'
    try:
        memory = int(result.stdout.strip())
    except ValueError:
        memory = 0
    if memory < MIN_DOCKER_BYTES:
        return False, (f'Docker only has {memory / 1e9:.1f} GB of memory; Neo4j needs about 6 GB or more. '
                       'Raise it in Docker Desktop > Settings > Resources (Windows/WSL2: memory= in %UserProfile%\\.wslconfig).')
    return True, f'Docker is ready ({memory / 1e9:.1f} GB memory).'


def start_neo4j(python):
    """Import the local catalog into Neo4j (first run: several minutes, ~2.5 GB disk) and start it."""
    print('Starting Neo4j (first run imports the catalog and can take several minutes) ...', flush=True)
    try:
        subprocess.check_call([str(python), 'scripts/start_kg.py'], cwd=str(ROOT))
        return True
    except (subprocess.CalledProcessError, OSError) as error:
        print(f'Neo4j could not be started ({error}). Continuing without it: the graph panel uses the local index.', flush=True)
        return False


def wait_for_server(port, process, timeout=90):
    url = f'http://127.0.0.1:{port}/api/health'
    deadline = time.time() + timeout
    while time.time() < deadline:
        if process.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return True
        except OSError:
            time.sleep(0.5)
    return False


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--venv', default=str(ROOT / '.venv-demo'))
    parser.add_argument('--neo4j', action='store_true', help='also start Neo4j in Docker (optional; needs Docker Desktop)')
    args = parser.parse_args()
    if sys.version_info < MIN_PYTHON:
        sys.exit(f'Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required (this is {sys.version.split()[0]}).')
    missing = missing_files()
    if missing:
        sys.exit('Missing files:\n  - ' + '\n  - '.join(missing) + '\n' + BUNDLE_HINT)
    python = ensure_environment(args.venv)
    if args.neo4j:
        ready, message = docker_status()
        print(message, flush=True)
        if ready:
            start_neo4j(python)
        else:
            print('Continuing without Neo4j: the graph panel uses the local index.', flush=True)
    environment = dict(os.environ, HOST='127.0.0.1', PORT=str(args.port), PYTHONIOENCODING='utf-8')
    process = subprocess.Popen([str(python), '-m', 'src.visualization.investigation_server'], cwd=str(ROOT), env=environment)
    try:
        if not wait_for_server(args.port, process):
            sys.exit('The server did not start. Is port %d already in use? Try --port 8766.' % args.port)
        url = f'http://127.0.0.1:{args.port}/'
        print(f'\nReady: {url}\nPress Ctrl+C to stop.', flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        process.wait()
    except KeyboardInterrupt:
        print('\nStopping...')
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == '__main__':
    main()
