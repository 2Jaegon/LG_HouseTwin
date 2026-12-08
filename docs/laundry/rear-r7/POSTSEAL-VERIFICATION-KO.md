# 봉인 후 검증

ZIP3개는 봉인 후 수정하지 않았다. packages.json의 repository_file에도 동일 바이트를 Git LFS로 전달한다. ZIP의 내부 MANIFEST와 외부 PACKAGES를 SHA256으로 비교한다.

실제 봉인 Web ZIP의 적용기를 별도 정확기준 파일 fixture에서 --check → --apply → --verify-installed → --rollback 실행해49파일 원복과 두 합성 보호파일 보존을 확인했다. 실제8010이나 원본 고객 데이터는 이 테스트에서 수정하지 않았다. 실제 편집기 검수는 editor/results.json으로 구분한다.

Windows 한글경로의 자식 Python 출력 캡처는 UTF-8로 실행한다. 첫 검증은 CP949 출력과 UTF-8 캡처 차이로 적용 뒤 로그 해독에서 중단됐다. 그 별도fixture를 확인·롤백하고49파일 완전원복을 대조한 뒤 아래환경에서 새fixture 전체를 통과했다. 실제8010과 모델에는 영향이 없다.

```powershell
$env:PYTHONIOENCODING='utf-8'
python tools/laundry/verify_sealed_zip_r7.py --web-zip '<봉인 Web.zip>' --baseline-receipt '<로컬 비공개 적용복구 기록>' --scratch 'tmp/r7-zip-apply-새이름'
```

모델·웹·코드 검수와 실제 현장 승인은 별개다. 후면 정밀치수·재질, 키트 장착기준·완료높이, 문 전체 경로와 실제 급배수/전원/지지/반입/정비조건은 확인 필요다. 원격 업로드·새 Git/LFS 다운로드 검증은 ZIP 봉인 뒤 별도 영수증으로 기록한다.
