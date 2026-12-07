"""Compare each exact FX23 photo set to its exported GLB, using washer-specific photo indexes."""
import visual_expansion_r6 as visual
from expansion_batch03 import QA,SKUS
visual.QA=QA;visual.SKUS=SKUS;visual.PLAN_CATEGORY='washers'
visual.PHOTO_LAYOUT={s:{'front':1,'threequarter':3,'side':8,'open':5,'control':12} for s in SKUS}
if __name__=='__main__':visual.main()
