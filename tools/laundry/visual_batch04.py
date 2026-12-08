"""Exact model photo indexes; FG19VNR has an opened side view, not an opened front photo."""
import visual_expansion_r6 as visual
from expansion_batch04 import QA,SKUS
visual.QA=QA;visual.SKUS=SKUS;visual.PLAN_CATEGORY='washers'
visual.PHOTO_LAYOUT={s:{'front':1,'threequarter':3,'side':7 if s=='FG21KNR' else 8,'open':9 if s=='FG19VNR' else 5,'control':10 if s=='FG21KNR' else 12} for s in SKUS}
visual.PHOTO_LAYOUT['FG19VNR'].update(open_render='open-side.png',drum_reference=1,drum_reference_title='OFFICIAL drum visible through closed glass')
if __name__=='__main__':visual.main()
