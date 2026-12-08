"""Release only the separately assessed FX23 washer models and their exact editor hashes."""
import release_expansion_r6 as release
from expansion_batch03 import QA,SKUS,GROUPS
release.QA=QA;release.SKUS=SKUS;release.GROUPS=GROUPS;release.REVISION='r6-batch03';release.PLAN_CATEGORY='washers'
if __name__=='__main__':release.main()
