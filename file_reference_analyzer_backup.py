#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
파일 참조 분석기
특정 폴더 내의 파일들이 서로 참조하는 관계를 분석하여 표시하는 GUI 프로그램
"""

import sys
import os
import re
import glob
from pathlib import Path
from PySide2.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, 
                               QHBoxLayout, QWidget, QPushButton, QLabel, 
                               QFileDialog, QTreeWidget, QTreeWidgetItem,
                               QTextEdit, QSplitter, QPlainTextEdit,
                               QMenu, QAction, QDialog, QScrollArea, QSizePolicy,
                               QLineEdit)
from PySide2.QtCore import Qt, QProcess, Signal, QTimer
from PySide2.QtGui import QColor, QFont, QTextCursor




class TerminalWidget(QPlainTextEdit):
    """간단한 명령 실행 터미널"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_command = ""
        self.init_ui()
        self.show_prompt()
    
    def init_ui(self):
        """UI 초기화"""
        self.setStyleSheet("""
            QPlainTextEdit {
                background-color: #1e1e1e;
                color: #ffffff;
                font-family: 'Monaco', 'Consolas', 'Courier New', monospace;
                font-size: 13px;
                border: 1px solid #444;
                selection-background-color: #444;
            }
        """)
        self.setReadOnly(False)
    
    def show_prompt(self):
        """프롬프트 표시"""
        import os
        current_dir = os.path.basename(os.getcwd())
        prompt = f"{current_dir} % "
        self.insertPlainText(prompt)
        self.prompt_pos = self.textCursor().position()
    
    def start_shell(self):
        """PTY 모드로 shell 시작"""
        if self.process:
            self.process.kill()
            self.process = None
            
        self.process = QProcess(self)
        
        # PTY 모드 설정 - 양방향 실시간 통신
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        
        # 시그널 연결
        self.process.readyRead.connect(self.read_shell_output)
        self.process.finished.connect(self.shell_finished)
        self.process.errorOccurred.connect(self.shell_error)
        
        # 환경 변수 설정
        import os
        env = QProcess.systemEnvironment()
        env.append("TERM=xterm-256color")
        env.append("COLUMNS=120")
        env.append("LINES=24")
        # 터미널 프롬프트 설정 개선
        env.append("PROMPT_EOL_MARK=")  # zsh EOL 마크 제거
        env.append("PS1=% ")  # bash 프롬프트
        env.append("PROMPT='% '")  # zsh 프롬프트
        # 터미널 동작 개선을 위한 설정
        env.append("DISABLE_AUTO_TITLE=true")  # OSC 시퀀스 비활성화
        env.append("FORCE_COLOR=1")  # 색상 강제 활성화
        env.append("CLICOLOR_FORCE=1")  # 색상 강제 활성화 (BSD)
        # 쉘 초기화 강제
        env.append("PS2=")  # 연속 프롬프트 제거
        self.process.setEnvironment(env)
        
        # 작업 디렉토리 설정
        current_dir = os.path.dirname(os.path.abspath(__file__))
        self.process.setWorkingDirectory(current_dir)
        
        # Shell 시작 (더 간단한 방식)
        shell = os.environ.get('SHELL', '/bin/bash')
        if 'zsh' in shell:
            # zsh의 경우 더 간단한 설정
            self.process.start(shell, ["-l", "-i"])  # login + interactive
        else:
            # bash의 경우
            self.process.start(shell, ["--login", "-i"])
        
        if not self.process.waitForStarted(3000):
            self.appendPlainText("Failed to start shell")
            return
            
        # 간단한 터미널 초기화
        QTimer.singleShot(100, lambda: self.process.write(b'\n'))  # 프롬프트 표시
    
    def keyPressEvent(self, event):
        """키 입력을 직접 shell로 전달"""
        if not self.process or self.process.state() != QProcess.Running:
            return
            
        key = event.key()
        modifiers = event.modifiers()
        text = event.text()
        
        # 특수 키 처리
        if key == Qt.Key_Return or key == Qt.Key_Enter:
            # 로컬에서 개행 (시각적 피드백)
            self.insertPlainText('\n')
            # 쉘로 전송
            self.process.write(b'\n')  # 단순 개행
        elif key == Qt.Key_Backspace:
            # 로컬에서 백스페이스 처리 (시각적 피드백)
            cursor = self.textCursor()
            if cursor.position() > 0:
                cursor.deletePreviousChar()
            # 쉘로 전송
            self.process.write(b'\x08')  # BS (백스페이스)
        elif key == Qt.Key_Delete:
            self.process.write(b'\x1b[3~')
        elif key == Qt.Key_Tab:
            self.process.write(b'\t')
        elif key == Qt.Key_Escape:
            self.process.write(b'\x1b')
        elif key == Qt.Key_Up:
            self.process.write(b'\x1b[A')
        elif key == Qt.Key_Down:
            self.process.write(b'\x1b[B')
        elif key == Qt.Key_Right:
            self.process.write(b'\x1b[C')
        elif key == Qt.Key_Left:
            self.process.write(b'\x1b[D')
        elif key == Qt.Key_Home:
            self.process.write(b'\x1b[H')
        elif key == Qt.Key_End:
            self.process.write(b'\x1b[F')
        elif key == Qt.Key_PageUp:
            self.process.write(b'\x1b[5~')
        elif key == Qt.Key_PageDown:
            self.process.write(b'\x1b[6~')
        
        # Ctrl 조합키
        elif modifiers & Qt.ControlModifier:
            if key == Qt.Key_C:
                self.process.write(b'\x03')  # SIGINT
            elif key == Qt.Key_D:
                self.process.write(b'\x04')  # EOF
            elif key == Qt.Key_Z:
                self.process.write(b'\x1a')  # SIGTSTP
            elif key == Qt.Key_L:
                self.process.write(b'\x0c')  # Clear screen
            elif key == Qt.Key_A:
                self.process.write(b'\x01')  # Home
            elif key == Qt.Key_E:
                self.process.write(b'\x05')  # End
            elif key == Qt.Key_K:
                self.process.write(b'\x0b')  # Kill to end
            elif key == Qt.Key_U:
                self.process.write(b'\x15')  # Kill to start
        
        # 일반 문자 입력
        elif text and len(text) == 1:
            char_code = ord(text)
            if 32 <= char_code <= 126:  # 출력 가능한 ASCII만
                # 로컬 에코: 입력한 글자를 화면에 표시
                self.insertPlainText(text)
                # 쉘로 전송
                self.process.write(text.encode('ascii', errors='ignore'))
            # 한글 등 비ASCII 문자는 무시
    
    def read_shell_output(self):
        """Shell 출력 읽기 및 ANSI 처리"""
        if not self.process:
            return
            
        data = self.process.readAll().data()
        if not data:
            return
            
        try:
            # UTF-8 디코딩
            text = data.decode('utf-8', errors='ignore')
            if text:
                # 기본적인 ANSI 처리만 수행
                import re
                # 가장 기본적인 ANSI 제거만
                cleaned = re.sub(r'\x1b\[[0-9;]*[mK]', '', text)
                # OSC 제거
                cleaned = re.sub(r'\x1b\][^\x07]*\x07', '', cleaned)
                if cleaned.strip():
                    self.insertPlainText(cleaned)
        except Exception as e:
            # 디코딩 실패 시 원시 데이터로 처리
            self.insertPlainText(f"[Decode Error: {str(e)}]\n")
            self.insertPlainText(data.decode('latin1', errors='ignore'))
    
    def process_ansi_output(self, text):
        """ANSI 이스케이프 시퀀스 기본 처리"""
        import re
        
        # OSC (Operating System Command) 시퀀스 제거 - ]7;file://... 같은 것들
        osc_escape = re.compile(r'\x1b\]([^\x07\x1b]*)(?:\x07|\x1b\\\\)')
        cleaned_text = osc_escape.sub('', text)
        
        # CSI (Control Sequence Introducer) 시퀀스 제거
        csi_escape = re.compile(r'\x1b\[[0-9;?]*[a-zA-Z]')
        cleaned_text = csi_escape.sub('', cleaned_text)
        
        # 제어 문자들 제거 (단, \t, \n, \r은 유지)
        control_chars = re.compile(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]')
        cleaned_text = control_chars.sub('', cleaned_text)
        
        # 프롬프트 정렬을 위한 캐리지 리턴 처리
        cleaned_text = re.sub(r'\r(?!\n)', '\n', cleaned_text)
        
        # 화면 지우기 코드
        clear_escape = re.compile(r'\x1b\[2J')
        if clear_escape.search(text):
            self.clear()
            cleaned_text = clear_escape.sub('', cleaned_text)
        
        # 텍스트 출력
        if cleaned_text:
            self.insertPlainText(cleaned_text)
            
        self.scroll_to_bottom()
    
    def scroll_to_bottom(self):
        """스크롤을 맨 아래로"""
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()
    
    def shell_finished(self, exit_code, exit_status):
        """Shell 종료 시 재시작"""
        self.appendPlainText(f"\n[Shell exited with code {exit_code}, status {exit_status}. Restarting...]")
        self.start_shell()
    
    def shell_error(self, error):
        """Shell 오류 처리"""
        self.appendPlainText(f"\nShell error: {error}")
        self.start_shell()
    
    def close_terminal(self):
        """터미널 정상 종료"""
        if self.process:
            # 정상 종료 시도
            self.process.write(b'exit\n')
            if not self.process.waitForFinished(2000):
                # 강제 종료
                self.process.terminate()
                if not self.process.waitForFinished(1000):
                    self.process.kill()
            self.process = None


