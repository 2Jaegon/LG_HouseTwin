// Run against a signed-in development editor using Ego's Page API.
// The caller owns viewport/zoom, panel state and the isolated fixture project.
import assert from 'node:assert/strict';

export async function inspectEditorHeader(page) {
  return page.evaluate(() => {
    const rect = selector => {
      const el = document.querySelector(selector);
      if (!el || !el.getClientRects().length) return null;
      const r = el.getBoundingClientRect();
      return { x:r.x, y:r.y, width:r.width, height:r.height, left:r.left, right:r.right, top:r.top, bottom:r.bottom };
    };
    const hit = selector => {
      const el = document.querySelector(selector), r = el?.getBoundingClientRect();
      return r ? document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('button')?.id : null;
    };
    const shown = selector => {
      const r=document.querySelector(selector)?.getBoundingClientRect();
      return !!r && r.width>2 && r.height>2;
    };
    return {
      width:innerWidth, height:innerHeight, dpr:devicePixelRatio,
      header:rect('body > .top'),
      save:rect('#saveBtn'), account:rect('#acctBtn'), avatar:rect('#acctBtn .acct-ava'),
      install:rect('#install'), files:rect('.file-bar'), status:rect('#savebar'),
      saveHit:hit('#saveBtn'), accountHit:hit('#acctBtn'),
      profileNameVisible:shown('#acctBtn .acct-name'), profileRoleVisible:shown('#acctBtn .acct-role'),
      hauniOpen:!!document.querySelector('.studio.hd-on'),
    };
  });
}

export function assertEditorHeader(result) {
  const { save,account,avatar }=result;
  assert.ok(save && account && avatar,'Save, account and avatar must stay visible');
  const separation = (a,b) => Math.hypot(Math.max(a.left-b.right,b.left-a.right,0),Math.max(a.top-b.bottom,b.top-a.bottom,0));
  assert.ok(separation(save,account)>=8,`Save/account need >=8px clearance: ${JSON.stringify({save,account})}`);
  assert.ok(separation(save,avatar)>=8,'Avatar must not extend into the save target or focus clearance');
  for(const [name,r] of Object.entries({save,account,avatar})){
    assert.ok(r.left>=4 && r.right<=result.width-4 && r.top>=4 && r.bottom<=result.height-4,`${name} and its focus ring must fit the viewport`);
    assert.ok(r.top>=result.header.top+4 && r.bottom<=result.header.bottom-4,`${name} must fit inside its header with focus clearance`);
  }
  assert.ok(save.height>=38 && account.height>=40,'Existing clickable target sizes must not shrink');
  assert.equal(result.saveHit,'saveBtn','Save center must hit save');
  assert.equal(result.accountHit,'acctBtn','Account center must hit account');
}
