from pathlib import Path,PurePosixPath
import json,hashlib,zipfile
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR';path=r.parent/'output/lg-fridge-refined-20261130/G646GBB341-web-handoff.zip'
with zipfile.ZipFile(path) as z:
 names=z.namelist();assert len(names)==len(set(names))
 assert all(not PurePosixPath(x).is_absolute() and '..' not in PurePosixPath(x).parts for x in names)
 manifest=json.loads(z.read('integration/package-manifest.json'))
 assert len(names)==len(manifest['files'])+1
 for file in manifest['files']:
  data=z.read(file['path']);assert len(data)==file['bytes'];assert hashlib.sha256(data).hexdigest()==file['sha256']
  assert data==(m/file['path']).read_bytes(),file['path']
 assert manifest['official_lower_maximum_deg'] is None and not manifest['overall_complete']
 assert 'official_all_door_ranges' in manifest['pending_gates']
 report={'passed':True,'archive_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'archive_bytes':path.stat().st_size,'verified_entries':len(names),'manifest_has_all_file_hashes':True,'current_canonical_files_match_archive':True,'original_handoff_zip_included':False,'production_deployed':False}
(m/'qa/package-verification.json').write_text(json.dumps(report,indent=2)+'\n','utf-8');print(json.dumps(report))
