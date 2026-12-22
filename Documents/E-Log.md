# Experiment.json 평가 지표


## 설정 및 성능

지표	            설명
Model	            사용한 LLM
Document Hash	    원본 문서 동일 여부
Prompt Hash	        프롬프트 동일 여부
Schema Hash	        출력 스키마 동일 여부
Temperature	        추론 설정
Context Window	    최대 Context 크기
Max Output Tokens	최대 출력 토큰
Thinking	        추론 활성화 여부
LLM Calls	        모델 호출 횟수
Input Tokens	    입력 토큰 수
Output Tokens	    출력 토큰 수
Execution Time	    전체 실행 시간
LLM Time	LLM     처리 시간
Tokens per Triple	출력 토큰 / 유효 Triple 수
Time per Triple	LLM 처리 시간 / 유효 Triple 수
Finish Reason	    정상 종료 또는 출력 잘림 여부


## KG Extraction Statistics

지표	                설명
Raw Triples	            최초 추출된 Triple 수
Valid Triples	        구조적 검증을 통과한 Triple 수
Invalid Triples	        검증에 실패한 Triple 수
Duplicate Triples	    동일 관계 및 출처의 중복
Unique SPO	            출처를 제외한 고유 S/P/O 조합 수
Unique Entities	        고유 Entity 수
Unique Subjects	        고유 Subject 수
Unique Objects	        고유 Object 수
Unique Predicates	    고유 Predicate 수
Validation Pass Rate	구조적 검증 통과율
Predicate Uniqueness	전체 Triple 대비 고유 Predicate 비율 (Unique Predicates / Valid Triples)


## Triple Structure Analysis

지표 (Subject, Predicate, Object)
평균 길이
중앙값
최소·최대 길이
표준편차
90th Percentile
길이별 분포
임계 길이 초과 비율
등장 빈도


## Source Coverage Analysis

지표	                    설명
Total SourceUnits	        전체 SourceUnit 수
Covered SourceUnits	        하나 이상의 Triple과 연결된 SourceUnit 수
Uncovered SourceUnits	    Triple이 없는 SourceUnit 수
Source Coverage	전체        SourceUnit 대비 연결 비율
Section Coverage	        본문·부칙·별표별 Coverage
Triples per Source	        SourceUnit별 Triple 수
Entities per Source	        SourceUnit별 고유 Entity 수
Predicates per Source	    SourceUnit별 고유 Predicate 수
Multi-source Triples	    여러 SourceUnit을 참조하는 Triple 수
Invalid Source References	존재하지 않는 Source ID 참조 수


## Graph Topology Analysis

지표                    분석 목적
Node Count	            전체 개체 수
Edge Count	            전체 고유 관계 수
Graph Density	        그래프의 연결 밀도
Average Degree	        개체당 평균 연결 수
In-degree	            개체로 들어오는 관계 수
Out-degree	            개체에서 나가는 관계 수
Connected Components	독립적으로 분리된 연결 그룹 수
Largest Component Size	최대 연결 그룹 크기
Largest Component Ratio	최대 연결 그룹이 차지하는 비율
Leaf Node Ratio	        연결된 이웃이 하나뿐인 Node 비율
Self Loops	            자기 자신을 연결하는 관계 수