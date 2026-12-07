import test from 'node:test';
import assert from 'node:assert/strict';
import {matchesProductQuery} from '../../apps/web/js/filters.js';

test('판매 코드와 본체 모델명을 같은 제품으로 검색하고 설치 방식·다른 모델을 섞지 않는다',()=>{
  const family={name:'LG QNED AI 스탠드형',variants:[{sku:'65QNED65BBA',color:'블랙',options:{sales_code:'65QNED65BBS',model_code:'65QNED65BBA',screen_in:65}}]};
  for(const query of ['65qned65bbs','65QNED65BBA','TV 블랙'])assert.equal(matchesProductQuery(query,family,'TV'),true,query);
  assert.equal(matchesProductQuery('65QNED65BBW',family,'TV'),false);
  assert.equal(matchesProductQuery('벽걸이형',family,'TV'),false);
});
