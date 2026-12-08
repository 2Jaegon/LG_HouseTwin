"""Negative, unknown and boundary fixtures. None of these is a real installation approval."""
import copy,json,unittest
from test_installation import meta,fixture,ROOT,M
from installation import evaluate
from dishwasher_site_rules import wall_obstacles,RULES
P={'sku':'DUE6BGL1E','placement_id':'synthetic','center_xz':[0,0],'yaw_rad':1.5707963267948966}
EV={'source':'measured','confirmed':True,'evidence':'SYNTHETIC TEST ONLY / onsite record'}
def stamp(x):return {**x,'measurement_pose':{k:P[k] for k in ['sku','center_xz','yaw_rad']},'leg_raise_mm':0}
def site():
    s=fixture();s['toe']={'leg_raise_mm':0};return s
def route():return {**EV,'points_m':[[0,.1,0],[.5,.1,0],[.5,.4,0]],'whole_path_visible':True,'cabinet_interior_verified':True,'crosses_walkway':False,'crosses_island_gap':False,'kinked':False,'pinched':False,'needs_extension':False}
def connection():return {**EV,'present':True,'accessible':True,'location_m':[.5,.4,0]}
class SiteRulesTests(unittest.TestCase):
    records=[]
    def check(self,name,s,id,expected,p=None):
        r=evaluate(meta(),s,p or P);c=next(c for d in r['domains'].values() for c in d['checks'] if c['id']==id)
        self.assertEqual(c['status'],expected,name)
        for key in ['outcome_label','input_evidence','comparison','reason','measurement_points','prerequisites','work_scope']:self.assertIn(key,c)
        self.assertNotEqual(r['verdict'],'fit');self.records.append({'name':name,'input':copy.deepcopy(s),'id':id,'expected':expected,'actual':c,'overall':r['verdict']});return r
    def test_routes(self):
        for kind,key in [('inlet','inlet_valve'),('drain','drain_branch')]:
            s=site();s['utilities']={key:connection(),kind+'_route':route()};self.check(kind+' actual polyline',s,'utilities.'+kind+'_route','pass')
            r=self.check(kind+' unknown model reach',s,'utilities.'+kind+'_reach','unknown');self.assertIsNone(next(c for c in r['domains']['installation']['checks'] if c['id']=='utilities.'+kind+'_reach')['reference']['model_hose_length_mm'])
            self.check(kind+' connection height unknown',s,'utilities.'+kind+'_height','unknown')
            for flag in ['whole_path_visible','cabinet_interior_verified']:
                t=copy.deepcopy(s);t['utilities'][kind+'_route'][flag]=None;self.check(kind+' missing '+flag,t,'utilities.'+kind+'_route','unknown')
            t=copy.deepcopy(s);t['utilities'][kind+'_route']['points_m'][-1]=[.6,.4,0];self.check(kind+' endpoint mismatch',t,'utilities.'+kind+'_route','unknown')
            for flag in ['kinked','pinched']:
                t=copy.deepcopy(s);t['utilities'][kind+'_route'][flag]=True;self.check(kind+' '+flag,t,'utilities.'+kind+'_route','no_fit')
            for flag in ['crosses_walkway','crosses_island_gap']:
                for scope,expected in [('none','no_fit'),('unknown','unknown'),('furniture','unknown'),('electrical_plumbing','conditional')]:
                    t=copy.deepcopy(s);t['utilities'][kind+'_route'][flag]=True;t['work_scope']=scope;self.check(kind+' '+flag+' '+scope,t,'utilities.'+kind+'_route',expected)
    def test_electrical(self):
        s=site();s['utilities']={'socket_usage':{**EV,'kind':'power_strip','dishwasher_only':True,'new_strip':True,'wired':True,'grounded':True,'rating_a':16}}
        self.check('16A boundary is socket only',s,'utilities.socket_usage','pass');self.check('socket is not circuit proof',s,'utilities.circuit','unknown')
        for rating,expected in [(15.99,'no_fit'),(None,'unknown'),(20,'pass')]:
            s['utilities']['socket_usage']['rating_a']=rating;self.check('strip '+str(rating),s,'utilities.socket_usage',expected)
        for key in ['new_strip','wired','grounded']:
            s['utilities']['socket_usage'][key]=False;self.check('strip required '+key,s,'utilities.socket_usage','no_fit');s['utilities']['socket_usage'][key]=True
        s['utilities']['socket_usage']['dishwasher_only']=False;self.check('shared socket prohibited',s,'utilities.socket_usage','no_fit')
        c={**EV,'verified_by_electrician':True,'dedicated_for_dishwasher':False,'shared_with':['induction','oven'],'simultaneous_devices_confirmed':True,'verified_allowable_load_a':20,'verified_simultaneous_load_a':20};s['utilities']['circuit']=c
        self.check('verified simultaneous boundary',s,'utilities.circuit','pass');c['verified_simultaneous_load_a']=20.01;self.check('verified overload',s,'utilities.circuit','no_fit')
        c['verified_simultaneous_load_a']=10;c['dedicated_for_dishwasher']=True;self.check('contradictory topology',s,'utilities.circuit','unknown')
        c['shared_with']=[];self.check('verified dedicated circuit',s,'utilities.circuit','pass');c['verified_by_electrician']=False;self.check('outlet count and age cannot approve',s,'utilities.circuit','unknown')
    def test_wall(self):
        s=site();w={**EV,'height_mm':80,'projection_mm':20,'setback_mm':0,'installation_height_mm':0,'length_mm':600,'front_center_xz':[0,.25],'yaw_rad':P['yaw_rad']};s['wall_mouldings_present']=True;s['wall_mouldings']=[w]
        self.assertEqual(len(wall_obstacles(s,P)),1);self.check('profile is not actual hinge',s,'motion.wall','unknown')
        w['observation']=stamp({**EV,'contact':True,'measurement_point':'actual door lower edge / moulding upper corner'});self.check('observed actual wall contact',s,'motion.wall','no_fit')
        moved={**P,'center_xz':[.1,0]};self.check('contact evidence expires after move',s,'motion.wall','unknown',moved)
        w['projection_mm']=None;self.assertFalse(wall_obstacles(s,P));self.check('unknown profile',s,'wall.profile','no_fit') # observed obstruction remains valid
        w.pop('observation');self.check('missing dimension no guessed zero',s,'wall.profile','unknown')
        s['wall_mouldings_present']=False;s['wall_mouldings']=[];s['wall_survey']=EV;self.check('confirmed no wall moulding',s,'wall.profile','pass')
    def test_maintenance_and_racks(self):
        s=site();m=stamp({**EV,'available_mm':700,'required_swept_mm':700,'reference_source':'same_unit_measured','whole_path_measured':True,'connections_release_verified':True,'requires_furniture_removal':False});s['maintenance']=m
        self.check('same unit maintenance boundary',s,'maintenance.extraction','pass');m['available_mm']=699;self.check('maintenance insufficient',s,'maintenance.extraction','no_fit')
        m['available_mm']=700;m['requires_furniture_removal']=True
        for scope,expected in [('none','no_fit'),('furniture','conditional'),('unknown','unknown')]:s['work_scope']=scope;self.check('maintenance work '+scope,s,'maintenance.extraction',expected)
        m['whole_path_measured']=False;self.check('body depth cannot replace extraction path',s,'maintenance.extraction','unknown')
        s['rack_paths']={'lower':stamp({**EV,'available_mm':500,'same_unit_travel_mm':500,'whole_path_measured':True})};self.check('same unit rack boundary',s,'motion.rack.lower','pass')
        s['rack_paths']['lower']['available_mm']=499;self.check('rack obstruction',s,'motion.rack.lower','no_fit');s['toe']['leg_raise_mm']=20;self.check('rack path expires after leg raise',s,'motion.rack.lower','unknown')
    def test_null_sections(self):
        for key in ['opening','fixation','toe','utilities','site','nearby','delivery','maintenance','rack_paths','alternative','placement']:
            s=site();s[key]=None;self.check('null section '+key,s,'utilities.drain_reach','unknown')
    def test_unknowns_and_trust(self):
        s=site();s['nearby']['induction']={'position':'above','brand':'LG','induction_sku':'LG-test','case_sku':'LG-test','clearance_mm':999,'ventilation':True,'accessories':[],'approval':{'sku':P['sku'],'source':{'url':'https://www.lge.co.kr/fake'},'approved':True}}
        self.check('same brand and user URL no approval',s,'nearby.induction','unknown')
        for scope in ['none','furniture','electrical_plumbing','unknown']:s['work_scope']=scope;self.check('permission alone '+scope,s,'utilities.drain_reach','unknown')
        for sku in RULES['models']:
            m=meta(sku);self.assertTrue(RULES['models'][sku]['electrical']['reviewed']);self.assertIsNone(RULES['models'][sku]['electrical']['dedicated_circuit_required'])
            for k in ['inlet_hose_mm','drain_hose_mm','inlet_extension','drain_extension','inlet_connection_height_mm','drain_connection_height_mm','actual_hinge_curve']:self.assertIsNone(RULES['models'][sku][k])
            for k in ['axis','max_angle_deg','rack_travel_mm','auto_angle_deg']:self.assertIsNone(m['motion'][k]['value'])

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(SiteRulesTests))
    out={'passed':result.wasSuccessful(),'date':'2026-12-04','tests':result.testsRun,'case_count':len(SiteRulesTests.records),'cases':SiteRulesTests.records,'synthetic':True,'not_physical_installation_guarantee':True}
    (ROOT/'docs/dishwashers/site-rules-tests.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n','utf8')
    samples={'schema_version':1,'synthetic':True,'examples':[{'name':r['name'],'site':r['input'],'placement':P,'expected':{r['id']:r['expected']}} for r in SiteRulesTests.records if r['name'] in ['drain actual polyline','drain crosses_island_gap none','verified overload','same brand and user URL no approval','maintenance work furniture']]}
    (ROOT/'docs/dishwashers/site-samples.json').write_text(json.dumps(samples,ensure_ascii=False,indent=2)+'\n','utf8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
