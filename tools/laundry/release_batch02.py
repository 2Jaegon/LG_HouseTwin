"""Identical frozen appearance/editor gates, scoped to the next eleven exact SKUs."""
import release_expansion_r6 as release
from expansion_batch02 import QA,SKUS,GROUPS
release.QA=QA;release.SKUS=SKUS;release.GROUPS=GROUPS;release.REVISION='r6-batch02'
if __name__=='__main__':release.main()
