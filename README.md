# GDDC: Graph-driven Dynamic Chunking

계층적 규범 문서(normative document)에서 지식 그래프를 추출하고, 그래프를 이용해 필요한 원문을 찾아 동적으로 Chunk를 구성하는 프로젝트입니다.

한국어 문서의 Triple 추출을 실험한 [Korean-GraphRAG](https://github.com/hahahhe/Korean-GraphRAG)의 후속 프로젝트입니다.

## 설계 원칙

- SourceUnit은 사전에 정의하지만 Chunk는 사전에 확정하지 않는다.
- LLM은 지식을 추출하지만 원문 위치는 프로그램이 관리한다.
- Knowledge Graph는 원문을 대체하는 것이 아니라 필요한 원문을 찾고 재구성하는 데 활용한다.

## 이전 프로젝트와의 차이

| | Korean-GraphRAG | GDDC |
|---|---|---|
| 목적 | 프롬프트·모델별 Triple 추출 비교 | 출처가 연결된 그래프 기반 Dynamic Chunking |
| 근거 표시 | `evidence` 원문 인용 | `source_ids` 조항 참조 |
| 실험 로그 | `document` + `graph.relations` | `documents[].graph.triples` |

로그 형식이 달라 Korean-GraphRAG의 실험 로그는 이 레포의 대시보드에서 열 수 없습니다.

## 진행 상황

현재 문서 파싱, Triple 추출, 구조적 검증, 실험 분석 대시보드까지 구현되어 있습니다. 정규화, 그래프 검색, Dynamic Chunking, 답변 생성은 예정 단계입니다. 전체 계획은 [Roadmap](Documents/Roadmap.md)에 있습니다.

## 실험 결과

2026.4.9. 개정 지침 전문을 LLM 호출 1회로 추출한 결과입니다. 구조적 검증 기준이며 의미적 정확성을 뜻하지 않습니다.

| 실험 | 모델 | Triple | Entity | 고유 Predicate | Source Coverage | LLM 시간 |
|---|---|---:|---:|---:|---:|---:|
| E1 | Qwen3.5 9B (Q4_K_M) | 86 | 98 | 82 | 95.3% (41/43) | 178.8초 |
| E1_2 | GPT-5.4 | 162 | 192 | 79 | 100% (43/43) | 63.9초 |

상세 분석: [Experiments](Documents/Experiments.md)

## 설치

```powershell
pip install -r requirements.txt
```

추출에는 로컬 [Ollama](https://ollama.com) 서버와 `qwen3.5:9b-q4_K_M` 모델이 필요합니다. 모델 비교에는 추가로 `pip install openai`와 `OPENAI_API_KEY` 환경 변수가 필요합니다. 대시보드는 LLM 없이 실행됩니다.

## 실행

모든 명령은 레포 루트에서 실행합니다.

```powershell
# 문서 파싱 및 SourceUnit 생성
python -m src.pipeline

# Triple 추출 (--revision 24 | 26 | all)
python -m src.extraction_pipeline --revision 26

# E1과 같은 프롬프트·스키마로 GPT-5.4 실행 (유료 API)
python -m src.model_comparison --baseline experiments/E1/experiment.json

# 실험 분석 대시보드
streamlit run evaluation/dashboard.py --server.address 127.0.0.1

# 대시보드 없이 JSON으로 비교
python -m evaluation experiments/E1/experiment.json experiments/E1_2/experiment.json

# 테스트
python -m unittest discover -s tests
```

대시보드의 화면 구성과 지표 정의는 [Analyzer README](evaluation/Analyzer_README.md)를 참고하세요.

## 구조

```text
├── data/
│   ├── raw/          # 지침 원문 (2024.9.6. / 2026.4.9. 개정)
│   └── processed/    # SourceUnit, 매핑, 주석 원문
├── src/              # 파싱, 추출, 검증 파이프라인
├── prompts/          # 추출 프롬프트
├── evaluation/       # 실험 분석 모듈 및 Streamlit 대시보드
├── experiments/      # 실험 로그
├── tests/
└── Documents/        # 로드맵, 실험 기록, 클래스 다이어그램
```
