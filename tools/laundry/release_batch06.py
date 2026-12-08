"""Release only the separately assessed traditional-interface washer models and their exact editor hashes."""
import release_expansion_r6 as release
from expansion_batch06 import QA,SKUS,GROUPS
release.QA=QA;release.SKUS=SKUS;release.GROUPS=GROUPS;release.REVISION='r6-batch06';release.PLAN_CATEGORY='washers'
if __name__=='__main__':release.main()
