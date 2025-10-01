# File Reference Analyzer - 개발 진행 상황

## 프로젝트 개요
파일 참조 분석 및 노드 그래프 편집 도구

## 최근 구현 내용

### 1. 노드 그래프 UI 구현
- **탭 기반 UI**: 기존 기능을 탭으로 분리, 노드 그래프 편집 탭 추가
- **노드 시스템**:
  - 드래그 가능한 파일 노드 (FileNode)
  - 편집 가능한 텍스트 필드 (제목, 링크)
  - 클릭으로 텍스트 편집 모드 진입
  - 엔터 키로 편집 종료
  - 제목 30자 제한

### 2. 화살표 연결 시스템
- **화살표 생성**:
  - 노드 우클릭 → "Import", "Reference", "Evaluation" 선택
  - 목표 노드 클릭하여 화살표 생성
  - 화살표 중간에 라벨 표시 (반투명 흰 배경)
  - 화살표가 노드 경계에서 시작/종료 (교차점 계산)

- **화살표 업데이트**:
  - 노드 이동 시 자동으로 화살표 위치 업데이트
  - 화살표 헤드 크기 10px
  - Z-order 관리로 화살표가 노드 뒤에 가려지지 않도록 처리

### 3. 뷰 컨트롤
- **확대/축소**:
  - 터치패드: Ctrl + 스크롤로 확대/축소
  - 마우스 휠: Ctrl + 휠로 확대/축소

- **패닝**:
  - 터치패드: 두 손가락 스와이프
  - 마우스: 가운데 버튼 또는 Alt + 왼쪽 버튼 드래그

- **동적 씬 확장**:
  - 화면 경계 근처로 이동 시 자동으로 씬 크기 확장
  - 무제한 캔버스 지원

- **F 키 포커싱**:
  - 노드 선택 후 F 키 누르면 화면 중앙에 50% 크기로 포커싱
  - 텍스트 편집 중에는 'f' 입력, 편집 중이 아닐 때 포커싱 동작

### 4. 텍스트 편집 개선
- **EditableTextItem 클래스**:
  - 클릭으로 편집 모드 진입
  - 엔터 키로 편집 종료 (줄바꿈 방지)
  - 빈 텍스트 자동 복원 ("새 노드", "링크 없음")
  - 백스페이스로 모든 텍스트 삭제 시에도 커서 유지
  - 30자 제한 (제목 필드)

- **포커스 관리**:
  - 편집 중/비편집 중 상태 추적 (`is_editing` 플래그)
  - 엔터 키로 종료 시 view에 포커스 이동
  - 마우스 클릭 후 view에 포커스 이동 (F 키 포커싱 활성화)

### 5. 텍스트 크기 조정
- **화면 축소/확대에 따른 텍스트 크기 변경**:
  - `ItemIgnoresTransformations` 플래그 제거
  - 텍스트가 노드 내부에서 줄바꿈 (180px 너비)
  - 확대/축소 시 텍스트도 함께 변경

### 6. 파일 저장/불러오기 시스템
- **파일 형식**: `.ngraph` (JSON 기반)
  - 사람이 읽을 수 있는 JSON 구조
  - UTF-8 인코딩, 들여쓰기 2칸

- **저장 내용**:
  ```json
  {
    "nodes": [
      {
        "id": "node_0",
        "x": 100.0,
        "y": 200.0,
        "name": "노드 제목",
        "link": "링크 텍스트"
      }
    ],
    "arrows": [
      {
        "start": "node_0",
        "end": "node_1",
        "label": "import"
      }
    ]
  }
  ```

- **메뉴 통합**:
  - File → Open (Ctrl+O): 노드 그래프 불러오기
  - File → Save (Ctrl+S): 현재 노드 그래프 저장
  - File → Save As (Ctrl+Shift+S): 다른 이름으로 저장
  - 현재 탭에 따라 자동으로 노드 그래프 또는 텍스트 파일 저장

### 7. UI/UX 개선
- **컨텍스트 메뉴**:
  - 빈 공간 우클릭: "Add File" (노드 추가)
  - 노드 우클릭: "Import", "Reference", "Evaluation" (화살표 생성)

