"""Required boundary and safety regressions. Synthetic inputs are never installation guarantees."""
import copy,json,unittest
from pathlib import Path
from installation import evaluate, sweep
ROOT=Path(__file__).resolve().parents[2]
M=ROOT/'models/lg/dishwashers'
def meta(sku='DUE6BGL1E'):return json.loads((M/sku/'metadata/contract.json').read_text('utf8'))
def fixture(w=600,h=835,d=600):
    sample=lambda v,axis:[{'value':v,'unit':'mm','source':'measured','from':axis+'_inside_start','to':axis+'_inside_end','position':p,'confirmed':True} for p in ['front','back']]
    return {'work_scope':'furniture','opening':{'width':sample(w,'width'),'height':sample(h,'floor_to_under_counter'),'depth':sample(d,'front_to_back'),'sampling_complete':True,'level':True,'plumb':True,'obstructions_recorded':True},'fixation':{'left':True,'right':True,'left_panel_sound':True,'right_panel_sound':True,'countertop_fixed':True},'site':{'freezing_risk':False,'use':'household','sink_or_pipe_occupied':False,'special_work':[]},'nearby':{'induction':{'position':'none'},'oven_or_gas':False}}
class InstallationTests(unittest.TestCase):
    records=[]
    def check(self,name,site,id,expected,sku='DUE6BGL1E',trusted_fixture=None):
        contract=meta(sku)
        if trusted_fixture:contract['installation']['approved_alternatives']=[trusted_fixture]
        result=evaluate(contract,site);card=next(c for dom in result['domains'].values() for c in dom['checks'] if c['id']==id)
        self.assertEqual(card['status'],expected,name);self.records.append({'name':name,'sku':sku,'input':site,'expected':{id:expected},'actual':card,'overall':result['verdict']});return result
    def test_boundaries(self):
        for w,status in [(599,'unknown'),(600,'pass'),(605,'pass'),(606,'no_fit')]:self.check('standard width '+str(w),fixture(w=w),'opening.width',status)
        for d,status in [(550,'unknown'),(567,'unknown'),(599,'unknown'),(600,'pass')]:self.check('standard depth '+str(d),fixture(d=d),'opening.depth',status)
        for w,status in [(597,'no_fit'),(598,'unknown')]:self.check('guide boundary '+str(w),fixture(w=w),'opening.width',status)
        for d in [532,566.9,567,599.9]:
            site=fixture(d=d);site['alternative']={'sku':'DUE6BGL1E','approval_id':'synthetic-reviewed-alternative','customer_consent':True,'hose_path_checked':True}
            approved={'id':'synthetic-reviewed-alternative','sku':'DUE6BGL1E','verified':True,'source':{'url':'https://www.lge.co.kr/support/product-DUE6BGL1E','reference':'SYNTHETIC TEST RULE ONLY; not a real LG approval'},'document_sha256':'0'*64}
            self.check('synthetic trusted alternative '+str(d),site,'opening.depth','conditional',trusted_fixture=approved)
    def test_low_example(self):
        for h,status in [(834,'unknown'),(835,'unknown')]:
            site=fixture(h=h);site['toe']={'height_mm':120,'leg_raise_mm':20,'configuration_id':'lg-low-toe-120-leg-20'}
            self.check('low toe 120 + leg20 / '+str(h),site,'toe.height_configuration',status,'DEE6BGE')
    def test_fixation(self):
        for v,status in [(True,'pass'),(False,'no_fit'),(None,'unknown')]:
            site=fixture();site['fixation']['right']=v;self.check('fixation '+str(v),site,'fixation.right',status,'DUE4BGL1E')
    def test_missing_and_conflicts(self):
        site=fixture();self.check('missing hose path',site,'utilities.drain_route','unknown');self.check('missing outlet',site,'utilities.outlet','unknown');self.check('missing delivery',site,'delivery.route','unknown')
        site['opening']['width'].append({'value':599,'unit':'mm','source':'scan','from':'width_inside_start','to':'width_inside_end','confirmed':True})
        self.check('scan and tape conflict',site,'opening.width','unknown')
    def test_induction_and_sites(self):
        for pos,status in [('above','unknown'),('adjacent','pass')]:
            site=fixture();site['nearby']['induction']={'position':pos,'sku':'BEI3QKBLOE'};self.check('induction '+pos,site,'nearby.induction',status)
        site=fixture();site['site']['freezing_risk']=True;self.check('freezing balcony',site,'site.freezing','no_fit')
        site=fixture();site['site']['use']='research';self.check('research usage',site,'site.use','no_fit')
        site=fixture();site['site']['special_work']=[{'kind':'ceramic_drill','completed':False}];self.check('ceramic requires external prework',site,'site.special_work','conditional')
    def test_motion(self):
        # Small corner handle at a point crossed around 45 degrees, clear at 0/90.
        motion=meta()['motion']['preview'];pivot=motion['pivot_m'];r=.5
        obstacle={'id':'corner-handle','min_m':[-.02,pivot[1]+r/2**.5-.008,pivot[2]+r/2**.5-.008],'max_m':[.02,pivot[1]+r/2**.5+.008,pivot[2]+r/2**.5+.008],'source':'measured'}
        a=sweep(meta(),[obstacle],angles=[0,90]);b=sweep(meta(),[obstacle]);self.assertFalse(a['contacts']);self.assertTrue(b['contacts']);self.assertTrue(any(20<c['angle_deg']<70 for c in b['contacts']))
        site=fixture();site['obstacles']=[obstacle];result=self.check('preview-only intermediate collision',site,'motion.door','unknown');self.assertEqual(result['domains']['motion']['preview']['status'],'potential_contact')
    def test_lower_edge_below_preview_pivot(self):
        # The rendered door extends below its estimated axis. A low obstacle
        # must remain in the candidate sweep even though the axis is higher.
        obstacle={'id':'low-front-obstacle','min_m':[-.01,.100,.260],'max_m':[.01,.108,.280],'source':'measured'}
        site=fixture();site['obstacles']=[obstacle]
        result=self.check('door lower edge below estimated axis',site,'motion.door','unknown',sku='DUE4BGL1E')
        self.assertTrue(any(c['part']=='lower_edge' and c['angle_deg']==0 for c in result['domains']['motion']['preview']['contacts']))
    def test_never_fabricate_approval(self):
        r=evaluate(meta(),fixture());self.assertEqual(r['verdict'],'unknown');self.assertNotIn('설치 가능',r['label'])
        site=fixture(d=550);site['alternative']={'sku':'DUE6BGL1E','approved':True,'source':{'url':'https://www.lge.co.kr/support/product-DUE6BGL1E','reference':'unreviewed user assertion'},'customer_consent':True,'hose_path_checked':True}
        self.check('user LG URL cannot fabricate approval',site,'opening.depth','unknown')
    def test_delivery_and_racks(self):
        site=fixture();site['delivery']={'segments':[{'kind':k,'source':'measured','verified':True,'fits':True,'actual':[1000,2000],'reference':[650,900]} for k in ['elevator','entrance','corridor_turn','threshold']]}
        self.check('manual fits flags cannot approve delivery',site,'delivery.route','unknown')
        for s in site['delivery']['segments']:s.update(unit='mm',datum='synthetic measured route and packaging envelope',reference_source='same_unit_measured',reference_evidence='synthetic package and whole route fixture',whole_path_measured=True)
        self.check('transport numeric inspected items',site,'delivery.route','pass')
        site['delivery']['segments'][1]['actual']=[600,2000]
        self.check('transport measured envelope violation',site,'delivery.route','no_fit')
        site=fixture();site['obstacles']=[{'id':'opposite-drawer','min_m':[-.2,.54,.5],'max_m':[.2,.62,.6]}]
        r=evaluate(meta(),site);assert r['domains']['motion']['preview']['racks']['upper']['contacts'];self.assertEqual(r['domains']['motion']['verdict'],'unknown')

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(InstallationTests);result=unittest.TextTestRunner(verbosity=2).run(suite)
    out=ROOT/'docs/dishwashers/installation-tests.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps({'passed':result.wasSuccessful(),'tests':result.testsRun,'cases':InstallationTests.records,'synthetic':True,'not_physical_installation_guarantee':True},ensure_ascii=False,indent=2)+'\n','utf8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
