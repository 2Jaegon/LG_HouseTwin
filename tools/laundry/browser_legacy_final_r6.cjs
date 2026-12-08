/* Reuse all sixteen R5 assertions against the expanded editor; preserve historical QA output. */
const fs=require('node:fs'),path=require('node:path');
let source=fs.readFileSync(path.join(__dirname,'browser_stacking_r5.cjs'),'utf8');
const before="OUT=path.join(R,'docs/laundry/stacking-r5/web-qa')";
if(source.split(before).length!==2)throw Error('R5 output anchor changed');
source=source.replace(before,"OUT=path.join(R,'docs/laundry/expansion-60/final/editor-regression')");
if(source.split('value_mm:1950').length!==2)throw Error('R5 height fixture anchor changed');
source=source.replace('value_mm:1950','value_mm:900');
const launch=/const browser=await chromium\.launch\((\{headless:true,executablePath:'[^']+'\})\),page=/;
if(!launch.test(source))throw Error('R5 browser launch anchor changed');
source=source.replace(launch,'const owner=ownedBrowser=await chromium.launchServer($1),browser=await chromium.connect(owner.wsEndpoint()),page=');
source=source.replace('await browser.close();','await owner.kill();');
source=source.replace('})().catch(e=>{console.error(e);process.exit(1)});','})().catch(async e=>{console.error(e);if(ownedBrowser)await ownedBrowser.kill();process.exit(1)});');
new Function('require','__dirname','process','let ownedBrowser;\n'+source)(require,__dirname,process);
