const fs=require('node:fs'),path=require('node:path');
let code=fs.readFileSync(path.join(__dirname,'../ovens/browser_planner.cjs'),'utf8');
code=code.replaceAll('docs/ovens/web-qa','docs/ovens-b2b/web-qa').replaceAll('127.0.0.1:4192','127.0.0.1:4196').replaceAll('local-oven-qa','local-oven-b2b-qa');
code=code.replace(/const ALL='[^']+'/,"const ALL='MZ385EBTAD MZ941CLCATD'");
code=code.replaceAll('MZ3217BGS','MZ941CLCATD');
module._compile(code,__filename);
