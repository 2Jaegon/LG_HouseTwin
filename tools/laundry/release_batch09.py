import release_expansion_r6 as release
from expansion_batch09 import QA,SKUS,GROUPS
release.QA=QA;release.SKUS=SKUS;release.GROUPS=GROUPS;release.REVISION='r6-batch09';release.PLAN_CATEGORY='towers'
if __name__=='__main__':release.main()
