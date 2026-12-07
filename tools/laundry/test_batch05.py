"""Traditional washer boundaries and exact-manual rear-retainer evidence."""
import json,unittest
from expansion_batch05 import MODELS,SKUS
from installation import evaluate,compatibility
from field_installation import evaluate_site,load_rules,pose_signatures
from test_batch04 import observation

class Batch05Tests(unittest.TestCase):
    def setUp(self):
        self.cs={s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS};self.rules=load_rules();self.table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'))
    def row(self,s,condition,site_extra=None,group=None):
        site={'products':{s:{'connections':{'drain':{'condition':condition}}}},**(site_extra or {})}
        return next(r for r in evaluate_site([self.cs[s]],group or {'mode':'standalone'},site,self.rules)['checks'] if r['id']==s+'.drain.rear_retainer')
    def test_exact_depth_boundary_and_services_still_pending(self):
        for s,c in self.cs.items():
            d=c['outer_dimensions_mm']['depth']
            for delta,expected in [(-.1,'no_fit'),(0,'pass'),(.1,'pass')]:
                r=evaluate([c],{'mode':'standalone'},{'space':{'depth':observation(source='measured',value_mm=d+delta)}},self.table)
                self.assertEqual(next(x for x in r['site']['checks'] if x['id']=='closed_depth')['status'],expected);self.assertNotEqual(r['site']['status'],'fit')
    def test_retainer_true_false_missing_scan_and_planned_are_distinct(self):
        for s in SKUS:
            for o,expected in [(observation(rear_retainer_intact=True),'pass'),(observation(rear_retainer_intact=False),'no_fit'),({},'unknown'),(observation(source='scan',rear_retainer_intact=True),'unknown'),(observation(state='planned',rear_retainer_intact=True),'unknown')]:
                r=self.row(s,o);self.assertEqual(r['status'],expected);self.assertEqual(r['source']['pdf_page'],37);self.assertTrue(r['comparison']['required'])
    def test_work_permission_cannot_hide_cut_retainer(self):
        for s in SKUS:self.assertEqual(self.row(s,observation(rear_retainer_intact=False),{'work_permissions':{'relocate_drain':True,'replace_hose':True}})['status'],'no_fit')
    def test_movement_requires_new_retainer_observation(self):
        s=SKUS[0];c=self.cs[s];g={'mode':'standalone','poses':[{'origin_mm':[0,0,0],'yaw_rad':0}]};condition=observation(rear_retainer_intact=True);site={'products':{s:{'connections':{'drain':{'condition':condition}}}}};site['products'][s]['observation_pose_signature']=pose_signatures([c],g,site)[s]
        def result():return next(r for r in evaluate_site([c],g,site,self.rules)['checks'] if r['id']==s+'.drain.rear_retainer')
        self.assertEqual(result()['status'],'pass');g['poses'][0]['origin_mm'][0]=100;self.assertEqual(result()['status'],'unknown');self.assertTrue(result()['revalidation_required'])
    def test_drain_height_500_is_inclusive_not_501(self):
        for s,c in self.cs.items():
            g={'mode':'standalone'};sig=pose_signatures([c],g,{})[s]
            for h,expected in [(499.9,'pass'),(500,'pass'),(500.1,'no_fit')]:
                site={'products':{s:{'connections':{'drain':{'facility_id':'D','path':{'pose_signature':sig}}}}},'connection_points':{'D':observation(height_mm=h,height_datum='finished_floor')}}
                r=next(x for x in evaluate_site([c],g,site,self.rules)['checks'] if x['id']==s+'.drain.height');self.assertEqual(r['status'],expected);self.assertEqual(r['source']['pdf_page'],37)
    def test_copied_native_parts_keep_identity_after_basefeature_commit(self):
        for group in set(c['geometry_group'] for c in self.cs.values()):
            report=json.loads((MODELS/'groups'/group/'qa/fusion.json').read_text(encoding='utf-8'));expected=set(report['retained_parts'])|{p['name'] for p in report['new_parts']};actual=[p['name'] for p in report['parts_bounds_mm']]
            self.assertEqual(set(actual),expected);self.assertEqual(len(actual),len(expected));self.assertIn('DoorOuterRim',actual);self.assertIn('DoorLatchHook',actual)
    def test_no_new_pair_or_invented_hose_length(self):
        for s,c in self.cs.items():
            self.assertEqual(compatibility(s,'RD20ENER','WMKITE',self.table)['status'],'needs_confirmation');p=self.rules['models'][s];self.assertEqual(p['sources']['location']['pdf_page'],34);self.assertIsNone(p['drain']['manufacturer_total_hose_limit_mm']);self.assertIsNone(c['motion']['official_pivot_mm']);self.assertFalse(c['motion']['preview']['physical_collision_eligible'])
        self.assertNotIn('rear_retainer_must_stay',self.rules['models']['FX25GAR']['drain'])

if __name__=='__main__':unittest.main()
