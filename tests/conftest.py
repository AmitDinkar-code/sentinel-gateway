"""Fixtures reconstructed from the test specification in Chapter 18 of Book 3."""
from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from gateway.config import Settings, UpstreamConfig
from gateway.main import create_app
from gateway.proxy import Proxy
from gateway.ratelimit.limiter import NATIVE_AVAILABLE
from gateway.ratelimit.python_bucket import PythonRegistry


@pytest.fixture(params=['python', 'native'])
def backend(request):
    if request.param == 'native' and not NATIVE_AVAILABLE:
        pytest.skip('native extension not built')
    return request.param


def make_registry(backend, capacity=3, rate=1e-6, algorithm='token_bucket', stripes=16):
    if backend == 'native':
        import sentinel_native as native
        kind = native.Algorithm.TOKEN_BUCKET if algorithm == 'token_bucket' else native.Algorithm.SLIDING_WINDOW
        return native.Registry(kind, capacity, rate, stripes)
    return PythonRegistry(algorithm, capacity, rate, stripes)


@pytest.fixture
def app_client(monkeypatch):
    """Use in-process transport so tests are independent of live ports/services."""
    clients = []
    def factory(backend=None, capacity=3, rate=1e-6, handler=None, upstreams=None):
        calls = []
        def default_handler(req):
            return httpx.Response(200, json={'upstream':req.url.host, 'path':req.url.path}, request=req)
        def dispatch(req):
            calls.append(req)
            return (handler or default_handler)(req)
        async def mock_start(self):
            self._client = httpx.AsyncClient(transport=httpx.MockTransport(dispatch))
        monkeypatch.setattr(Proxy, 'start', mock_start)
        cfg = Settings(db_path=':memory:', limiter_backend=backend, default_capacity=capacity,
                       default_refill=rate, upstreams=upstreams or [
                           UpstreamConfig('catalog-py','http://catalog.test','/api/catalog'),
                           UpstreamConfig('pricing-java','http://pricing.test','/api/pricing'),
                       ])
        app = create_app(cfg)
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client, app.state.sentinel, calls
    yield factory
    for c in reversed(clients):
        c.__exit__(None,None,None)


def request_event(ts=1.0, client='a', **changes):
    event = {'ts':ts, 'client_id':client, 'tier':'free', 'method':'GET', 'path':'/api/catalog/items',
             'status':200, 'latency_ms':10., 'limited':False, 'anomaly_score':0.1, 'flagged':False,
             'upstream':'catalog-py', 'reason':''}
    event.update(changes)
    return event
