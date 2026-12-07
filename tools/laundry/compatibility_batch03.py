"""One new exact tuple from the actual set component list, independent of sales/kit procurement."""
import json,copy
import lg_parser as P
from expansion_batch03 import ROOT,MODELS,QA,dump

def main():
    q=ROOT/'docs/laundry/expansion-60/remaining-review';e=json.loads((q/'KX23GNRENER-evidence.json').read_text(encoding='utf-8'));raw=(q/'KX23GNRENER-product.html').read_text(encoding='utf-8');s=P.rsc(raw)
    info=next(v for v in P.values(s,'modelInfo') if isinstance(v,dict) and v.get('salesModelCode')=='KX23GNRENER');assert info['salesSuffixCode']=='AKOR2'
    # The source contains the exact three dd entries under the component-list section, not a recommendation carousel.
    component_block=raw[raw.index('PdpPcInfoComponents_info_components_content'):];component_block=component_block[:component_block.index('deliverySlot')]
    required=['FX23GNGR (LG 트롬 오브제컬렉션 세탁기)','RD20ENER (LG 트롬 오브제컬렉션 건조기)','WMKITE (스태킹키트)'];assert all(v in component_block for v in required)
    path=MODELS/'shared/compatibility.json';table=json.loads(path.read_text(encoding='utf-8'));before=copy.deepcopy(table)
    if not any(r['lower']=='FX23GNGR' and r['upper']=='RD20ENER' for r in table['pairs']):
        row=copy.deepcopy(next(r for r in table['pairs'] if r['lower']=='FX25EAR' and r['upper']=='RD20ENER'))
        row.update(lower='FX23GNGR',upper='RD20ENER',recommended_kit='WMKITE',source=e['source'],locator='정확 KX23GNRENER.AKOR2 제품 구성품 dd: FX23GNGR / RD20ENER / WMKITE',independently_verified=True,user_supplied_official_combination=False,bluetooth='unverified')
        row['preview']['derivation']='Existing visualization convention only; exact kit assembly dimensions and installed height remain null.'
        table['pairs'].append(row)
    assert table['pairs'][:len(before['pairs'])]==before['pairs']
    dump(path,table);dump(QA/'new-compatibility-evidence.json',{'set_sku':'KX23GNRENER.AKOR2','source':e['source'],'exact_component_strings':required,'lower':'FX23GNGR','upper':'RD20ENER','documented_kit':'WMKITE','physical_compatibility':'confirmed','bluetooth':'unverified','kit_stock_assumed':False,'purchase_offer_added':False,'actual_kit_transform_verified':False,'white_FX23WNAR_cross_pair_inferred':False})
    print('ONE_OFFICIAL_EXACT_TUPLE_ADDED_NO_CROSS_INFERENCE')

if __name__=='__main__':main()
