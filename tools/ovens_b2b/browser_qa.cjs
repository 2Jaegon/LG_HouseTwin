// Reuse the reviewed editor suite, with isolated B2B fixture and output receipts.
const fs=require('node:fs'),path=require('node:path');
let code=fs.readFileSync(path.join(__dirname,'../ovens/browser_qa.cjs'),'utf8');
code=code.replaceAll('docs/ovens/web-qa','docs/ovens-b2b/web-qa').replaceAll('127.0.0.1:4192','127.0.0.1:4196').replaceAll('local-oven-qa','local-oven-b2b-qa');
code=code.replace(/const all='[^']+'/,"const all='MZ385EBTAD MZ941CLCATD MLJ39HW MZ941CLCAT MZ3217BGS'");
module._compile(code,__filename);
