"""Rate-limit contract, recreated from the original test descriptions."""
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from gateway.anomaly.features import FeatureExtractor
from gateway.ratelimit import limiter as limiter_module
from gateway.ratelimit.limiter import LimitPolicy, Limiter, NATIVE_AVAILABLE
from conftest import make_registry


def test_tokens_refill_over_time(backend):
    r = make_registry(backend, capacity=1, rate=10)
    assert r.check('a').allowed
    assert not r.check('a').allowed
    time.sleep(.13)
    assert r.check('a').allowed


def test_capacity_is_burst_limit(backend):
    r = make_registry(backend, capacity=5)
    assert [r.check('a').allowed for _ in range(7)] == [True]*5+[False]*2
    assert r.total_allowed == 5 and r.total_denied == 2


def test_denials_do_not_consume_tokens(backend):
    r = make_registry(backend, capacity=2)
    assert r.check('a').allowed
    d = r.check('a', 2)
    assert not d.allowed and d.tokens_remaining == pytest.approx(1, abs=1e-4)
    assert r.check('a').allowed


def test_clients_are_isolated(backend):
    r = make_registry(backend, capacity=1)
    assert r.check('a').allowed
    assert not r.check('a').allowed
    assert r.check('b').allowed


def test_tiers_do_not_share_buckets(backend):
    lim = Limiter(LimitPolicy('default',1,1e-6),backend)
    lim.add_tier_policy('free',LimitPolicy('free',1,1e-6))
    lim.add_tier_policy('paid',LimitPolicy('paid',2,1e-6))
    assert lim.check('a','/api/catalog/items','free').allowed
    assert not lim.check('a','/api/catalog/items','free').allowed
    assert lim.check('a','/api/catalog/items','paid').allowed


def test_separate_clients_get_separate_allowances(backend):
    lim = Limiter(LimitPolicy('default',2,1e-6),backend)
    for key in ('one','two','three'):
        assert [x.allowed for x in lim.check_batch([key]*3,'/api/catalog/items')] == [True,True,False]


def test_eviction_bounds_memory(backend):
    r = make_registry(backend)
    for i in range(30): r.check(str(i))
    assert r.size() == 30
    time.sleep(.002)
    assert r.evict_idle(0) == 30
    assert r.size() == 0


def test_forgetting_idle_clients_bounds_feature_memory():
    ex = FeatureExtractor(window=3, max_age_sec=10)
    for ts in range(6): ex.observe('old',ts,'/a','GET',200,1.,False,hour=12)
    ex.observe('new',20,'/a','GET',200,1.,False,hour=12)
    assert ex.history_size('old') == 3
    assert ex.forget_idle(20) == 1
    assert ex.history_size('old') == 0 and ex.history_size('new') == 1


def test_sliding_window_bounds_window(backend):
    r = make_registry(backend,capacity=3,rate=1,algorithm='sliding_window')
    assert [r.check('a').allowed for _ in range(4)] == [True,True,True,False]


@pytest.mark.skipif(not NATIVE_AVAILABLE, reason='native extension not built')
def test_backends_agree_on_long_sequence():
    py, native = (make_registry(b,capacity=7) for b in ('python','native'))
    keys=[str(i%23) for i in range(2000)]
    left=py.check_many(keys); right=native.check_many(keys)
    assert [x.allowed for x in left] == [x.allowed for x in right]
    assert [x.tokens_remaining for x in left] == pytest.approx([x.tokens_remaining for x in right], abs=.0001)
    assert py.total_allowed==native.total_allowed and py.total_denied==native.total_denied


@pytest.mark.skipif(not NATIVE_AVAILABLE, reason='native extension not built')
def test_native_is_threadsafe_and_loses_nothing():
    r=make_registry('native',capacity=100)
    with ThreadPoolExecutor(max_workers=8) as pool:
        verdicts=list(pool.map(lambda i:r.check('same').allowed,range(1000)))
    assert sum(verdicts)==100 and r.total_allowed==100 and r.total_denied==900


def test_policy_resolution_prefers_most_specific_match(backend):
    lim=Limiter(LimitPolicy('default',1,1),backend)
    lim.add_tier_policy('paid',LimitPolicy('tier',2,1))
    lim.add_route_policy('/x',LimitPolicy('route',3,1))
    lim.add_route_tier_policy('/x','paid',LimitPolicy('route-tier',4,1))
    assert lim.resolve('/x','paid').name=='route-tier'
    assert lim.resolve('/x','free').name=='route'
    assert lim.resolve('/other','paid').name=='tier'
    assert lim.resolve('/other','free').name=='default'


def test_rate_limit_returns_429_with_actionable_headers(backend,app_client):
    c,_,_=app_client(backend,capacity=1,rate=.1)
    hdr={'x-api-key':'one','x-tier':'default'}
    assert c.get('/api/catalog/items',headers=hdr).status_code==200
    r=c.get('/api/catalog/items',headers=hdr)
    assert r.status_code==429 and r.json()['error']=='rate_limited'
    assert float(r.json()['retry_after_sec'])>0
    assert int(r.headers['retry-after'])>=1
    assert r.headers['x-ratelimit-limit']=='1'
    assert r.headers['x-ratelimit-remaining']=='0'


def test_retry_after_is_honest(backend):
    r=make_registry(backend,capacity=1,rate=5)
    assert r.check('a').allowed
    d=r.check('a')
    assert not d.allowed and 0<d.retry_after<=.2
    time.sleep(d.retry_after+.02)
    assert r.check('a').allowed


def test_limiting_happens_before_any_upstream_io(backend,app_client):
    c,_,calls=app_client(backend,capacity=1)
    hdr={'x-api-key':'one','x-tier':'default'}
    assert c.get('/api/catalog/items',headers=hdr).status_code==200
    assert c.get('/api/catalog/items',headers=hdr).status_code==429
    assert len(calls)==1


def test_limiter_rejects_forcing_unavailable_backend(monkeypatch):
    monkeypatch.setattr(limiter_module,'NATIVE_AVAILABLE',False)
    with pytest.raises(RuntimeError): Limiter(LimitPolicy('default',1,1),'native')
    with pytest.raises(ValueError): Limiter(LimitPolicy('default',1,1),'invalid')
    assert Limiter(LimitPolicy('default',1,1)).backend=='python'
