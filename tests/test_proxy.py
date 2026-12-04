"""Routing, retries and breaker contract from the source PDF."""
import asyncio

import httpx

from gateway.config import UpstreamConfig
from gateway.proxy import BreakerState, CircuitBreaker, Proxy


def test_requests_route_to_right_upstream(app_client):
    c,_,calls=app_client()
    for path,host in [('/api/catalog/items','catalog.test'),('/api/pricing/quote','pricing.test')]:
        r=c.get(path)
        assert r.status_code==200 and r.json()['upstream']==host
    assert [r.url.host for r in calls]==['catalog.test','pricing.test']


def test_unknown_prefix_is_404_not_proxy_attempt(app_client):
    c,_,calls=app_client()
    assert c.get('/api/unknown').status_code==404
    assert not calls


def test_hop_by_hop_headers_stripped():
    headers={'Connection':'close','Keep-Alive':'timeout=2','Transfer-Encoding':'chunked','Host':'bad','Authorization':'Bearer demo','X-Test':'yes','content-length':'3'}
    assert Proxy._clean_headers(headers)=={'Authorization':'Bearer demo','X-Test':'yes'}


def test_only_idempotent_methods_retry():
    for method in ('GET','HEAD','OPTIONS','PUT','DELETE'):
        assert Proxy._retryable(method,503,None)
        assert not Proxy._retryable(method,400,None)
    for method in ('POST','PATCH'): assert not Proxy._retryable(method,503,None)


def test_connection_errors_retry_for_idempotent_methods_only():
    err=httpx.ConnectError('offline')
    assert Proxy._retryable('GET',None,err)
    assert not Proxy._retryable('POST',None,err)


def test_breaker_opens_after_consecutive_failures():
    async def run():
        b=CircuitBreaker(2,30)
        await b.record(False); assert b.state==BreakerState.CLOSED
        await b.record(False); assert b.state==BreakerState.OPEN and not await b.allow()
    asyncio.run(run())


def test_success_resets_failure_run():
    async def run():
        b=CircuitBreaker(2,30)
        await b.record(False); await b.record(True); await b.record(False)
        assert b.state==BreakerState.CLOSED and b.consecutive_failures==1
    asyncio.run(run())


def test_failed_probe_reopens_breaker():
    async def run():
        b=CircuitBreaker(1,0)
        await b.record(False); assert await b.allow() and b.state==BreakerState.HALF_OPEN
        await b.record(False); assert b.state==BreakerState.OPEN and b.trips==2
    asyncio.run(run())


def test_successful_probe_closes_breaker():
    async def run():
        b=CircuitBreaker(1,0)
        await b.record(False); assert await b.allow()
        await b.record(True); assert b.state==BreakerState.CLOSED and await b.allow()
    asyncio.run(run())


def test_half_open_admits_exactly_one_probe():
    async def run():
        b=CircuitBreaker(1,0); await b.record(False)
        assert sum(await asyncio.gather(*(b.allow() for _ in range(20))))==1
    asyncio.run(run())


def test_dead_upstream_trips_its_breaker_and_not_other(app_client):
    def handler(req):
        if req.url.host=='dead.test': raise httpx.ConnectError('offline',request=req)
        return httpx.Response(200, json={'ok':True},request=req)
    ups=[UpstreamConfig('dead','http://dead.test','/api/pricing',breaker_threshold=1),UpstreamConfig('alive','http://alive.test','/api/catalog')]
    c,state,calls=app_client(handler=handler,upstreams=ups,capacity=30)
    r=c.get('/api/pricing/quote',headers={'x-tier':'default'})
    assert r.status_code==502 and int(r.headers['x-sentinel-attempts'])==3
    n=len(calls)
    assert c.get('/api/pricing/quote').status_code==503 and len(calls)==n
    assert c.get('/api/catalog/items').status_code==200
    assert state.proxy.breakers['dead'].state==BreakerState.OPEN
    assert state.proxy.breakers['alive'].state==BreakerState.CLOSED