- **커서 변경 제거**:
  - 화살표 생성 시 십자 커서 사용하지 않음 (기본 커서 유지)
  - Escape 키로 화살표 생성 모드 취소

- **시각적 피드백**:
  - 노드 선택 시 파란색 테두리
  - 임시 점선으로 화살표 생성 과정 표시

## 기술 스택
- **UI Framework**: PySide2 (Qt for Python)
- **그래픽스**: QGraphicsView, QGraphicsScene, QGraphicsItem
- **데이터 저장**: JSON

## 주요 클래스

### FileViewerWidget (QWidget)
파일 내용 및 주석 표시
- 편집 가능한 에디터 (QTextEdit)
- `# [NOTE]` 형식으로 주석 작성
- 저장 버튼: 주석 추출 및 분리 저장
- 원본 새로고침: MD5 해시 비교 후 병합

### Arrow (QGraphicsPathItem)
화살표 그래픽 아이템
- 두 노드 연결
- 라벨 표시 (반투명 배경)
- 노드 경계 교차점 계산
- 동적 위치 업데이트
- 선택 가능 (ItemIsSelectable)

### EditableTextItem (QGraphicsTextItem)
편집 가능한 텍스트
- 클릭으로 편집 모드 진입 및 전체 선택
- 엔터로 편집 종료
- 빈 텍스트 자동 복원
- 30자 제한 (선택적)
- 포커스 해제 시 선택 해제

### FileNode (QGraphicsItem)
드래그 가능한 노드
- 이름 텍스트 (EditableTextItem)
- 링크 텍스트 (EditableTextItem)
- 연결된 화살표 관리
- 이동 시 화살표 자동 업데이트
- 파일 연결 정보 (connected_file, cached_content, original_hash, file_annotations)

### NodeGraphicsView (QGraphicsView)
노드 그래프 뷰
- 확대/축소, 패닝
- 동적 씬 확장
- 러버밴드 드래그 선택
- 컨텍스트 메뉴 (Add File, Connect File, Import/Reference/Evaluation)
- 화살표 생성 모드 관리
- F 키 다중 노드 포커싱
- Delete/Backspace 키 삭제
- 저장/불러오기 (`save_to_file`, `load_from_file`)
- 메인 윈도우 찾기 (`get_main_window`)

### FileReferenceAnalyzer (QMainWindow)
메인 윈도우
- 탭 기반 UI (노드 그래프, 파일 참조 분석)
- 노드 그래프 탭: 좌우 스플리터 (그래프 + 파일 뷰어)
- 파일 메뉴 (Open, Save, Save As, New File)
- 파일 뷰어 열기 (`open_file_viewer`)
- 현재 탭에 따른 저장/불러오기 분기

## 해결된 이슈

1. **F 키 포커싱 미작동**:
   - 원인: EditableTextItem이 포커스를 계속 유지
   - 해결: 마우스 클릭 후 view에 포커스 이동, `is_editing` 플래그로 편집 중 체크

2. **화살표 잔상 (ghosting)**:
   - 원인: `boundingRect()`가 화살표 헤드를 포함하지 않음
   - 해결: `boundingRect()`에 margin 추가, `prepareGeometryChange()` 호출

3. **화살표가 노드 뒤에 가려짐**:
   - 원인: Z-order 문제
   - 해결: 화살표가 노드 경계에서 시작/종료하도록 교차점 계산

4. **텍스트가 노드를 뚫고 나감 (축소 시)**:
   - 원인: `ItemIgnoresTransformations`로 텍스트 크기 고정
   - 해결: 플래그 제거, `setTextWidth(180)`으로 줄바꿈 설정

5. **엔터 후 마우스 이동 시 재편집**:
   - 원인: TextEditorInteraction이 항상 활성화
   - 해결: 엔터 키로 편집 종료 시 view에 포커스 이동

6. **텍스트 클릭 시 전체 선택 안됨**:
   - 원인: `super().focusInEvent()` 호출 후 Qt가 기본 동작으로 선택 해제
   - 해결: `mousePressEvent`에서 포커스 여부 확인 후 새로 포커스 얻을 때만 전체 선택

