"""Named styles are supported only through a registered reference/palette link."""
import json

import pytest

from recommender import design_profile as dp
from recommender import style_ref


@pytest.mark.parametrize('word', ['북유럽풍', '북유럽 느낌', '스칸디처럼'])
def test_registered_nordic_style_returns_only_profiles_with_linked_references(word):
    found = dp.rank([word], limit=20)
    assert {'dp_k06', 'dp_k07', 'dp_apt_lightoak_open_island'} <= {p['profile_id'] for p in found}
    assert all('nordic' in p['matched'] for p in found)
    assert all(p['matched_styles'] == [{'id': 'nordic', 'label': '북유럽'}] for p in found)


def test_generic_color_profiles_are_not_promoted_to_a_named_style(monkeypatch):
    unlinked = next(p for p in dp.profiles() if p['profile_id'] == 'dp_white_lightoak')
    monkeypatch.setattr(dp, 'profiles', lambda: [unlinked])
    assert dp.rank(['북유럽풍', '화이트']) == []
    assert dp.rank(['화이트', '우드'])[0]['profile_id'] == 'dp_white_lightoak'


def test_named_style_keeps_explicit_color_constraint_and_does_not_pad_results():
    assert dp.rank(['북유럽풍', '블랙']) == []
    assert all(p['matched_styles'] == [{'id': 'nordic', 'label': '북유럽'}] for p in dp.rank(['북유럽 느낌']))
    assert dp.rank(['우주선처럼']) == []


def test_matching_uses_registered_palette_link_not_names_or_photo_numbers(monkeypatch):
    refs = style_ref.builtin()
    source = next(r for r in refs if r.referenceId == 'ref_k06_white_smoked_oak')
    moved = source.model_copy(update={'paletteId': 'pal_k09_cream_brass'})
    monkeypatch.setattr(style_ref, 'builtin', lambda: [moved])
    found = dp.rank(['북유럽풍'])
    assert [p['profile_id'] for p in found] == ['dp_k09']


def test_style_response_never_exposes_reference_or_photo_identifiers():
    found = dp.rank(['북유럽풍'])
    assert found
    public = json.dumps(found)
    assert 'referenceId' not in public and 'ref_k' not in public
    assert 'photo_ids' not in public and 'photo_sha256' not in public
    assert 'image' not in public and 'source' not in public


def test_unready_reference_profile_is_not_recommended(monkeypatch):
    profiles = [{**p, 'ready_for_preview': False} for p in dp.profiles()]
    monkeypatch.setattr(dp, 'profiles', lambda: profiles)
    assert dp.rank(['북유럽풍']) == []
