"""Gateway integration checks, with no external network required."""
from starlette.requests import Request

from gateway.main import identify


def request(headers=(),client=('127.0.0.2',6000)):
    return Request({'type':'http','headers':[(k.encode(),v.encode()) for k,v in headers], 'client':client})


def test_identity_falls_back_to_peer_ip_without_key():
    assert identify(request())==('127.0.0.2','default')


def test_api_key_beats_peer_ip_for_identity():
    assert identify(request([('x-api-key','abc'),('x-tier','paid')]))==('abc','paid')


def test_health_reports_active_components(app_client):
    c,state,_=app_client()
    h=c.get('/health').json()
    assert h['status']=='ok' and h['limiter_backend']==state.limiter.backend
    assert 'catalog-py' in h['upstreams'] and 'pricing-java' in h['upstreams']


def test_metrics_expose_every_subsystem(app_client):
    c,_,_=app_client()
    assert set(c.get('/metrics').json())=={'telemetry','limiter','anomaly','explainer','breakers','store'}


def test_events_feed_records_traffic(app_client):
    c,_,_=app_client()
    assert c.get('/api/catalog/items',headers={'x-api-key':'test'}).status_code==200
    e=c.get('/events').json()['events'][0]
    assert e['client_id']=='test' and e['status']==200
    assert c.get('/clients').json()['clients'][0]['client_id']=='test'


def test_dashboard_served_at_root(app_client):
    c,_,_=app_client()
    r=c.get('/')
    assert r.status_code==200 and 'text/html' in r.headers['content-type']
    assert 'Sentinel Gateway' in r.text and 'Simulate a scanner' in r.text