class FileInfoDialog(QDialog):
    """파일 정보를 표시하는 다이얼로그"""
    def __init__(self, filename, file_path, exists, parent=None):
        super().__init__(parent)
        self.filename = filename
        self.file_path = file_path
        self.exists = exists
        self.init_ui()
    
    def init_ui(self):
        """UI 초기화"""
        self.setWindowTitle(f"파일 정보 - {self.filename}")
        self.setModal(True)
        self.resize(500, 300)
        
        # 메인 레이아웃
        layout = QVBoxLayout()
        
        # 파일명 표시
        filename_label = QLabel("파일명:")
        filename_label.setFont(QFont("", 10, QFont.Bold))
        layout.addWidget(filename_label)
        
        filename_value = QLabel(self.filename)
        filename_value.setFont(QFont("", 12))
        filename_value.setStyleSheet("padding: 5px; background-color: #f0f0f0; border: 1px solid #ccc;")
        layout.addWidget(filename_value)
        
        layout.addWidget(QLabel(""))  # 여백
        
        # 절대경로 표시
        path_label = QLabel("절대경로:")
        path_label.setFont(QFont("", 10, QFont.Bold))
        layout.addWidget(path_label)
        
        if self.file_path and self.exists:
            absolute_path = os.path.abspath(self.file_path)
        else:
            absolute_path = "파일이 존재하지 않습니다"
        
        path_value = QLabel(absolute_path)
        path_value.setFont(QFont("", 10))
        path_value.setStyleSheet("padding: 5px; background-color: #f0f0f0; border: 1px solid #ccc;")
        path_value.setWordWrap(True)  # 긴 경로 줄바꿈
        layout.addWidget(path_value)
        
        layout.addWidget(QLabel(""))  # 여백
        
        # 상태 표시
        status_label = QLabel("상태:")
        status_label.setFont(QFont("", 10, QFont.Bold))
        layout.addWidget(status_label)
        
        if self.exists:
            status_text = "✓ 파일이 존재합니다"
            status_color = "color: green;"
        else:
            status_text = "✗ 파일이 존재하지 않습니다"
            status_color = "color: red;"
        
        status_value = QLabel(status_text)
        status_value.setFont(QFont("", 10))
        status_value.setStyleSheet(f"padding: 5px; {status_color}")
        layout.addWidget(status_value)
        
        # 추가 정보 영역 (차후 확장용)
        layout.addWidget(QLabel(""))
        additional_label = QLabel("추가 정보:")
        additional_label.setFont(QFont("", 10, QFont.Bold))
        layout.addWidget(additional_label)
        
        additional_info = QLabel("(추가 정보는 차후 구현 예정)")
        additional_info.setStyleSheet("color: gray; padding: 10px;")
        layout.addWidget(additional_info)
        
        # 스트레치 추가 (위쪽으로 밀기)
        layout.addStretch()
        
        # 닫기 버튼
        close_button = QPushButton("닫기")
        close_button.clicked.connect(self.close)
        layout.addWidget(close_button)
        
        self.setLayout(layout)






