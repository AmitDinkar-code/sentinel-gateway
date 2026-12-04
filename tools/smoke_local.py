"""Run the gateway + Python catalog over real loopback HTTP.

Reconstructed verification helper (not an original Appendix A listing). Java is
intentionally absent in this smoke test; the resulting circuit-breaker behavior is
checked instead of claiming the full polyglot deployment was tested. Only sends
synthetic demo traffic to local child processes owned by this script.

Run from the project root after building the extension:
    python tools/smoke_local.py
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import random
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bench.demo_traffic import normal_traffic, scanner_traffic  # noqa: E402


def unused_ports(count: int) -> list[int]:
    sockets = []
    try:
        for _ in range(count):
            sock = socket.socket()
            sock.bind(('127.0.0.1', 0))
            sockets.append(sock)
        return [s.getsockname()[1] for s in sockets]
    finally:
        for sock in sockets:
            sock.close()


def status_counts(statuses: list[int]) -> dict[str, int]:
    return {str(s): statuses.count(s) for s in sorted(set(statuses))}


def main() -> int:
    gateway_port, catalog_port, absent_pricing_port = unused_ports(3)
    base = f'http://127.0.0.1:{gateway_port}'
    catalog_base = f'http://127.0.0.1:{catalog_port}'
    env = {**os.environ,
           'CATALOG_HOST': '127.0.0.1', 'CATALOG_PORT': str(catalog_port),
           'CATALOG_FAIL_RATE': '0', 'CATALOG_LATENCY_MS': '0',
           'SENTINEL_UPSTREAM_PY': catalog_base,
           'SENTINEL_UPSTREAM_JAVA': f'http://127.0.0.1:{absent_pricing_port}',
           'SENTINEL_JAVA_DEPLOYED': '0', 'SENTINEL_LLM_PROVIDER': 'offline',
           'SENTINEL_LIMITER_BACKEND': 'native', 'PYTHONUNBUFFERED': '1'}
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / 'smoke.db'
        env['SENTINEL_DB'] = str(db)
        with open(Path(tmp) / 'catalog.log', 'w+') as catalog_log, open(Path(tmp) / 'gateway.log', 'w+') as gateway_log:
            processes = [
                subprocess.Popen([sys.executable, 'services/python-service/app.py'], cwd=ROOT, env=env,
                                 stdout=catalog_log, stderr=subprocess.STDOUT),
                subprocess.Popen([sys.executable, '-m', 'uvicorn', 'gateway.main:app', '--host', '127.0.0.1',
                                  '--port', str(gateway_port), '--log-level', 'warning'], cwd=ROOT, env=env,
                                 stdout=gateway_log, stderr=subprocess.STDOUT),
            ]
            try:
                with httpx.Client(timeout=5, trust_env=False) as client:
                    for _ in range(80):
                        try:
                            if client.get(base + '/health').status_code == 200 and client.get(catalog_base + '/health').status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(.15)
                    else:
                        raise RuntimeError('Gateway or catalog did not start')
                    health = client.get(base + '/health').json()
                    assert health['limiter_backend'] == 'native'
                    # Control traffic must establish a baseline before injecting unusual traffic.
                    normals = normal_traffic(client, base, random.Random(20260910))
                    assert all(s == 200 for s in normals)
                    scan = scanner_traffic(client, base)
                    assert all(s in (404, 429) for s in scan)
                    time.sleep(.4)
                    events = client.get(base + '/events?limit=400').json()['events']
                    normal_clients = {'acme','globex','initech','umbrella','hooli','stark','wayne','tyrell'}
                    normal_flagged = sorted({e['client_id'] for e in events if e['flagged']} & normal_clients)
                    scan_flagged = any(e['flagged'] and e['client_id']=='scanner-bot' for e in events)
                    # Assert the underlying detection path works; retain exact outcomes rather than
                    # replacing them with results from the reference PDF.
                    assert scan_flagged, 'scanner was not flagged'
                    assert not normal_flagged, f'normal clients flagged: {normal_flagged}'
                    with sqlite3.connect(db) as conn:
                        row = conn.execute('SELECT e.request_id FROM explanations e JOIN requests r ON r.id=e.request_id WHERE r.client_id=? LIMIT 1', ('scanner-bot',)).fetchone()
                    assert row, 'flagged scanner did not get an explanation'
                    explain = client.get(f'{base}/explain/{row[0]}').json()
                    assert explain['provider']=='offline' and explain['text']
                    catalog = client.get(base+'/api/catalog/items?limit=3',headers={'x-api-key':'smoke-client','x-tier':'paid'})
                    assert catalog.status_code == 200 and len(catalog.json()['items']) == 3
                    assert client.get(base+'/api/unknown').status_code == 404
                    assert client.get(base+'/').status_code == 200
                    hdr={'x-api-key':'smoke-burst','x-tier':'free'}
                    with httpx.Client(timeout=10, trust_env=False, limits=httpx.Limits(max_connections=30)) as shared:
                        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
                            burst=list(pool.map(lambda _:shared.get(base+'/api/catalog/search?q=Cobalt',headers=hdr).status_code, range(60)))
                    assert burst.count(429)>20 and not any(s>=500 for s in burst)
                    pricing=[client.get(base+'/api/pricing/quote?itemId=1',headers={'x-api-key':'smoke-price','x-tier':'paid'}).status_code for _ in range(6)]
                    assert pricing[-1]==503
                    assert client.get(base+'/api/catalog/items?limit=1').status_code==200
                    time.sleep(.4)
                    metrics=client.get(base+'/metrics').json()
                    breakers={k:v['state'] for k,v in metrics['breakers'].items()}
                    assert breakers['pricing-java']=='open' and breakers['catalog-py']=='closed'
                    result={
                        'scope':'Real localhost HTTP smoke test; Java pricing backend deliberately absent. Not the full four-phase experiment.',
                        'limiter_backend':health['limiter_backend'], 'detector':metrics['anomaly']['detector'],
                        'normal_traffic':status_counts(normals),'scanner_traffic':status_counts(scan),
                        'scanner_flagged':scan_flagged,'normal_clients_flagged':normal_flagged,
                        'explanation_provider':explain['provider'],
                        'catalog':{'status':catalog.status_code,'items_returned':len(catalog.json()['items']),'total':catalog.json()['total']},
                        'dashboard_status':200,'unknown_route_status':404,'burst':status_counts(burst),
                        'pricing_with_absent_backend':pricing,'breakers':breakers,
                        'telemetry':metrics['telemetry']['counters'],'store':metrics['store']['summary'] if 'summary' in metrics['store'] else metrics['store'],
                        'passed':True,
                    }
                    dest=ROOT/'outputs'/'reproduced_e2e.json'
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    dest.write_text(json.dumps(result,indent=2)+'\n')
                    print(json.dumps(result,indent=2))
            finally:
                for process in processes:
                    process.terminate()
                for process in processes:
                    try: process.wait(5)
                    except subprocess.TimeoutExpired: process.kill(); process.wait()
                for log in (catalog_log,gateway_log):
                    log.seek(0)
                    messages=log.read().strip()
                    if messages: print(messages[-2000:],file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
