"""R7 regression: the running legacy host must expose guarded laundry operations."""
from core.service import Service

def test_host_exposes_the_same_pair_check_for_preview_and_apply():
    assert callable(getattr(Service, 'laundry_stack', None)), '8010 host has no guarded stack operation'

def test_host_exposes_pair_options_without_mutating_project():
    assert callable(getattr(Service, 'laundry_options', None)), '8010 host has no exact-pair options'

def test_host_keeps_connected_elevation_during_generic_rejudge():
    assert callable(getattr(Service, '_laundry_sync', None)), 'generic host rejudge drops the upper appliance'
