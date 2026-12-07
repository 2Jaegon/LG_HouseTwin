"""Exact model photo indexes; FG19VNR has an opened side view, not an opened front photo."""
import visual_expansion_r6 as visual
from expansion_batch05 import QA,SKUS
visual.QA=QA;visual.SKUS=SKUS;visual.PLAN_CATEGORY='washers'
visual.PHOTO_LAYOUT={s:{'front':1,'threequarter':3,'side':7,'open':4 if s=='F24WDLPR' else 5,'control':8 if s=='F21VDSKR' else 9} for s in SKUS}
visual.PHOTO_LAYOUT['F21VDSKR']['side_render']='open-side.png'
if __name__=='__main__':visual.main()