class FileReferenceAnalyzer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.selected_files = []  # 분석할 파일들
        self.search_root = None   # 파일 검색 범위 (상위 폴더)
        self.all_files = {}       # 파일명 -> 경로 매핑
        self.current_file = ""    # 현재 에디터에 로드된 파일
        self.is_fullscreen = False # 전체화면 모드 여부
        self.init_ui()
        
    def init_ui(self):
        """UI 초기화"""
        self.setWindowTitle("파일 참조 분석기")
        self.setGeometry(100, 100, 800, 600)
        
        # 중앙 위젯 설정
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 메인 레이아웃
        main_layout = QVBoxLayout()
        
        # 파일 선택 섹션
        file_layout = QHBoxLayout()
        self.file_button = QPushButton("분석할 파일 선택")
        self.file_button.clicked.connect(self.select_files)
        self.file_button.setMinimumHeight(45)
        self.file_button.setMinimumWidth(220)
        
        self.file_label = QLabel("선택된 파일이 없습니다")
        
        file_layout.addWidget(self.file_button)
        file_layout.addWidget(self.file_label)
        file_layout.addStretch()
        
        # 검색 범위 사용자 지정 섹션
        search_layout = QHBoxLayout()
        self.search_button = QPushButton("검색 범위 사용자 지정")
        self.search_button.clicked.connect(self.select_search_root)
        self.search_button.setMinimumHeight(45)
        self.search_button.setMinimumWidth(220)
        
        self.search_label = QLabel("기본: 선택된 파일의 폴더 및 하위폴더")
        
        search_layout.addWidget(self.search_button)
        search_layout.addWidget(self.search_label)
        search_layout.addStretch()
        
        # 컨트롤 패널 (왼쪽 위) - 최소 크기로 고정
        controls_widget = QWidget()
        controls_layout = QVBoxLayout()
        controls_layout.addLayout(file_layout)
        controls_layout.addLayout(search_layout)
        controls_layout.setContentsMargins(5, 5, 5, 5)
        controls_layout.setSpacing(5)
        controls_widget.setLayout(controls_layout)
        controls_widget.setMaximumHeight(120)
        controls_widget.setMinimumHeight(120)
        controls_widget.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        
        # 파일 분석 결과 트리 (왼쪽 아래)
        self.result_tree = QTreeWidget()
        self.result_tree.setHeaderLabels(["파일명", "참조하는 파일들"])
        self.result_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.result_tree.customContextMenuRequested.connect(self.show_tree_context_menu)
        font = self.result_tree.font()
        font.setPointSize(font.pointSize() + 1)
        self.result_tree.setFont(font)
        
        # 에디터 프레임 및 제목 표시창
        editor_frame = QWidget()
        editor_frame_layout = QVBoxLayout()
        editor_frame_layout.setContentsMargins(0, 0, 0, 0)
        editor_frame_layout.setSpacing(0)
        
        # 제목 바 (파일명 + 전체화면 버튼)
        title_bar = QWidget()
        title_bar.setStyleSheet("background-color: #f0f0f0; border: 1px solid #ccc;")
        title_bar.setMaximumHeight(30)
        title_bar.setMinimumHeight(30)
        
        title_layout = QHBoxLayout()
        title_layout.setContentsMargins(5, 0, 5, 0)
        
        self.file_title_label = QLabel("파일이 선택되지 않음")
        self.file_title_label.setStyleSheet("font-weight: bold; color: #333;")
        
        self.fullscreen_button = QPushButton("⛶")
        self.fullscreen_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                font-size: 14px;
                padding: 5px;
            }
            QPushButton:hover {
                background-color: #ddd;
                border-radius: 3px;
            }
        """)
        self.fullscreen_button.setMaximumWidth(30)
        self.fullscreen_button.setMaximumHeight(25)
        self.fullscreen_button.clicked.connect(self.toggle_fullscreen)
        
        title_layout.addWidget(self.file_title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.fullscreen_button)
        title_bar.setLayout(title_layout)
        
        # 파일 에디터 (편집 가능)
        self.file_viewer = QPlainTextEdit()
        self.file_viewer.setReadOnly(False)  # 편집 가능하게 설정
        self.file_viewer.setPlainText("파일을 선택하고 우클릭하여 'Edit'를 선택하면 파일 내용이 표시됩니다.")
        # 에디터 스타일 설정
        self.file_viewer.setStyleSheet("""
            QPlainTextEdit {
                font-family: 'SF Mono', 'Monaco', 'Menlo', monospace;
                font-size: 13px;
                background-color: #ffffff;
                color: #000000;
                border: 1px solid #ccc;
                selection-background-color: #3399ff;
                line-height: 1.4;
            }
        """)
        
        editor_frame_layout.addWidget(title_bar)
        editor_frame_layout.addWidget(self.file_viewer)
        editor_frame.setLayout(editor_frame_layout)
        
        # 실제 터미널 (오른쪽 아래)
        self.terminal = TerminalWidget()
        # 터미널에 포커스 설정
        self.terminal.setFocus()
        
        # 4분할 레이아웃 구성
        # 메인 수평 스플리터 (좌우 분할)
        main_h_splitter = QSplitter(Qt.Horizontal)
        
        # 왼쪽 수직 스플리터 (상하 분할)
        left_v_splitter = QSplitter(Qt.Vertical)
        left_v_splitter.addWidget(controls_widget)
        left_v_splitter.addWidget(self.result_tree)
        
        # 오른쪽 수직 스플리터 (상하 분할)
        right_v_splitter = QSplitter(Qt.Vertical)
        right_v_splitter.addWidget(editor_frame)
        right_v_splitter.addWidget(self.terminal)
        
        # 메인 스플리터에 좌우 추가
        self.left_panel = left_v_splitter
        self.right_panel = right_v_splitter
        
        main_h_splitter.addWidget(self.left_panel)
        main_h_splitter.addWidget(self.right_panel)
        
        # 스플리터 비율 설정 (왼쪽 3/4, 오른쪽 1/4)
        main_h_splitter.setSizes([750, 250])  # 3:1 비율
        left_v_splitter.setSizes([120, 380])   # 왼쪽: 컨트롤(120) vs 트리(380)
        right_v_splitter.setSizes([400, 100])  # 오른쪽: 에디터(4/5) vs 터미널(1/5)
        
        # 메인 스플리터 저장
        self.main_splitter = main_h_splitter
        
        # 레이아웃 구성
        main_layout.addWidget(main_h_splitter)
        
        central_widget.setLayout(main_layout)
    
    def closeEvent(self, event):
        """창 닫기 이벤트 처리"""
        # 터미널 프로세스 즉시 종료
        try:
            if hasattr(self, 'terminal') and self.terminal:
                self.terminal.close_terminal()
        except:
            pass
        
        # 강제 종료로 지연 방지
        event.accept()
        QApplication.quit()
        
    def select_files(self):
        """분석할 파일들 선택 다이얼로그"""
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "분석할 파일들 선택", os.path.expanduser("~"),
            "모든 파일 (*);; Python (*.py);; Shell (*.sh *.bash);; YAML (*.yaml *.yml);; JSON (*.json);; 확장자 없음 (*.*)"
        )
        
        if file_paths:
            self.selected_files = file_paths
            if len(file_paths) == 1:
                self.file_label.setText(f"선택된 파일: {os.path.basename(file_paths[0])}")
            else:
                self.file_label.setText(f"선택된 파일: {len(file_paths)}개")
            
            # 자동으로 검색 범위를 선택된 파일들의 공통 디렉토리로 설정
            self.auto_set_search_root(file_paths)
            
            # 자동으로 분석 시작
            self.analyze_references()
            
    def auto_set_search_root(self, file_paths):
        """선택된 파일들을 기반으로 자동으로 검색 범위 설정"""
        if not file_paths:
            return
        
        # 모든 파일들의 공통 상위 디렉토리 찾기
        common_dir = os.path.dirname(file_paths[0])
        for file_path in file_paths[1:]:
            file_dir = os.path.dirname(file_path)
            common_dir = os.path.commonpath([common_dir, file_dir])
        
        self.search_root = common_dir
        self.search_label.setText(f"검색 범위: {common_dir}")
    
    def select_search_root(self):
        """검색 범위 사용자 지정 다이얼로그"""
        folder_path = QFileDialog.getExistingDirectory(
            self, "검색 범위 사용자 지정", self.search_root if self.search_root else os.path.expanduser("~")
        )
        
        if folder_path:
            self.search_root = folder_path
            self.search_label.setText(f"검색 범위 (사용자 지정): {folder_path}")
            
            # 검색 범위가 변경되면 자동으로 다시 분석
            if self.selected_files:
                self.analyze_references()
    
    def show_tree_context_menu(self, position):
        """트리 위젯 컨텍스트 메뉴 표시"""
        item = self.result_tree.itemAt(position)
        if item is None:
            return
        
        menu = QMenu()
        
        # Edit 액션 추가
        edit_action = QAction("Edit", menu)
        edit_action.triggered.connect(lambda: self.show_file_content(item))
        
        # Open in External Editor 액션 추가
        external_action = QAction("Open in External Editor", menu)
        external_action.triggered.connect(lambda: self.open_in_external_editor(item))
        
        menu.addAction(edit_action)
        menu.addAction(external_action)
        
        # 메뉴 표시
        menu.exec_(self.result_tree.mapToGlobal(position))
    
    def show_file_content(self, item):
        """파일 내용을 뷰어에 표시"""
        file_name = self.get_file_name_from_item(item)
        if not file_name:
            return
        
        # 파일 경로 찾기
        file_path = self.find_file_path(file_name)
        if not file_path or not os.path.exists(file_path):
            self.file_viewer.setPlainText(f"파일을 찾을 수 없습니다: {file_name}")
            return
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            self.file_viewer.setPlainText(content)
            self.current_file = file_name
            self.file_title_label.setText(f"{file_name}")
        except Exception as e:
            self.file_viewer.setPlainText(f"파일 읽기 오류: {str(e)}")
            self.current_file = ""
            self.file_title_label.setText("파일 로드 실패")
    
    def open_in_external_editor(self, item):
        """외부 에디터로 파일 열기"""
        file_name = self.get_file_name_from_item(item)
        if not file_name:
            return
        
        file_path = self.find_file_path(file_name)
        if not file_path or not os.path.exists(file_path):
            return
        
        try:
            import subprocess
            import platform
            
            system = platform.system()
            if system == "Darwin":  # macOS
                subprocess.run(["open", file_path])
            elif system == "Windows":
                subprocess.run(["notepad", file_path])
            else:  # Linux
                subprocess.run(["xdg-open", file_path])
                
            pass  # 성공 메시지 제거
        except Exception:
            pass  # 에러 메시지 제거
    
    def get_file_name_from_item(self, item):
        """트리 아이템에서 파일명 추출"""
        if item.parent() is None:
            # 최상위 아이템 (분석된 파일)
            return item.text(0)
        else:
            # 자식 아이템 (참조된 파일)
            ref_text = item.text(0)
            if ref_text.startswith("→ "):
                return ref_text[2:].replace(" (파일 없음)", "")
        return None
    
    def find_file_path(self, file_name):
        """파일명으로 실제 파일 경로 찾기"""
        # 선택된 파일들 중에서 먼저 찾기
        for selected_file in self.selected_files:
            if os.path.basename(selected_file) == file_name:
                return selected_file
        
        # all_files에서 찾기
        if file_name in self.all_files:
            file_paths = self.all_files[file_name]
            if isinstance(file_paths, list):
                return file_paths[0]
            else:
                return file_paths
        
        return None
    
    def toggle_fullscreen(self):
        """에디터 전체화면 모드 토글"""
        if self.is_fullscreen:
            # 전체화면 해제 - 왼쪽 패널 복원
            self.left_panel.show()
            self.main_splitter.setSizes([750, 250])  # 3:1 비율
            self.fullscreen_button.setText("⛶")  # 전체화면 아이콘
            self.is_fullscreen = False
        else:
            # 전체화면 모드 - 왼쪽 패널 숨김
            self.left_panel.hide()
            self.fullscreen_button.setText("⬜")  # 복원 아이콘
            self.is_fullscreen = True
            
    def analyze_references(self):
        """파일 참조 관계 분석"""
        if not self.selected_files or not self.search_root:
            return
            
        self.result_tree.clear()
        
        # 1단계: 검색 범위의 모든 파일 수집 및 매핑 생성
        self.build_file_mapping()
        
        # 2단계: 선택된 파일들만 분석
        for file_path in self.selected_files:
            self.analyze_single_file(file_path)
            
        self.result_tree.expandAll()
    
    def analyze_single_file(self, file_path):
        """단일 파일 분석하여 트리에 추가"""
        file_name = os.path.basename(file_path)
        references = self.find_references(file_path)
        
        # 트리 아이템 생성
        item = QTreeWidgetItem([file_name, ""])
        
        if references:
            for ref in references:
                if isinstance(ref, tuple):
                    status, ref_path = ref
                    if status == '존재':
                        child_item = QTreeWidgetItem([f"→ {ref_path}", ""])
                        # 일반 색상 (기본)
                    else:  # '없음'
                        child_item = QTreeWidgetItem([f"→ {ref_path} (파일 없음)", ""])
                        # 회색 색상 설정
                        child_item.setForeground(0, QColor(128, 128, 128))
                else:
                    # 기존 형태 호환
                    child_item = QTreeWidgetItem([f"→ {ref}", ""])
                
                item.addChild(child_item)
        else:
            child_item = QTreeWidgetItem(["참조 없음", ""])
            item.addChild(child_item)
            
        self.result_tree.addTopLevelItem(item)
    
    
    
    def build_file_mapping(self):
        """검색 범위의 모든 파일을 수집하고 파일명 -> 경로 매핑 생성"""
        self.all_files = {}
        
        # 지원하는 파일 확장자들
        file_patterns = ['*.py', '*.sh', '*.bash', '*.yaml', '*.yml', '*.json', '*.cfg', '*.conf', '*.ini', '*.log']
        
        # 확장자별 파일 수집
        for pattern in file_patterns:
            all_files = glob.glob(os.path.join(self.search_root, '**', pattern), recursive=True)
            # 숨김 파일/폴더 제외
            filtered_files = [f for f in all_files if not any(part.startswith('.') for part in f.split(os.sep))]
            for file_path in filtered_files:
                filename = os.path.basename(file_path)
                # 같은 파일명이 여러 개 있으면 리스트로 저장
                if filename in self.all_files:
                    if isinstance(self.all_files[filename], list):
                        self.all_files[filename].append(file_path)
                    else:
                        self.all_files[filename] = [self.all_files[filename], file_path]
                else:
                    self.all_files[filename] = file_path
        
        # 확장자 없는 파일들도 추가
        for root, dirs, files in os.walk(self.search_root):
            # 숨김 폴더 제외
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            
            for file in files:
                # 숨김 파일 제외
                if file.startswith('.'):
                    continue
                    
                if '.' not in file:  # 확장자 없는 파일
                    file_path = os.path.join(root, file)
                    try:
                        # 텍스트 파일인지 확인
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            f.read(100)
                        
                        if file in self.all_files:
                            if isinstance(self.all_files[file], list):
                                self.all_files[file].append(file_path)
                            else:
                                self.all_files[file] = [self.all_files[file], file_path]
                        else:
                            self.all_files[file] = file_path
                    except:
                        pass
        
    def find_references(self, file_path):
        """파일에서 다른 파일 참조를 역방향 검색으로 찾음"""
        references = set()
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            # 파일명 기반 역방향 검색
            references.update(self.reverse_search_references(content, file_path))
                
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
            
        return list(references)
    
    def reverse_search_references(self, content, current_file_path):
        """파일명 기반 역방향 검색으로 참조 찾기"""
        references = set()
        current_filename = os.path.basename(current_file_path)
        
        # 1. 실제 존재하는 파일들에 대한 검색
        for filename, file_paths in self.all_files.items():
            # 자기 자신은 제외
            if filename == current_filename:
                continue
            
            # 파일명이 내용에 포함되는지 확인
            if filename in content:
                # 컨텍스트 분석으로 실제 참조인지 확인
                if self.is_valid_reference(content, filename):
                    # 여러 경로가 있는 경우 가장 적절한 것 선택
                    if isinstance(file_paths, list):
                        best_path = self.choose_best_path(file_paths, current_file_path)
                        rel_path = os.path.relpath(best_path, self.search_root)
                    else:
                        rel_path = os.path.relpath(file_paths, self.search_root)
                    
                    references.add(('존재', rel_path))
        
        # 2. 존재하지 않는 파일들에 대한 검색
        missing_references = self.find_missing_file_references(content)
        for missing_ref in missing_references:
            references.add(('없음', missing_ref))
        
        return references
    
    def find_missing_file_references(self, content):
        """존재하지 않지만 참조되는 파일들 찾기"""
        import re
        missing_refs = set()
        
        # 파일명 패턴들 (확장자 포함)
        file_patterns = [
            r'([a-zA-Z_][a-zA-Z0-9_]*\.py)',
            r'([a-zA-Z_][a-zA-Z0-9_]*\.sh)',
            r'([a-zA-Z_][a-zA-Z0-9_]*\.bash)',
            r'([a-zA-Z_][a-zA-Z0-9_]*\.yaml)',
            r'([a-zA-Z_][a-zA-Z0-9_]*\.yml)',
            r'([a-zA-Z_][a-zA-Z0-9_]*\.json)',
            r'([a-zA-Z_][a-zA-Z0-9_]*\.cfg)',
            r'([a-zA-Z_][a-zA-Z0-9_]*\.conf)',
            r'([a-zA-Z_][a-zA-Z0-9_]*\.ini)',
            r'([a-zA-Z_][a-zA-Z0-9_]*\.log)',
        ]
        
        for pattern in file_patterns:
            matches = re.findall(pattern, content)
            for match in matches:
                # 실제 존재하는 파일인지 확인
                if match not in self.all_files:
                    # 컨텍스트 검증
                    if self.is_valid_reference(content, match):
                        missing_refs.add(match)
        
        return missing_refs
    
    def is_valid_reference(self, content, filename):
        """파일명이 실제 파일 참조인지 컨텍스트로 판단"""
        import re
        
        # 주석 내의 파일명은 제외할 수도 있지만, 일단 포함
        # 파일명 주변의 컨텍스트를 확인
        
        # 확실한 참조 패턴들
        certain_patterns = [
            rf'import.*{re.escape(filename)}',  # import 구문
            rf'from.*{re.escape(filename)}',    # from import 구문
            rf'source.*{re.escape(filename)}',  # bash source
            rf'\..*{re.escape(filename)}',      # ./filename
            rf'python.*{re.escape(filename)}',  # python filename
            rf'bash.*{re.escape(filename)}',    # bash filename
            rf'=.*{re.escape(filename)}',       # 변수 할당
            rf':\s*{re.escape(filename)}',      # YAML 값
            rf'"{re.escape(filename)}"',        # 따옴표로 둘러싸임
            rf"'{re.escape(filename)}'",        # 작은따옴표로 둘러싸임
        ]
        
        for pattern in certain_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                return True
        
        # 추가 휴리스틱: 파일명이 단독으로 나타나고 주변에 코드 관련 키워드가 있는지
        for match in re.finditer(re.escape(filename), content):
            start, end = match.span()
            # 앞뒤 50자 컨텍스트 확인
            context = content[max(0, start-50):end+50]
            
            # 코드 관련 키워드들
            code_keywords = ['import', 'source', 'python', 'bash', 'sh', 'exec', 'run', 
                           'load', 'read', 'open', 'file', 'path', 'config', '=', ':', 
                           '"', "'", '/', '\\', '$', '{', '}']
            
            if any(keyword in context.lower() for keyword in code_keywords):
                return True
        
        return False
    
    def choose_best_path(self, file_paths, current_file_path):
        """같은 파일명의 여러 경로 중 가장 적절한 것 선택"""
        current_dir = os.path.dirname(current_file_path)
        
        # 1. 같은 디렉토리에 있는 파일 우선
        for path in file_paths:
            if os.path.dirname(path) == current_dir:
                return path
        
        # 2. 가장 가까운 상위/하위 디렉토리의 파일
        min_distance = float('inf')
        best_path = file_paths[0]
        
        for path in file_paths:
            try:
                rel_path = os.path.relpath(path, current_dir)
                distance = len(rel_path.split(os.sep))
                if distance < min_distance:
                    min_distance = distance
                    best_path = path
            except ValueError:
                continue
        
        return best_path
    


def main():
    app = QApplication(sys.argv)
    
    analyzer = FileReferenceAnalyzer()
    analyzer.show()
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()