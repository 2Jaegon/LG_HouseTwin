"""Measured installation geometry in world millimetres. No SKU assumptions."""
from rules import finite, overlap

def valid_box(box):
 return isinstance(box,dict) and all(isinstance(box.get(k),list) and len(box[k])==3 and all(finite(v) for v in box[k]) for k in ('min','max')) and all(a<b for a,b in zip(box['min'],box['max']))

def contains(outer,inner):
 return all(outer['min'][i]<=inner['min'][i] and inner['max'][i]<=outer['max'][i] for i in range(3))

def measured_checks(body,site,obstacles):
 """Return independent findings; dimensions alone never certify insertion/service."""
 findings=[]
 measured=site.get('body_pose_measured') is True or site.get('lower_pose_measured') is True
 for ob in obstacles:
  if overlap(body,ob):findings.append(dict(id='body:'+ob['id'],verified=measured and ob.get('verified') is True))
 interior=site.get('cabinet_interior_box_mm')
 if valid_box(interior) and not contains(interior,body):
  findings.append(dict(id='cabinet_interior_boundary',verified=measured and interior.get('verified') is True))
 # These are site-measured installed components, never product catalogue assets.
 for component in site.get('installed_components_mm',[]):
  if not valid_box(component):continue
  verified=component.get('verified') is True
  if overlap(component,body):findings.append(dict(id='component_body:'+component['id'],verified=verified and measured))
  if valid_box(interior) and not contains(interior,component):
   findings.append(dict(id='component_boundary:'+component['id'],verified=verified and interior.get('verified') is True))
  for ob in obstacles:
   if overlap(component,ob):findings.append(dict(id='component:'+component['id']+':'+ob['id'],verified=verified and ob.get('verified') is True))
 components=site.get('installed_components_mm',[])
 for i,a in enumerate(components):
  for b in components[i+1:]:
   if overlap(a,b):findings.append(dict(id='components:'+a['id']+':'+b['id'],verified=a.get('verified') is True and b.get('verified') is True))
  # Service volumes describe empty space, not additional solid filter tanks.
 for envelope in site.get('service_volumes_mm',[]):
  for ob in obstacles+site.get('installed_components_mm',[]):
   if overlap(envelope,ob):findings.append(dict(id='service:'+envelope['id']+':'+ob['id'],verified=envelope.get('verified') is True and ob.get('verified') is True))
 return findings
