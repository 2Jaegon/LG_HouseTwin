"""Unavailable evidence must not silently become a usable colour recommendation."""
import json
import pytest
from recommender import design_profile as dp


def profile(pid, *, ready=True, tags=None):
    return {'profile_id':pid,'label':'시험 마감 조합','room':'kitchen',
            'tags':tags or ['white','bright_mood'],
            'groups':{'lower':{'front':'warmwhite_matte'}},'ready_for_preview':ready}


def test_explicitly_unready_profile_is_excluded_without_replacing_ranking(monkeypatch):
    monkeypatch.setattr(dp,'profiles',lambda:[profile('pending',ready=False),profile('ready')])
    assert [p['profile_id'] for p in dp.rank(['화이트'])]==['ready']


def test_unavailable_requested_colour_is_not_replaced_with_mood_only_match(monkeypatch):
    monkeypatch.setattr(dp,'profiles',lambda:[profile('white'),profile('blue',ready=False,tags=['blue'])])
    assert dp.rank(['네이비','밝은'])==[]


def test_readiness_flag_must_be_boolean():
    with pytest.raises(ValueError,match='ready_for_preview'):
        dp.validate(profile('bad',ready='false'))


def test_unsubstantiated_navy_remains_unavailable():
    navy=next(p for p in dp.profiles() if p['profile_id']=='dp_navy_white')
    assert navy.get('ready_for_preview') is False
    assert [p['profile_id'] for p in dp.rank(['네이비','밝은','따뜻한'])] == ['dp_apt_navy_white_u']


def test_rank_response_whitelists_fields_even_with_private_metadata(monkeypatch):
    p={**profile('ready'),'reference_ids':['private_fixture_photo'],
       'source_page':'https://example.invalid/private','photo_path':'01_images/private.webp'}
    monkeypatch.setattr(dp,'profiles',lambda:[p])
    result=json.dumps(dp.rank(['화이트']))
    assert 'private_fixture_photo' not in result
    assert 'example.invalid' not in result and '01_images' not in result
