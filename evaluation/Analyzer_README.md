# GDDC Experiment Analyzer

GDDC Phase 2의 `experiment.json`을 여러 개 불러와 분석하는 오프라인 평가 모듈. 기존 `src/`나 실험 로그를 변경하지 않는다. LLM API 호출, 벡터 인덱싱, RDF 변환은 필요하지 않다.

```powershell
streamlit run evaluation/dashboard.py --server.address 127.0.0.1
```

```python
from evaluation import load_experiment, analyze, compare

records = load_experiment('experiment.json')
reports = [analyze(r, threshold=40) for r in records]
print(reports[0]['graph'])
```


## 화면 구성

| 탭 | 주요 기능 |
| --- | --- |
| Overview | 모델, 설정, 종료 상태, 문서/프롬프트/스키마/소스 해시, 토큰 및 시간, 원본 프롬프트/스키마 |
| Extraction | raw/valid/invalid/duplicate, 고유 SPO 및 S/P/O/Entity, 구조 검증 통과율 및 보존율 |
| Structure | S/P/O 문자 수 통계, 공통 구간 히스토그램(%), 박스플롯, 등장 빈도, 길이 임계값 |
| Coverage | 본문·부칙·별표별 커버리지, 조항별 Triple/Entity/Predicate 수, 추출 밀도, 누락 조항과 원문, 잘못된 Source ID |
| Graph | 순수 SPO 그래프의 노드/엣지/밀도/연결 그룹/degree/leaf/self-loop 통계 |
| Cross-source | 공유 Entity, Source 쌍/연결 그룹, Hub 제외 실험, Heatmap, N-hop 탐색 |
| Inspector | S/P/O 부분 검색, SourceUnit 필터, 길이 필터/정렬, 실제 Triple JSON 및 원문/Metadata/Offset, invalid 목록 |
| Comparison | 기준 실험 선택, 설정 일치 여부, 절대/상대 변화량, JSON 및 CSV 다운로드 |

## 지표 정의 및 주의사항

- 문자열은 별도의 정규화 없이 정확히 일치하는 경우 동일 Entity/Predicate로 처리한다. 길이는 Python `len()` (Unicode 코드포인트, 공백 포함), 표준편차는 모집단 표준편차, p90은 NumPy percentile 기본 선형 보간이다.
- Raw/invalid/duplicate는 로그의 기록값, valid 및 고유 SPO/Entity/Predicate는 저장 그래프에서 재계산한다. Validation pass rate=(raw-invalid)/raw, retained ratio=valid/raw. 중복 제거가 발생하면 두 비율이 다를 수 있다. 일부 로그 지표와 재계산 결과가 불일치하면 경고한다.
- Source Coverage=하나 이상의 저장 Triple이 참조하는 알려진 SourceUnit / 전체 SourceUnit. 출처의 의미적 정확성을 뜻하지 않는다. 한 Triple이 여러 SourceUnit을 참조할 경우 각 단위에 한 번씩 집계한다. 추출 밀도=조항 Triple 수 / 원문 문자 수 × 1,000.
- 그래프는 고유 SPO마다 방향성 간선 하나를 갖는 MultiDiGraph. 출처만 다른 동일 SPO는 간선 하나. 서로 다른 Predicate를 갖는 같은 S/O 간선은 별개. 연결 그룹, 밀도, 평균 degree, leaf, top5 degree share는 자기 루프를 제거한 무방향 단순 투영 그래프에 대해 계산한다. in/out-degree 및 self-loop는 MultiDiGraph 기준이다. SourceUnit은 SPO 그래프 노드에 포함하지 않는다.
- Cross-source Entity는 두 개 이상의 알려진 SourceUnit을 참조하는 Triple의 Subject/Object에 등장하는 동일 문자열. Source Graph는 모든 SourceUnit을 노드로 포함하며 공통 Entity를 공유하는 조항 쌍만 연결한다. edge weight=공유 Entity 개수. Hub 제외 시 제외된 Entity를 분모에서도 제거한다. N-hop은 Source Graph에서 시작 Source를 제외하고 탐색한 결과. 명시적 조항 참조 관계는 별도 분석 대상이다. Hub 제외 결과는 진단용이며 내보낸 기본 report는 원래 그래프 기준이다.
- 값이 측정되지 않았거나 분모가 0이면 N/A(null). graph가 없는 실패/파싱 전용 로그와 실제 빈 graph를 구분한다. 입력이 현재 GDDC 형식이 아니면 명시적인 오류를 표시한다. 향후 스키마를 크게 변경한다면 loader를 확장해야 한다.
- 다른 문서 해시 또는 SourceUnit 구성끼리는 조항별 비교를 제한한다. 모델별 토크나이저 및 백엔드 차이로 시간/토큰은 환경에 의존한다. 전체 run time은 다중 문서 로그에서 반복 표시되며 개별 문서 소요 시간이 아니다.
- 변화량=비교 실험−기준 실험, 상대 변화율=변화량/기준×100. 기준이 0이면 상대 변화율은 N/A. 비율 지표 delta는 0~1 단위이다(0.05 = 5%p).
- 의미 정확성, Gold Standard 기반 Precision/Recall/F1, 실제 Retrieval 평가 및 인터랙티브 KG Viewer는 구현 범위에서 제외했다. Heatmap은 한 번에 최대 100개 SourceUnit. Source pair 생성은 고빈도 Entity의 연결 수에 따라 제곱 규모로 커질 수 있으므로 대규모 corpus에서는 추가 최적화가 필요하다.