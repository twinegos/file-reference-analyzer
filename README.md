# File Reference Analyzer

파일 간 참조 관계를 시각적으로 분석하는 GUI 도구입니다.

## 기능

- **파일 참조 분석**: Python, Shell Script, YAML, JSON 등 다양한 파일 타입의 참조 관계 분석
- **트리 뷰**: 계층적 구조로 참조 관계 표시
- **그래프 뷰**: 노드와 엣지로 시각화된 참조 관계 표시
- **인터랙티브 UI**: 
  - 마우스 휠을 이용한 확대/축소
  - 마우스 드래그를 이용한 화면 이동
  - 노드 드래그 및 컨텍스트 메뉴
- **누락 파일 감지**: 존재하지 않는 참조 파일을 회색으로 표시

## 요구사항

- Python 3.6+
- PySide2

## 설치

```bash
pip install PySide2
```

## 사용법

```bash
python file_reference_analyzer.py
```

1. "파일 선택" 버튼을 클릭하여 분석할 파일들을 선택합니다
2. "파일 검색 범위 설정" 버튼을 클릭하여 참조 파일을 찾을 범위를 설정합니다
3. "분석 시작" 버튼을 클릭하여 분석을 실행합니다
4. 트리 뷰 또는 그래프 뷰 탭에서 결과를 확인합니다

## 지원 파일 타입

- Python (.py)
- Shell Script (.sh, .bash)
- YAML (.yaml, .yml)
- JSON (.json)
- JavaScript (.js)
- 기타 텍스트 파일

## 라이선스

MIT License