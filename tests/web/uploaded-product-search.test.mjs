import test from 'node:test';
import assert from 'node:assert/strict';
import {matchesProductQuery,matchingProductSku} from '../../apps/web/js/filters.js';

test('판매 코드와 본체 모델명을 같은 제품으로 검색하고 설치 방식·다른 모델을 섞지 않는다',()=>{
  const family={name:'LG QNED AI 스탠드형',variants:[{sku:'65QNED65BBA',color:'블랙',options:{sales_code:'65QNED65BBS',model_code:'65QNED65BBA',screen_in:65}}]};
  for(const query of ['65qned65bbs','65QNED65BBA','TV 블랙'])assert.equal(matchesProductQuery(query,family,'TV'),true,query);
  assert.equal(matchesProductQuery('65QNED65BBW',family,'TV'),false);
  assert.equal(matchesProductQuery('벽걸이형',family,'TV'),false);
});

test('첨부 판매 코드를 찾으면 같은 형상의 다른 TV 대신 정확한 모델을 카드와 배치 대상으로 선택한다',()=>{
  const variants=[{sku:'65QNED65BBA',options:{sales_code:'65QNED65BBS',model_code:'65QNED65BBA'}},
                  {sku:'65QNED8MBEA',options:{sales_code:'65QNED8MBES',model_code:'65QNED8MBEA'}}];
  assert.equal(matchingProductSku('65qned8mbes',variants,'65QNED65BBA'),'65QNED8MBEA');
  assert.equal(matchingProductSku('65QNED8MBEA',variants,'65QNED65BBA'),'65QNED8MBEA');
  assert.equal(matchingProductSku('65QNED',variants,'65QNED8MBEA'),'65QNED8MBEA');
  assert.equal(matchingProductSku('벽걸이 TV',variants,'65QNED65BBA'),null);
  assert.equal(matchingProductSku('65',variants,'65QNED65BBA'),null);
  assert.equal(matchingProductSku('65QNED8MBES',variants.slice(0,1),'65QNED65BBA'),null);
});