7. **파일 뷰어 segmentation fault**:
   - 원인: 레이아웃 삭제 시 메모리 문제
   - 해결: `deleteLater()` 제거, 레이아웃 재사용

8. **스플리터 크기 조절 안됨**:
   - 원인: QSplitter를 QHBoxLayout에 추가
   - 해결: QSplitter를 직접 탭 위젯으로 반환, 핸들 크기 5px 설정

### 8. 노드 및 화살표 삭제 기능
- **Delete/Backspace 키**: 선택된 노드 또는 화살표 삭제
- **노드 삭제 시**: 연결된 모든 화살표도 자동 삭제
- **화살표 선택**: 화살표 클릭으로 선택 가능 (`ItemIsSelectable`)

### 9. 다중 선택 및 포커싱
- **러버밴드 선택**: 마우스 드래그로 여러 노드 선택
- **다중 노드 포커싱**: F 키로 선택된 모든 노드를 화면에 맞춤 (80% 크기)

### 10. 텍스트 선택 개선
- **클릭 시 전체 선택**: 텍스트 필드 클릭 시 전체 하이라이트
- **편집 중**: 이미 편집 중이면 일반 커서 이동 가능
- **포커스 해제**: 다른 곳 클릭 시 하이라이트 자동 해제

### 11. 파일 연결 시스템 (Connect File)
- **컨텍스트 메뉴**: 노드 우클릭 → "Connect File" 메뉴 추가
- **파일 선택**: 다이얼로그로 파일 선택 및 연결
- **자동 정보 입력**: 노드 이름을 파일명으로, 링크를 파일 경로로 자동 설정
- **파일 해시**: MD5 해시로 원본 변경 감지

### 12. 파일 뷰어 및 주석 시스템
- **UI 구조**: 노드 그래프 탭이 좌우 분할 (좌: 그래프, 우: 파일 뷰어)
- **스플리터**: 크기 조절 가능한 수평 스플리터 (60:40 비율)
- **편집 가능한 에디터**: QTextEdit으로 파일 내용 표시 및 편집
- **주석 형식**: `# [NOTE] 주석내용` 형식으로 라인 끝에 추가
- **저장 기능**: 주석과 원본 내용 분리하여 저장
- **원본 새로고침**: 원본 파일 변경 시 주석 유지하면서 내용 업데이트

### 13. 파일 주석 데이터 저장
- **JSON 구조 확장**:
  ```json
  {
    "nodes": [...],
    "arrows": [...],
    "file_annotations": {
      "node_0": {
        "original_path": "/path/to/file.py",
        "original_hash": "md5_hash",
        "cached_content": "파일 내용",
        "annotations": {
          "5": "라인 5 주석",
          "12": "라인 12 주석"
        }
      }
    }
  }
  ```
- **불러오기**: 파일 연결 정보 및 주석 복원

## 다음 단계 (예정)
- 파일 뷰어 UI 개선 (라인 번호 표시)
- Diff 기반 스마트 주석 병합
- Undo/Redo 기능
- 노드 스타일 커스터마이징
- 미니맵 표시
- 검색 기능
- 탭 닫기 기능

## 파일 구조
```
file-reference-analyzer/
├── file_reference_analyzer.py  # 메인 애플리케이션
├── claude.md                   # 개발 진행 상황 (이 파일)
└── *.ngraph                    # 노드 그래프 저장 파일
```

## 실행 방법
```bash
python3 file_reference_analyzer.py
```

## 단축키
- `Ctrl+O`: 파일 열기
- `Ctrl+S`: 저장
- `Ctrl+Shift+S`: 다른 이름으로 저장
- `F`: 선택된 노드 포커싱
- `Esc`: 화살표 생성 모드 취소
- `Enter`: 텍스트 편집 종료
- `Ctrl+Scroll` 또는 `Ctrl+Wheel`: 확대/축소
- `두 손가락 스와이프` 또는 `중간 버튼 드래그`: 패닝

## 버전 정보
- 개발 시작: 2025-10-01
- 마지막 업데이트: 2025-10-01
- 현재 버전: 0.1.0 (개발 중)
