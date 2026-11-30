"""Host-only installer. Run after the exact green application image is deployed.

No credentials, resolved application environment, data or raw Docker output is printed.
Existing production.env is never edited. Configurations are backed up before changes.
"""

import json
import os
import secrets
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path('/opt/clubops')
CONFIG = Path(__file__).resolve().parent


def command(*args: str) -> str:
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError('Monitoring command failed; private host diagnostics required')
    return result.stdout


def install() -> None:
    os.umask(0o077)
    original = BASE / 'compose.yaml'
    caddy = BASE / 'Caddyfile'
    dc = ['docker', 'compose', '-p', 'clubops-prod', '-f', str(original)]
    config = json.loads(command(*dc, 'config', '--format', 'json'))
    app = config['services']['app']
    image = app['image']
    assert image.startswith('clubops:')
    assert command('docker', 'image', 'inspect', image, '--format', '{{index .Config.Labels "org.opencontainers.image.revision"}}').strip()
    mounts = [v for v in app['volumes'] if v['target'] == '/var/data']
    assert len(mounts) == 1
    logdir = BASE / 'monitoring-logs'
    logdir.mkdir(mode=0o700, exist_ok=True)
    environment = BASE / 'monitoring.env'
    if not environment.exists():
        environment.write_text('CLUBOPS_MONITORING_PASSWORD=' + secrets.token_urlsafe(36) + '\n')
    values = dict(line.split('=', 1) for line in environment.read_text().splitlines() if '=' in line)
    values.update(CLUBOPS_MONITORING_IMAGE=image, CLUBOPS_MONITORING_LOG_DIR=str(logdir),
                  CLUBOPS_MONITORING_DATA_DIR=mounts[0]['source'],
                  CLUBOPS_MONITORING_URL='https://clubops-aub-chris.swedencentral.cloudapp.azure.com/monitoring/')
    environment.write_text(''.join(k+'='+v+'\n' for k,v in values.items()))
    os.chmod(environment, 0o600)
    stack = ['docker','compose','-p','clubops-monitoring','--env-file',str(environment),'-f',str(CONFIG/'compose.yaml')]
    # Private network/volumes only: the existing HTTPS proxy is the sole public entry.
    command(*stack, 'config', '--quiet')
    command(*stack, 'run', '--rm', '--no-deps', '--entrypoint', 'promtool', 'prometheus', 'check', 'config', '/etc/prometheus/prometheus.yml')
    command(*stack, 'up', '-d')
    overlay = CONFIG / 'application-overlay.json'
    overlay.write_text(json.dumps({'services':{'app':{'environment':{'CLUBOPS_OBSERVABILITY_CONFIG':'/etc/clubops-monitoring/request-log.caddy'},
        'volumes':[str(CONFIG/'request-log.caddy')+':/etc/clubops-monitoring/request-log.caddy:ro',str(logdir)+':/var/log/clubops']}}}))
    merged = command(*dc, '-f', str(overlay), 'config', '--no-env-resolution', '--format', 'json')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = BASE / ('compose.before-monitoring-'+stamp)
    shutil.copy2(original, backup)
    proxy_backup = BASE / ('Caddyfile.before-monitoring-'+stamp)
    shutil.copy2(caddy, proxy_backup)
    try:
        original.write_text(merged)
        command(*dc, 'run', '--rm', '--no-deps', '--entrypoint','caddy','app','validate','--config','/app/web/Caddyfile','--adapter','caddyfile')
        command(*dc, 'up', '-d', '--force-recreate', 'app')
        text = caddy.read_text()
        if '# ClubOps monitoring' not in text:
            assert text.count('reverse_proxy app:10000') == 1
            text = text.replace('reverse_proxy app:10000', '# ClubOps monitoring\n\t@monitoring path /monitoring /monitoring/*\n\thandle @monitoring {\n\t\treverse_proxy clubops-monitoring-grafana-1:3000\n\t}\n\thandle {\n\t\treverse_proxy app:10000\n\t}')
            caddy.write_text(text)
        command(*dc, 'exec', '-T', 'https', 'caddy', 'validate', '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile')
        command(*dc, 'exec', '-T', 'https', 'caddy', 'reload', '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile')
        # Allow the first real scrape. No paid request or club-data write is made.
        time.sleep(20)
        print(json.dumps({'monitoring_installed':True,'app_image':image,'production_environment_untouched':True,'public_ports_added':0}))
    except Exception:
        shutil.copy2(backup, original)
        shutil.copy2(proxy_backup, caddy)
        command(*dc, 'up', '-d', '--force-recreate', 'app')
        command(*dc, 'exec', '-T', 'https', 'caddy', 'reload', '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile')
        raise


if __name__ == '__main__':
    install()
