import unittest
from geometry import measured_checks,valid_box

def box(name,lo,hi,verified=True):return dict(id=name,min=lo,max=hi,verified=verified)

class GeometryTests(unittest.TestCase):
 def setUp(self):self.body=box('synthetic_body',[0,0,0],[100,200,100])
 def test_desktop_measured_collision(self):
  hits=measured_checks(self.body,{'body_pose_measured':True},[box('wall',[90,0,0],[110,300,100])])
  self.assertTrue(hits[0]['verified'])
 def test_estimated_collision_remains_unknown(self):
  self.assertFalse(measured_checks(self.body,{},[box('wall',[90,0,0],[110,300,100])])[0]['verified'])
 def test_body_fits_but_external_does_not(self):
  site={'cabinet_interior_box_mm':box('cabinet',[-10,-10,-10],[110,210,110]),'installed_components_mm':[box('synthetic_external',[101,0,0],[150,50,50])]}
  self.assertEqual(measured_checks(self.body,site,[])[0]['id'],'component_boundary:synthetic_external')
 def test_service_space_blocked(self):
  site={'service_volumes_mm':[box('filter_access',[0,200,0],[100,300,100])]}
  hits=measured_checks(self.body,site,[box('shelf',[0,250,0],[100,260,100])])
  self.assertTrue(hits[0]['verified']);self.assertEqual(hits[0]['id'],'service:filter_access:shelf')
 def test_external_pair_collision(self):
  site={'installed_components_mm':[box('a',[200,0,0],[300,100,100]),box('b',[250,0,0],[350,100,100])]}
  self.assertEqual(measured_checks(self.body,site,[])[0]['id'],'components:a:b')
 def test_invalid_boxes(self):
  for b in [{},box('a',[0,0,0],[0,1,1]),box('a',[0,0,0],[float('nan'),1,1])]:self.assertFalse(valid_box(b))
if __name__=='__main__':unittest.main()
