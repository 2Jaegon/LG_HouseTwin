"""Chart interiors/boundaries, measured datums, stale poses and preview-only lift."""
import copy,json,math,unittest
from pathlib import Path
from test_installation import fixture
from installation import evaluate,sweep,rack_sweep
from dishwasher_toe import toe_context
R=Path(__file__).resolve().parents[2];M=R/'models/lg/dishwashers'
def meta(sku):return json.loads((M/sku/'metadata/contract.json').read_text('utf8'))
def sample(sku='DUE6BGL1E',depth=85,height=145,lift=0,error=1,opening_height=835):
    m=meta(sku);p={'center_xz':[0,0],'yaw_rad':math.pi/2};cab={'width_mm':600,'height_mm':opening_height,'depth_mm':600,'front_center_xz':[0,.2835],'yaw_rad':math.pi/2}
    site=fixture(h=opening_height);site['toe']={'height_mm':height,'recess_mm':depth,'thickness_mm':18,'leg_raise_mm':lift,'product_front_setback_mm':depth,'comparison_uncertainty_mm':error,'upright':True,'spans_opening':True,'source':'measured','measurements_confirmed':True,'material':'wood','measurement_pose':{'sku':sku,**copy.deepcopy(p)},'cabinet_datum':copy.deepcopy(cab)}
    return m,site,p,cab
def card(result,id):return next(c for d in result['domains'].values() for c in d['checks'] if c['id']==id)

class ToeTests(unittest.TestCase):
    records=[]
    def check(self,name,args,id,expected):
        m,s,p,c=args;before=copy.deepcopy(m);result=evaluate(m,s,p,c);self.assertEqual(m,before,'contract must remain immutable')
        actual=card(result,id);self.assertEqual(actual['status'],expected,name);self.assertNotEqual(result['verdict'],'fit');self.assertIsNone(m['motion']['axis']['value']);self.assertFalse(result['domains']['motion']['preview']['official_motion_verified'])
        self.records.append({'name':name,'sku':m['sku'],'input':s,'placement':p,'cabinet':c,'expected':{id:expected},'actual':actual,'overall':result['verdict']});return result
    def test_standard_cells(self):
        for d,h,status in [(65,145,'conditional'),(75,145,'conditional'),(85,145,'pass'),(75,135,'pass'),(65,135,'conditional')]:self.check(f'standard depth{d} height{h}',sample(depth=d,height=h),'toe.guide_clearance',status)
    def test_low_and_raised(self):
        for d,h,lift,status in [(65,95,0,'conditional'),(75,95,0,'pass'),(75,115,20,'pass'),(65,115,20,'conditional'),(75,120,20,'unknown')]:self.check(f'low depth{d} height{h} lift{lift}',sample('DEE6BGE',d,h,lift),'toe.guide_clearance',status)
    def test_no_fitted_boundary_or_margin(self):
        for d,h,u in [(70,135,0),(65,130,0),(80,145,0),(65,129,2),(90,145,0),(85,150,0),(59,145,0),(75,80,0)]:self.check(f'boundary or outside {d}/{h}/±{u}',sample(depth=d,height=h,error=u),'toe.guide_clearance','unknown')
        a=sample();a[1]['toe']['comparison_uncertainty_mm']=None;self.check('missing error is not zero',a,'toe.guide_clearance','unknown')
    def test_measurements_and_datums(self):
        a=sample(depth=65);a[3]['front_center_xz'][1]+=.02;a[1]['toe']['cabinet_datum']=copy.deepcopy(a[3]);self.check('cabinet vs product front mismatch',a,'toe.guide_clearance','unknown')
        a[1]['toe']['recess_mm']=85;self.check('different cabinet front correctly reconciled',a,'toe.guide_clearance','conditional')
        for field,value in [('source','LG official'),('measurements_confirmed',False),('upright',False),('spans_opening',None),('leg_raise_mm',None),('thickness_mm',None)]:
            a=sample();a[1]['toe'][field]=value;self.check('missing or unverified '+field,a,'toe.guide_clearance','unknown')
        a=sample();a[1]['toe']['upright']=False;self.check('tilted toe needs correction',a,'toe.upright','conditional')
    def test_move_rotate_and_cabinet_edit(self):
        a=sample();before=toe_context(a[0],a[1]['toe'],a[2],a[3]);a[2]['center_xz']=[.01,0];self.check('movement invalidates direct measurement',a,'toe.guide_clearance','unknown')
        after=toe_context(a[0],a[1]['toe'],a[2],a[3]);self.assertAlmostEqual(after['obstacle']['min_m'][0],before['obstacle']['min_m'][0]-.01)
        a=sample();a[2]['yaw_rad']=math.radians(37);self.check('rotation invalidates and transforms toe',a,'toe.guide_clearance','unknown')
        a=sample();a[3]['front_center_xz'][1]+=.02;self.check('changed cabinet datum is not silently remeasured',a,'toe.guide_clearance','unknown')
    def test_height_and_special_material(self):
        for h,status in [(834,'no_fit'),(835,'pass')]:self.check('raised low top clearance '+str(h),sample('DEE6BGE',75,115,20,1,h),'toe.raise_clearance',status)
        self.check('family max raise exceeded',sample(height=160,lift=61,opening_height=880),'toe.raise_clearance','no_fit')
        a=sample(depth=65);a[1]['toe']['material']='aluminium';a[1]['site']['special_work']=[];self.check('aluminium cutting cannot be bypassed by none',a,'toe.fabrication','conditional')
        a=sample(depth=65);a[1]['toe']['material']=None;self.check('cutting material missing',a,'toe.fabrication','unknown')
    def test_lift_is_preview_not_actual_axis(self):
        m=meta('DUE4BGL1E');ob={'id':'low-edge','min_m':[-.01,.100,.260],'max_m':[.01,.108,.280]}
        self.assertTrue(sweep(m,[ob],angles=[0])['contacts']);self.assertFalse(sweep(m,[ob],angles=[0],vertical_offset_m=.02)['contacts'])
        ob={'id':'low-rack','min_m':[-.1,.190,.1],'max_m':[.1,.195,.2]};saved=copy.deepcopy(m)
        self.assertTrue(rack_sweep(m,[ob],'lower')['contacts']);self.assertFalse(rack_sweep(m,[ob],'lower',.02)['contacts']);self.assertEqual(m,saved)
    def test_all_21_and_foreign_rejection(self):
        order=json.loads((M/'shared/geometry-groups.json').read_text('utf8'))
        for group in order:
            for sku in group['skus']:
                low=meta(sku)['toe_kick']['value']==100;self.check('exact catalogue scope '+sku,sample(sku,75 if low else 85,95 if low else 145),'toe.guide_clearance','pass')
        a=list(sample());a[0]['sku']='DB273TX';a[1]['toe']['measurement_pose']['sku']='DB273TX';self.check('overseas sliding hinge is not Korean scope',a,'toe.guide_clearance','unknown')

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ToeTests))
    (R/'docs/dishwashers/toe-tests.json').write_text(json.dumps({'passed':result.wasSuccessful(),'tests':result.testsRun,'case_count':len(ToeTests.records),'synthetic':True,'not_physical_hinge_verification':True,'cases':ToeTests.records},ensure_ascii=False,indent=2)+'\n','utf8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
