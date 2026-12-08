"""Improve the two existing purchase-demo assets without adding SKUs or compatibility."""
from expansion_r6 import ROOT,MODELS,dump,digest
SKUS=['FG24EN','RG20GN'];GROUPS={'FG24EN':'LW-FG24EN','RG20GN':'LD-RG20GN-820'}
QA=ROOT/'docs/laundry/expansion-60/batch-12'
PALETTES={s:{'metallic':.03,'roughness':.42} for s in SKUS}
PHOTO_LAYOUT={s:{'front':1,'threequarter':2,'side':6,'open':4,'control':10} for s in SKUS}
