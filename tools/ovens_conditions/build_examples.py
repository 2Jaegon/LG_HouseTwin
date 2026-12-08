from common import *
sys.path.insert(0,str(R.parent/'housetwin-redesign/tools'));import local_bootstrap
sys.path.insert(0,str(R/'tools/ovens'))
from service import CONTRACTS
from installation import evaluate
def main():
 E=R/'examples/ovens-conditions';request=read(E/'unverified-pair.request.json');result=evaluate(CONTRACTS[request['oven_sku']],request['site'],{'elevation_mm':850});assert next(c for c in result['checks'] if c['id']=='pair.scope')['status']==request['expected_pair_scope'];dump(E/'unverified-pair.response.json',result)
 # Real evaluator output shape, with synthetic measurements and no site approval.
 site=read(E/'unverified-pair.request.json')['site'];site.update(installation_profile='guide:upper:oven',installation_drawing='guide:upper:oven',location='tall_cabinet_middle');site['opening.width']={'samples':[{'value':561,'source':'synthetic_fixture','datum':'합성 장 개구 전 구간'}],'coverage_complete':True};site['construction']['plans']={'opening.width':{'proposed_value':562,'source':'synthetic_fixture','datum':'합성 현장 시공 가능성','description':'개구 확장 후 재측정','feasibility_confirmed':True}};result=evaluate(CONTRACTS[request['oven_sku']],site,{'elevation_mm':850});assert next(c for c in result['checks'] if c['id']=='opening.width')['decision']=='work_required';dump(E/'work-required.response.json',result);print('OVEN_INTERFACE_EXAMPLES_VERIFIED')
if __name__=='__main__':main()
