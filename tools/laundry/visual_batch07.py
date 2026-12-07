import visual_expansion_r6 as visual
from expansion_batch07 import QA,SKUS
visual.QA=QA;visual.SKUS=SKUS;visual.PLAN_CATEGORY='dryers';visual.PHOTO_LAYOUT={s:{'front':1,'threequarter':3,'side':6,'open':5,'control':9} for s in SKUS}
if __name__=='__main__':visual.main()
