"""Behavioral feature and anomaly-score checks recreated from Chapter 18."""
import math
from dataclasses import replace

from gateway.anomaly.features import FEATURE_NAMES, FeatureExtractor, RequestFeatures
from gateway.anomaly.scorer import AnomalyScorer, SKLEARN_AVAILABLE


def features(rate=2., entropy=0., count=20, **extra):
    return RequestFeatures(rate,.5,.5,entropy,.1,0.,0.,.1,.1,0.,n_observations=count,**extra)


def population():
    return {f'normal-{i}':features(rate=1.9+i*.05).as_vector() for i in range(8)}


def fitted(**kwargs):
    s=AnomalyScorer(**kwargs)
    assert s.maybe_fit(population())
    return s


def record(ex,client,times,paths):
    for t,p in zip(times,paths): ex.observe(client,t,p,'GET',200,10.,False,hour=12)


def test_vector_shape_constant_even_on_cold_start():
    ex=FeatureExtractor()
    assert ex.extract('x').as_vector()==[0.]*10
    ex.observe('x',1.,'/a','GET',200,1.,False,hour=12)
    assert len(ex.extract('x').as_vector())==len(FEATURE_NAMES)==10


def test_n_observations_is_metadata_not_feature():
    f=RequestFeatures.zeros(30)
    assert f.n_observations==30 and len(f.as_vector())==10 and 30 not in f.as_vector()


def test_short_window_is_never_scored():
    s=fitted()
    r=s.score(features(rate=10000,count=2),'cold')
    assert r.detector=='cold_start' and r.score==0 and not r.flagged


def test_scanner_outscores_every_normal_client():
    s=fitted()
    scanner=replace(features(rate=100,entropy=1),error_rate=.9,unique_path_ratio=1.)
    normals=[s.score(features(rate=1.9+i*.05),f'n{i}').score for i in range(8)]
    assert s.score(scanner,'scanner').score>max(normals)+.5


def test_path_entropy_separates_scanner_from_normal():
    ex=FeatureExtractor()
    record(ex,'normal',range(10),['/a']*10)
    record(ex,'scanner',range(10),[f'/a/{i}' for i in range(10)])
    assert ex.extract('scanner').path_entropy>.99 and ex.extract('normal').path_entropy==0.


def test_regularity_separates_metronome_from_human():
    ex=FeatureExtractor()
    record(ex,'bot',range(8),['/a']*8)
    record(ex,'human',[0,1,1.1,2.4,8,8.2,12,20],['/a']*8)
    assert ex.extract('bot').regularity>ex.extract('human').regularity


def test_scale_floor_survives_zero_median():
    s=fitted()
    med,scale=s._baseline['path_entropy']
    assert med==0 and scale>=.02
    assert math.isfinite(s.score(features(entropy=1),'scanner').score)


def test_forest_not_used_on_tiny_population():
    s=fitted(min_clients_for_forest=50)
    assert s.state()['detector']=='robust_z' and not s.state()['forest_active']


def test_flagging_needs_sustained_score_not_one_spike():
    s=fitted(sustain_window=8)
    normal=features(); bad=features(rate=1000)
    for _ in range(7): assert not s.score(normal,'a').flagged
    assert not s.score(bad,'a').flagged
    for i in range(7): assert not s.score(bad,'scanner').flagged
    assert s.score(bad,'scanner').flagged


def test_reason_names_the_feature_that_caused_it():
    s=fitted(sustain_window=2)
    for _ in range(2): r=s.score(features(rate=1000),'scanner')
    assert r.flagged and 'request rate' in r.reason()


def test_scores_reproducible_for_identical_input():
    a,b=fitted(),fitted()
    f=features(rate=80,entropy=.9)
    for i in range(10): assert a.score(f,'x')==b.score(f,'x')
    # The reference code also has the optional forest path. Exercise its seeded
    # reproducibility without changing the reconstructed 64-test contract count.
    if SKLEARN_AVAILABLE:
        larger={f'client-{i}':features(rate=1.+i*.03, entropy=(i%7)*.03).as_vector()
                for i in range(60)}
        a,b=AnomalyScorer(),AnomalyScorer()
        assert a.maybe_fit(larger) and b.maybe_fit(larger)
        assert a.state()['forest_active'] and b.state()['forest_active']
        assert a.score(f,'x')==b.score(f,'x')
