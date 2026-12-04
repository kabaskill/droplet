#!/usr/bin/env python3
"""Run from the repository venv: .venv/bin/python scripts/dev.py [start|stop|status]."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / '.local-data' / 'dev'
STATE.mkdir(parents=True, exist_ok=True)
load_dotenv(ROOT / '.env.local')
sys.path.insert(0, str(ROOT))
from backend.schedules import DEFAULT_SCHEDULES, calendar
COMPOSE = ['podman', 'compose', '-f', str(ROOT / 'compose.yml'), '--env-file', str(ROOT / '.env.local')]
SERVICES = {
    'auth': (['node', '--env-file=' + str(ROOT / '.env.local'), 'src/server.ts'], ROOT / 'auth'),
    'api': ([sys.executable, '-m', 'uvicorn', 'backend.asgi:app', '--host', '127.0.0.1', '--port', '15000'], ROOT),
    'frontend': (['vp', 'dev', '--host', '127.0.0.1', '--port', '5173', '--strictPort'], ROOT / 'frontend'),
}

def running(name):
    path = STATE / (name + '.pid')
    if not path.exists():
        return None
    pid, started = path.read_text().split()
    try:
        # PID plus Linux process start ticks prevents signalling a reused PID.
        actual = Path('/proc', pid, 'stat').read_text().rsplit(')', 1)[1].split()
        if actual[19] == started and actual[0] != 'Z':
            return int(pid)
    except FileNotFoundError:
        pass
    return None

def timers(action):
    for source in DEFAULT_SCHEDULES:
        unit = f'droplet-dev-sync-{source}'
        if action == 'start':
            exists = subprocess.run(['systemctl', '--user', 'is-active', '--quiet', unit + '.timer']).returncode == 0
            if exists:
                continue
            subprocess.run([
                'systemd-run', '--user', '--collect', '--unit=' + unit,
                '--on-calendar=' + calendar(source), '--timer-property=Persistent=true',
                '--property=Type=oneshot', '--property=Restart=on-failure',
                '--property=RestartSec=10min', '--property=TimeoutStartSec=6h',
                '--working-directory=' + str(ROOT), sys.executable, '-m', 'backend.cli',
                '--env-file', str(ROOT / '.env.local'), 'sync', '--source', source,
            ], check=True)
        else:
            subprocess.run(['systemctl', '--user', action, unit + '.timer', unit + '.service'], check=False)

    unit = 'droplet-dev-cache-warm'
    if action == 'start':
        exists = subprocess.run(['systemctl', '--user', 'is-active', '--quiet', unit + '.timer']).returncode == 0
        if not exists:
            subprocess.run([
                'systemd-run', '--user', '--collect', '--unit=' + unit,
                '--on-calendar=*-*-* *:0/2:00', '--timer-property=Persistent=true',
                '--property=Type=oneshot', '--property=TimeoutStartSec=3min',
                '--working-directory=' + str(ROOT), sys.executable, '-m', 'backend.cli',
                '--env-file', str(ROOT / '.env.local'), 'warm-cache',
            ], check=True)
    else:
        subprocess.run(['systemctl', '--user', action, unit + '.timer', unit + '.service'], check=False)


def start():
    subprocess.run(COMPOSE + ['up', '-d', '--wait', '--remove-orphans'], cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'], cwd=ROOT, check=True)
    subprocess.run(['node', '--env-file=' + str(ROOT / '.env.local'), 'src/migrate.ts'], cwd=ROOT / 'auth', check=True)
    env = {**os.environ, 'VITE_API_PROXY_TARGET': 'http://127.0.0.1:15000'}
    for name, (command, cwd) in SERVICES.items():
        if running(name):
            continue
        with (STATE / (name + '.log')).open('ab') as log:
            p = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        ticks = Path('/proc', str(p.pid), 'stat').read_text().rsplit(')', 1)[1].split()[19]
        (STATE / (name + '.pid')).write_text(f'{p.pid} {ticks}')
    time.sleep(2)
    failed = [name for name in SERVICES if not running(name)]
    if failed:
        raise SystemExit(f'Services failed: {failed}. See {STATE}/*.log')
    timers('start')
    print('Droplet: http://localhost:5173/ — logs:', STATE)

def stop():
    timers('stop')
    for name in reversed(SERVICES):
        if pid := running(name):
            os.killpg(pid, signal.SIGTERM)
    subprocess.run(COMPOSE + ['stop'], cwd=ROOT, check=True)

if __name__ == '__main__':
    action = sys.argv[1] if len(sys.argv) > 1 else 'start'
    if action == 'start':
        start()
    elif action == 'stop':
        stop()
    elif action == 'status':
        timers('status')
        for name in SERVICES:
            print(name, 'running' if running(name) else 'stopped')
    else:
        raise SystemExit('Usage: scripts/dev.py [start|stop|status]')
