"""New official-depth boundaries and cautious model-specific electrical exception handling."""
import copy,json,unittest
from expansion_batch04 import ROOT,MODELS,SKUS
from installation import evaluate,compatibility
from field_installation import evaluate_site,load_rules
from release_expansion_r6 import rubric_for

def observation(**values):return {'source':'field_confirmed','verified':True,'evidence_ref':'SYNTHETIC boundary fixture','datum':'marked synthetic outlet / product plane','point_ids':['P1','P2'],**values}

class Batch04Tests(unittest.TestCase):
    def setUp(self):
        self.cs={s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS};self.rules=load_rules();self.table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'))
    def checks(self,sku,product):return {r['id']:r for r in evaluate_site([self.cs[sku]],{'mode':'standalone'},{'products':{sku:product}},self.rules)['checks']}
    def test_new_depth_boundaries_are_only_necessary_conditions(self):
        for s,c in self.cs.items():
            for depth,status in [(769.9,'no_fit'),(770,'pass'),(770.1,'pass')]:
                result=evaluate([c],{'mode':'standalone'},{'space':{'depth':observation(source='measured',value_mm=depth)}},self.table);row=next(r for r in result['site']['checks'] if r['id']=='closed_depth');self.assertEqual(row['status'],status);self.assertNotEqual(result['site']['status'],'fit')
    def test_each_new_pair_is_unconfirmed(self):
        for sku in SKUS:self.assertEqual(compatibility(sku,'RD20ENER','WMKITE',self.table)['status'],'needs_confirmation')
    def test_wall_gap_boundary_uses_new_manual(self):
        for sku in SKUS:
            for value,status in [(19.9,'no_fit'),(20,'pass')]:
                result=evaluate([self.cs[sku]],{'mode':'standalone'},{'products':{sku:{'wall_clearance':{'left':observation(source='measured',value_mm=value)}}}},self.table);row=next(r for r in result['site']['checks'] if r['id']==sku+'.wall.left');self.assertEqual(row['status'],status);self.assertEqual(row['source']['pdf_page'],33)
    def test_known_multi_outlet_exception_is_pending_not_a_pass_or_blanket_ban(self):
        for sku in SKUS:
            power=observation(voltage_v=220,grounded=True,dedicated_outlet=False,connection_verified=True,hidden_wiring_confirmed=True,outlet_id='O1',circuit_id='C1')
            row=self.checks(sku,{'power':power})[sku+'.power.connection'];self.assertEqual(row['status'],'unknown');self.assertIn(5,{s['pdf_page'] for s in row['official_sources']})
            power['source']='measured';result=evaluate([self.cs[sku]],{'mode':'standalone'},{'products':{sku:{'power':power}}},self.table);self.assertEqual(next(r for r in result['site']['checks'] if r['id']==sku+'.power.connection')['status'],'unknown')
    def test_grounding_or_voltage_violation_is_not_hidden_by_exception(self):
        for change in [{'grounded':False},{'voltage_v':230}]:
            power=observation(voltage_v=220,grounded=True,dedicated_outlet=False,connection_verified=True,hidden_wiring_confirmed=True,outlet_id='O1',**{})|change
            self.assertEqual(self.checks('FG21VNR',{'power':power})['FG21VNR.power.connection']['status'],'no_fit')
    def test_scan_and_missing_services_never_approve_installation(self):
        for sku,c in self.cs.items():
            p=observation(source='scan',voltage_v=220,grounded=True,dedicated_outlet=True,connection_verified=True,hidden_wiring_confirmed=True,outlet_id='O1')
            self.assertEqual(self.checks(sku,{'power':p})[sku+'.power.connection']['status'],'unknown');self.assertNotEqual(evaluate([c],{'mode':'standalone'},{},self.table)['site']['status'],'fit');self.assertIsNone(c['motion']['official_pivot_mm']);self.assertFalse(c['motion']['preview']['physical_collision_eligible'])
    def test_mechanical_dial_rubric_keeps_weights_without_inventing_lcd(self):
        for c in self.cs.values():
            rubric=rubric_for(c)
            for state in ['closed','open']:self.assertEqual(sum(d['weight'] for d in rubric[state]['items']),100)
            control=next(d for d in rubric['closed']['items'] if d['domain']=='glass_controls_and_detail');self.assertIn('기계식',control['criteria'][0]['name']);self.assertNotIn('LCD',control['criteria'][0]['name']);self.assertEqual(control['weight'],20)

if __name__=='__main__':unittest.main()
