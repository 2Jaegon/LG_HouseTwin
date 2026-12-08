import copy
from .test_laundry_stack_service import home

def capture(home,monkeypatch):
 import core.service as module
 svc,pid,*_=home;calls=[]
 monkeypatch.setattr(svc.benefit_client,'get_snapshot',lambda:({},False,None))
 def calculate(skus,snapshot,**kwargs):calls.append({'skus':skus,'kwargs':kwargs});return calls[-1]
 monkeypatch.setattr(module,'calc_benefits',calculate)
 return svc,pid,calls

def test_default_over20_benefit_input_excludes_information_only_but_keeps_quantity(home,monkeypatch):
 svc,pid,calls=capture(home,monkeypatch);p=svc.get_project(pid);p['scene_state']['placements']=[{'placement_id':f'qa{i}','sku':s} for i,s in enumerate(['FX25GAR']*21+['RG20GN','decor:basecab'])];svc._save_project(p)
 original=copy.deepcopy(svc.db.get('project',pid));result=svc.estimate_benefits(pid,models=None)
 assert result['skus']==['FX25GAR']*21;assert 'RG20GN' not in result['kwargs']['catalog_prices'];assert svc.db.get('project',pid)==original

def test_explicit_benefits_keep_duplicates_unknowns_and_other_eligible_appliances(home,monkeypatch):
 svc,pid,calls=capture(home,monkeypatch)
 dw=next(p.sku for p in svc.catalog.products if p.category=='dishwasher' and p.purchase_eligible and isinstance(p.price_krw,int))
 fridge=next(p.sku for p in svc.catalog.products if p.category=='refrigerator' and p.purchase_eligible and isinstance(p.price_krw,int))
 result=svc.estimate_benefits(pid,models=[dw,dw,fridge,'RG20GN','NOT-IN-CATALOG'])
 assert result['skus']==[dw,dw,fridge,'NOT-IN-CATALOG'];assert dw in result['kwargs']['catalog_prices'] and fridge in result['kwargs']['catalog_prices']

def test_all_product_exclusion_flag_values_match_the_existing_property(home,monkeypatch):
 svc,pid,calls=capture(home,monkeypatch);product=svc.catalog.get('FX25GAR');old=dict(product.options)
 try:
  for value in [False,0,'false','0']:
   product.options={**old,'purchase_eligible':value};assert product.purchase_eligible is False
   assert svc.estimate_benefits(pid,models=['FX25GAR'])['skus']==[]
 finally:product.options=old
