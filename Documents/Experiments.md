# E1_Full_Document_Joint_Extraction

추출된 Triple: 86개 (구조적 검증 실패 0개)
Source Coverage 95.25% (41/43 SourceUnits)
고유 Entity: 98개
고유 Predicate: 82개

모델	Qwen3.5 9B Q4_K_M
Context Window	32,768
최대 출력 토큰	16,384
Temperature	0
Thinking	False
LLM 호출 횟수	1회
Input Tokens	6,149
Output Tokens	7,054
전체 사용 Token	13,203
LLM 처리 시간	178.84초
종료 상태	stop — 정상 종료
중복 Triple (출처 포함 기준)	0개

Context Window 사용량
입력: 6149
출력: 7054
잔여: 19565

- 별표1, 별표2 : SourceUnit 추출되지 않음 - 목록, 표 형식이라 그런 듯

## 문제점
1. Predicate가 지나치게 많은 정보를 포함
    - Triple 86개 중 82개가 고유한 Predicate
    - Predicate 평균 길이 53자, 최대 길이 119자
    ex) 
        {
            "subject": "공공기관",
            "predicate": "산업안전보건법에 따라 위험성평가를 실시하고 위험요인을 발굴하여 필요한 조치를 하여야 함",
            "object": "위험성평가 및 조치"
        }
                |
                |
                v
        {
            "subject": "공공기관",
            "predicate": "실시하여야 함",
            "object": "위험성평가"
        }
        {
            "subject": "공공기관",
            "predicate": "발굴하여야 함",
            "object": "위험요인"
        }
        {
            "subject": "공공기관",
            "predicate": "하여야 함",
            "object": "필요한 조치"
        }


# E1_2_Model_Comparison

추출된 Triple: 162개 (+88%)
Source Coverage: 100% (+4.6%)
Predicate 평균 길이: 8.2자 (-84.5%)
LLM 처리 시간: 63초 (-64%)

평가 항목	E1 (Qwen3.5 9B)	E1-2 (GPT-5.4)
Triple	86	162
Entity	98	192
고유 Predicate	82	79
고유 Predicate 비율	95.35%	48.77%
구조적 검증 실패	0	0
본문 Coverage	100%	100%
부칙 Coverage	100%	100%
별표 Coverage	0%	100%
Input Tokens	6,149	6,910
Output Tokens	7,054	7,953
전체 Tokens	13,203	14,863
처리 시간	178.84초	63.85초
종료 상태	stop	stop


## 변화
1. Predicate를 간결하게 생성
    - 평균 53자 -> 평균 8.2자로 84.5% 감소
    - 하지만 간결화된 세부 정보를 Object에 포함
        매년 12월 말까지 다음 연도 안전경영책임계획
        주무기관의 장과의 협의를 거친 안전경영책임계획
        이사회의 승인(이사회가 없는 공공기관은 제외)을 거친 안전경영책임계획
        
    
