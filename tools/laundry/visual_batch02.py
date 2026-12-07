"""Exact photo indexes differ for RD25; never compare dimensional artwork as a product view."""
import visual_expansion_r6 as visual
from expansion_batch02 import QA,SKUS
visual.QA=QA;visual.SKUS=SKUS
visual.PHOTO_LAYOUT={s:{'front':1,'threequarter':3,'side':8,'open':5,'control':12} for s in SKUS if s.startswith('RD25')}
visual.PHOTO_LAYOUT['RD25IS']['front']=7
if __name__=='__main__':visual.main()
