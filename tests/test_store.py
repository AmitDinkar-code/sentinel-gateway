"""SQLite durability, isolation and aggregation contract from Chapter 18."""
from concurrent.futures import ThreadPoolExecutor
import json

from gateway.store import Store
from conftest import request_event


def test_memory_database_shared_across_connections():
    s=Store(':memory:'); other=Store(':memory:')
    s.log_request(request_event())
    with ThreadPoolExecutor(1) as pool: assert pool.submit(s.summary).result()['total']==1
    assert other.summary()['total']==0


def test_concurrent_writers_lose_nothing():
    s=Store(':memory:')
    with ThreadPoolExecutor(4) as pool:
        ids=list(pool.map(lambda i:s.log_request(request_event(ts=i,client=str(i))),range(120)))
    assert len(set(ids))==120 and s.summary()['total']==120


def test_client_history_newest_first_and_bounded():
    s=Store(':memory:')
    for i in range(5): s.log_request(request_event(ts=i))
    s.log_request(request_event(9,'other'))
    assert [r['ts'] for r in s.client_history('a',limit=2)]==[4,3]


def test_purge_removes_only_old_rows():
    s=Store(':memory:')
    for i in range(5): s.log_request(request_event(ts=i))
    assert s.purge_before(2)==2 and s.summary()['total']==3


def test_explanations_join_to_their_request():
    s=Store(':memory:'); req=s.log_request(request_event(flagged=True))
    s.log_explanation(req,'offline','template',False,1.2,'example',{'rate':2.})
    e=s.explanation(req)
    assert e['request_id']==req and e['text']=='example' and json.loads(e['features'])=={'rate':2.}
    s.purge_before(2); assert s.explanation(req) is None


def test_explanation_lookup_404_for_unknown_request(app_client):
    c,_,_=app_client()
    assert c.get('/explain/9999').status_code==404


def test_summary_aggregates_correctly():
    s=Store(':memory:')
    s.log_request(request_event(1,'a',latency_ms=10.))
    s.log_request(request_event(2,'b',latency_ms=20.,limited=True,flagged=True,status=429))
    assert s.summary()=={'total':2,'limited':1,'flagged':1,'avg_latency_ms':15.,'distinct_clients':2}


def test_top_clients_ranks_by_volume():
    s=Store(':memory:')
    for i,k in enumerate(['a','b','a','c','a','b']): s.log_request(request_event(i,k))
    assert [(r['client_id'],r['requests']) for r in s.top_clients(2)]==[('a',3),('b',2)]
