"""Exact WL/WA evidence, excluded supply channels and retained pending field checks."""
import copy,json,unittest,struct
from expansion_batch11 import ROOT,MODELS,QA,SKUS,GROUPS,NO_DRYER_WATER,PAGES,digest
from field_installation import evaluate_site,load_rules,pose_signatures
from installation import evaluate
from test_batch08 import observation

class Batch11Tests(unittest.TestCase):
    def setUp(self):self.rules=load_rules();self.cs={s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS}
    def rows(self,s,p=None,g=None,site=None):
        site=copy.deepcopy(site or {});site.setdefault('products',{})[s]=p or {};return {r['id']:r for r in evaluate_site([self.cs[s]],g or {'mode':'one_body'},site,self.rules)['checks']}
    def test_exact_one_body_identity_manual_and_geometry_scope(self):
        self.assertEqual(len(set(GROUPS.values())),3)
        for s,c in self.cs.items():
            self.assertEqual(c['full_sales_code'],s+'.AKOR');self.assertEqual(c['asset']['file'],'lg-laundry/'+s+'-interactive.glb');self.assertEqual(c['product_kind'],'one_body_wash_tower');self.assertTrue(c['components']['single_purchase_item']);self.assertFalse(c['components']['standalone_substitution_allowed']);self.assertEqual(c['geometry_group'],GROUPS[s]);src=self.rules['models'][s]['sources']['location'];self.assertEqual(src['model'],s);self.assertEqual(src['component_mapping'],c['components']['declared']);self.assertEqual(src['sha256'],c['installation']['manual']['sha256']);self.assertEqual(src['pdf_page'],PAGES[s]['location'])
    def test_no_external_dryer_water_is_model_specific_not_a_shell_property(self):
        for s in SKUS:
            p=self.rules['models'][s];r=self.rows(s);old=s in NO_DRYER_WATER;self.assertEqual(s+'.dryer_water.route' in r,not old);self.assertEqual(s+'.water.branch_assembly' in r,not old);self.assertEqual(s+'.water.connection_assembly' in r,old);self.assertIn(s+'.drain.route',r);self.assertIn(s+'.dryer_drain.route',r);self.assertIn(s+'.drain.bundle',r);self.assertEqual(p['inlet']['nominal_replacement_parts_mm']['washer_cold'],1250 if old else 500);self.assertEqual('dryer_water' in p['inlet']['nominal_replacement_parts_mm'],not old);self.assertIsNone(p['inlet']['manufacturer_total_hose_limit_mm']);self.assertIsNone(p['drain']['manufacturer_total_hose_limit_mm'])
    def test_exact_source_boundaries_and_unknown_right_hand_layout(self):
        for s in SKUS:
            for val,status in [(199.9,'no_fit'),(200,'pass')]:
                r=self.rows(s,{'tap_layout':observation(case='rear'),'wall_clearance':{'rear':observation(value_mm=val)}})[s+'.wall.rear'];self.assertEqual(r['status'],status);self.assertEqual(r['source']['pdf_page'],PAGES[s]['location'])
            for val,status in [(1999.9,'no_fit'),(2000,'pass')]:self.assertEqual(self.rows(s,{'tap_layout':observation(case='rear')},site={'space':{'height':observation(value_mm=val)}})[s+'.space.minimum_height']['status'],status)
            for val,status in [(49.9,'no_fit'),(50,'pass'),(1000,'pass'),(1000.1,'no_fit')]:self.assertEqual(self.rows(s,{'water_pressure':observation(value_kpa=val)})[s+'.water_pressure']['status'],status)
            r=self.rows(s,{'tap_layout':observation(case='right_side_unverified'),'wall_clearance':{'rear':observation(value_mm=200)}});self.assertEqual(r[s+'.wall.rear']['status'],'unknown');self.assertIsNone(r[s+'.wall.rear']['comparison']['required'])
    def test_connection_and_bundle_observations_are_independent_and_pose_bound(self):
        for s in SKUS:
            g={'mode':'one_body','poses':[{'origin_mm':[0,0,0],'yaw_rad':0}]};sig=pose_signatures([self.cs[s]],g,{})[s];old=s in NO_DRYER_WATER;key='water_connection_assembly' if old else 'cold_branch_assembly';suffix='.water.connection_assembly' if old else '.water.branch_assembly';p={'observation_pose_signature':sig,key:observation(verified_connection=True)};r=self.rows(s,p,g);self.assertEqual(r[s+suffix]['status'],'pass');self.assertEqual(r[s+'.drain.bundle']['status'],'unknown');p['drain_bundle']=observation(secured=True);self.assertEqual(self.rows(s,p,g)[s+'.drain.bundle']['status'],'pass');moved=copy.deepcopy(g);moved['poses'][0]['origin_mm'][0]=50;raised=copy.deepcopy(p);raised['floor']={'base_raise':observation(value_mm=10)}
            for id in [s+suffix,s+'.drain.bundle']:
                self.assertEqual(self.rows(s,p,moved)[id]['status'],'unknown');self.assertEqual(self.rows(s,raised,g)[id]['status'],'unknown')
    def test_whole_open_depth_and_preview_do_not_clear_electric_or_physical_sweeps(self):
        table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'))
        for s,c in self.cs.items():
            r=evaluate([c],{'mode':'one_body'},{},table);self.assertEqual(len(r['skus']),1);self.assertEqual(len(r['motion']['official_open_depths']),1);self.assertEqual(r['motion']['official_open_depths'][0]['value'],1410);self.assertEqual(len(r['motion']['swept_envelopes']),2);self.assertEqual(r['motion']['status'],'unknown');self.assertNotEqual(r['site']['status'],'fit');self.assertIsNone(c['motion']['official_max_angle_deg']);rows=self.rows(s);self.assertEqual(rows[s+'.power.model_configuration']['status'],'unknown');self.assertIsNone(self.rules['models'][s]['electrical']['required_connection_count'])
    def test_photo_texture_aspect_provenance_and_static_display_scope(self):
        for s,c in self.cs.items():
            a=c['appearance_interface'];e=a['control_texture'];self.assertFalse(e['physical_measurement']);self.assertTrue(e['aspect_preserved']);self.assertTrue(e['representative_static_display_only']);self.assertEqual(digest(ROOT/e['source_file']),e['source_sha256']);self.assertEqual(digest(ROOT/e['texture_file']),e['texture_sha256']);png=(ROOT/e['texture_file']).read_bytes();self.assertEqual(png[:8],b'\x89PNG\r\n\x1a\n');w,h=struct.unpack_from('>2I',png,16);self.assertEqual([w,h],e['texture_size_px']);self.assertLess(abs(w/h-e['display_plane_m'][0]/e['display_plane_m'][1]),.01);self.assertEqual(a['drawer_profile'],'flush' if s.startswith('WA2525') else 'recessed')
    def test_delivered_glb_has_two_door_clips_lcd_and_right_local_parts(self):
        for s in SKUS:
            raw=(MODELS/s/'web'/(s+'-interactive.glb')).read_bytes();self.assertEqual(raw[:4],b'glTF');n=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+n]);names={o.get('name') for o in g['nodes']};self.assertIn('TowerLCDPhotoPanel',names);self.assertIn('Washer_LCDThreeDirectionPressedRear',names);self.assertIn('Washer_WLCentreHubRing' if s.startswith('WL') else 'Washer_WAFlatCentreCap',names);self.assertEqual('TowerFlushDrawerFace' in names,s.startswith('WA2525'));self.assertEqual({a['name'] for a in g['animations']},{'WasherDoorOpen','DryerDoorOpen'});self.assertTrue(all('bufferView' in im for im in g['images']))
if __name__=='__main__':unittest.main()
