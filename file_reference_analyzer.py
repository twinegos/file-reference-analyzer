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
                               QLineEdit, QMenuBar, QTabWidget)
from PySide2.QtCore import Qt, QProcess, Signal, QTimer, QRectF, QPointF
from PySide2.QtGui import QColor, QFont, QTextCursor, QPainter, QPen, QBrush
from PySide2.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsTextItem, QGraphicsRectItem, QGraphicsLineItem, QGraphicsPathItem, QPlainTextEdit, QSplitter, QTextBrowser
from PySide2.QtGui import QPainterPath, QTextCharFormat, QColor as QColor2, QFont as QFont2, QSyntaxHighlighter


class AnnotationHighlighter(QSyntaxHighlighter):
    """주석을 하이라이트하는 Syntax Highlighter"""
    def __init__(self, parent=None, original_lines=None):
        super().__init__(parent)
        self.original_lines = original_lines or []

        # 새로 추가한 주석 포맷 설정 (밝은 녹색)
        self.new_annotation_format = QTextCharFormat()
        self.new_annotation_format.setForeground(QColor(0, 180, 0))  # 밝은 녹색
        self.new_annotation_format.setFontWeight(QFont.Bold)

        # 원본 주석 포맷 설정 (흐린 회색)
        self.original_comment_format = QTextCharFormat()
        self.original_comment_format.setForeground(QColor(100, 100, 100))  # 흐린 회색
        self.original_comment_format.setFontItalic(True)

        # 수정된 내용 포맷 설정 (빨간색)
        self.modified_format = QTextCharFormat()
        self.modified_format.setForeground(QColor(200, 0, 0))  # 빨간색
        self.modified_format.setFontWeight(QFont.Bold)

    def update_original_lines(self, lines):
        """원본 라인 업데이트"""
        self.original_lines = lines
        self.rehighlight()

    def normalize_whitespace(self, text):
        """텍스트 정규화 - 연속된 공백을 하나로, 양끝 공백 제거"""
        import re
        # 연속된 공백을 하나의 공백으로 변환
        normalized = re.sub(r'\s+', ' ', text)
        return normalized.strip()

    def highlightBlock(self, text):
        """각 텍스트 블록(라인)에 하이라이팅 적용"""
        # 현재 블록(라인) 번호
        block_number = self.currentBlock().blockNumber()

        # # 기호 찾기
        comment_index = text.find('#')

        if comment_index >= 0:
            # 주석이 있는 경우
            if block_number < len(self.original_lines):
                original_line = self.original_lines[block_number]
                original_comment_index = original_line.find('#')

                # 원본에도 주석이 있는지 확인
                if original_comment_index >= 0:
                    # 원본에도 주석이 있음
                    original_before_comment = original_line[:original_comment_index]
                    current_before_comment = text[:comment_index]

                    # 공백 정규화 후 비교
                    if self.normalize_whitespace(current_before_comment) != self.normalize_whitespace(original_before_comment):
                        # 코드가 수정됨 -> 빨간색
                        self.setFormat(0, comment_index, self.modified_format)
                    # 같으면 기본 색상 (포맷 설정 안 함)

                    # 주석 부분은 원본 주석 색상 (흐린 회색)
                    length = len(text) - comment_index
                    self.setFormat(comment_index, length, self.original_comment_format)
                else:
                    # 원본에는 주석 없음 - 새로 추가한 주석
                    original_before_comment = original_line
                    current_before_comment = text[:comment_index]

                    # 공백 정규화 후 비교
                    if self.normalize_whitespace(current_before_comment) != self.normalize_whitespace(original_before_comment):
                        # 코드가 수정됨 -> 빨간색
                        self.setFormat(0, comment_index, self.modified_format)
                    # 같으면 기본 색상 (포맷 설정 안 함)

                    # 주석은 새로 추가한 것 -> 밝은 녹색
                    length = len(text) - comment_index
                    self.setFormat(comment_index, length, self.new_annotation_format)
            else:
                # 원본에 없는 새로운 라인
                if comment_index > 0 and text[:comment_index].strip():
                    # # 앞에 실제 코드가 있으면 빨간색
                    self.setFormat(0, comment_index, self.modified_format)

                # 주석은 새로 추가한 것 -> 밝은 녹색
                length = len(text) - comment_index
                self.setFormat(comment_index, length, self.new_annotation_format)
        else:
            # # 기호가 없는 경우
            if block_number < len(self.original_lines):
                original_line = self.original_lines[block_number]

                # 원본에 주석이 있을 수 있으므로 주석 제거 후 비교
                original_comment_index = original_line.find('#')
                if original_comment_index >= 0:
                    original_without_comment = original_line[:original_comment_index]
                else:
                    original_without_comment = original_line

                # 공백 정규화 후 비교
                if self.normalize_whitespace(text) != self.normalize_whitespace(original_without_comment):
                    # 빈 라인 추가는 무시 (실제 내용이 있을 때만 빨간색)
                    if text.strip() or original_without_comment.strip():
                        self.setFormat(0, len(text), self.modified_format)
            else:
                # 원본에 없는 새로운 라인이면 빨간색으로
                if text.strip():  # 빈 라인이 아니면
                    self.setFormat(0, len(text), self.modified_format)


class FileViewerWidget(QWidget):
    """파일 내용 + 주석을 표시하는 위젯 (단일 에디터)"""
    def __init__(self, node=None, parent=None, multi_selection=False):
        super().__init__(parent)
        self.node = node
        self.multi_selection = multi_selection
        self.init_ui()
        if not multi_selection and node:
            self.load_file_content()

    def init_ui(self):
        """UI 초기화"""
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)

        # 다중 선택 시 안내 메시지만 표시
        if self.multi_selection:
            message_label = QLabel("📋 여러 노드가 선택되었습니다")
            message_label.setStyleSheet("""
                QLabel {
                    font-size: 14px;
                    color: #666;
                    padding: 20px;
                }
            """)
            message_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(message_label)
            self.setLayout(layout)
            return

        # 노드가 없거나 파일 연결이 없는 경우
        if not self.node or not self.node.connected_file:
            message_label = QLabel("📄 파일이 연결된 노드를 선택하세요")
            message_label.setStyleSheet("""
                QLabel {
                    font-size: 14px;
                    color: #999;
                    padding: 20px;
                }
            """)
            message_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(message_label)
            self.setLayout(layout)
            return

        # 상단: 파일 경로 + 버튼
        top_bar = QWidget()
        top_layout = QHBoxLayout()
        top_layout.setContentsMargins(5, 5, 5, 5)

        # 파일 경로 라벨 (elided, 클릭 가능)
        self.path_label = QLabel()
        self.path_label.setStyleSheet("""
            QLabel {
                font-weight: bold;
                color: #0066cc;
                text-decoration: underline;
                cursor: pointer;
            }
            QLabel:hover {
                color: #0099ff;
            }
        """)
        self.path_label.setTextFormat(Qt.PlainText)
        self.path_label.setWordWrap(False)
        self.path_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.path_label.setMinimumWidth(100)
        self.update_path_label()

        # 클릭 시 파일 위치 열기
        self.path_label.mousePressEvent = lambda e: self.open_file_location()
        self.path_label.setToolTip(f"클릭하여 파일 위치 열기\n{self.node.connected_file}")

        top_layout.addWidget(self.path_label, 1)

        top_layout.addStretch()

        # 새로고침 버튼만 유지 (저장 버튼 제거)
        refresh_btn = QPushButton("원본 새로고침")
        refresh_btn.clicked.connect(self.refresh_original)
        top_layout.addWidget(refresh_btn)

        top_bar.setLayout(top_layout)
        layout.addWidget(top_bar)

        # 파일 에디터 (편집 가능, 다크 테마)
        from PySide2.QtWidgets import QTextEdit
        self.editor = QTextEdit()
        self.editor.setLineWrapMode(QTextEdit.NoWrap)
        self.editor.setStyleSheet("""
            QTextEdit {
                font-family: 'Monaco', 'Menlo', 'Courier New', monospace;
                font-size: 12px;
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #555;
                selection-background-color: #264f78;
            }
        """)

        # Syntax Highlighter 적용 (주석을 녹색, 수정 내용을 빨간색으로 표시)
        # 원본 라인 준비
        original_lines = self.node.cached_content.split('\n') if self.node.cached_content else []
        self.highlighter = AnnotationHighlighter(self.editor.document(), original_lines)

        layout.addWidget(self.editor)

        # 안내 메시지
        info_label = QLabel("💡 새 주석: # (녹색) | 원본 주석: # (회색) | 수정/추가: 빨간색 | 자동 저장: 다른 노드 선택 시 또는 Ctrl+S")
        info_label.setStyleSheet("color: gray; font-size: 11px; padding: 5px;")
        layout.addWidget(info_label)

        self.setLayout(layout)

    def update_path_label(self):
        """경로 라벨 업데이트 (elided 처리)"""
        from PySide2.QtGui import QFontMetrics

        full_path = f"📄 {self.node.connected_file}"

        # QFontMetrics로 텍스트 너비 계산
        fm = QFontMetrics(self.path_label.font())

        # 라벨의 현재 너비 사용 (동적으로 조절)
        available_width = self.path_label.width()
        if available_width < 100:  # 너무 작으면 기본값 사용
            available_width = 300

        # 텍스트가 너무 길면 중간을 ...으로 줄임
        elided_text = fm.elidedText(full_path, Qt.ElideMiddle, available_width)
        self.path_label.setText(elided_text)

    def resizeEvent(self, event):
        """위젯 크기 변경 시 경로 라벨 업데이트"""
        super().resizeEvent(event)
        self.update_path_label()

    def open_file_location(self):
        """파일이 있는 폴더를 파인더/탐색기로 열기"""
        import subprocess
        import os
        import platform

        file_path = self.node.connected_file
        if not os.path.exists(file_path):
            from PySide2.QtWidgets import QMessageBox
            QMessageBox.warning(self, "파일 없음", f"파일을 찾을 수 없습니다:\n{file_path}")
            return

        folder_path = os.path.dirname(file_path)

        system = platform.system()
        try:
            if system == "Darwin":  # macOS
                subprocess.run(["open", folder_path])
            elif system == "Windows":
                subprocess.run(["explorer", folder_path])
            else:  # Linux
                subprocess.run(["xdg-open", folder_path])
        except Exception as e:
            from PySide2.QtWidgets import QMessageBox
            QMessageBox.warning(self, "오류", f"폴더를 열 수 없습니다:\n{str(e)}")

    def load_file_content(self):
        """파일 내용 로드 (주석 포함)"""
        content = self.node.cached_content
        lines = content.split('\n')

        # 기존 주석을 라인에 추가
        annotated_lines = []
        for i, line in enumerate(lines):
            line_num = str(i + 1)
            if line_num in self.node.file_annotations:
                # 주석이 있으면 라인 끝에 추가
                annotation = self.node.file_annotations[line_num]
                annotated_lines.append(f"{line}  # [NOTE] {annotation}")
            else:
                annotated_lines.append(line)

        self.editor.setPlainText('\n'.join(annotated_lines))

    def save_content(self, silent=True):
        """에디터 내용 저장 (주석 추출)"""
        if not hasattr(self, 'editor'):
            return  # 에디터가 없으면 (다중 선택 등) 저장 안 함

        content = self.editor.toPlainText()
        lines = content.split('\n')

        # 주석 추출 및 원본 복원
        clean_lines = []
        new_annotations = {}

        for i, line in enumerate(lines):
            line_num = str(i + 1)
            # # [NOTE] 패턴 찾기
            if '# [NOTE]' in line:
                parts = line.split('# [NOTE]', 1)
                clean_lines.append(parts[0].rstrip())
                if len(parts) > 1:
                    new_annotations[line_num] = parts[1].strip()
            else:
                clean_lines.append(line)

        # 노드에 저장
        self.node.cached_content = '\n'.join(clean_lines)
        self.node.file_annotations = new_annotations

        # silent=False일 때만 메시지 표시
        if not silent:
            from PySide2.QtWidgets import QMessageBox
            QMessageBox.information(self, "저장 완료", "변경 사항이 저장되었습니다.")

    def refresh_original(self):
        """원본 파일을 새로 읽어서 변경 사항 병합"""
        import hashlib

        try:
            with open(self.node.connected_file, 'r', encoding='utf-8') as f:
                new_content = f.read()
        except Exception as e:
            from PySide2.QtWidgets import QMessageBox
            QMessageBox.warning(self, "파일 읽기 오류", f"파일을 읽을 수 없습니다:\n{str(e)}")
            return

        new_hash = hashlib.md5(new_content.encode('utf-8')).hexdigest()

        if new_hash == self.node.original_hash:
            from PySide2.QtWidgets import QMessageBox
            QMessageBox.information(self, "변경 없음", "원본 파일에 변경 사항이 없습니다.")
            return

        # 원본이 변경되었으면 병합
        from PySide2.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self,
            "원본 파일 변경 감지",
            "원본 파일이 변경되었습니다. 주석을 유지하면서 새 내용을 반영하시겠습니까?\n(라인 번호가 변경되면 주석 위치가 맞지 않을 수 있습니다)",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            # 기존 주석 백업
            old_annotations = self.node.file_annotations.copy()

            # 새 내용 저장
            self.node.cached_content = new_content
            self.node.original_hash = new_hash

            # 주석 유지 (라인 번호 기준)
            self.node.file_annotations = old_annotations

            # 다시 로드
            self.load_file_content()

            QMessageBox.information(self, "새로고침 완료", "원본 파일 내용이 업데이트되었습니다.\n주석은 라인 번호 기준으로 유지됩니다.")


class Arrow(QGraphicsPathItem):
    """두 노드를 연결하는 화살표"""
    def __init__(self, start_node, end_node, label_text="", parent=None):
        super().__init__(parent)
        self.start_node = start_node
        self.end_node = end_node
        self.label_text = label_text

        # 화살표 스타일 (다크 테마)
        self.setZValue(-1)  # 노드 뒤에 그리기
        pen = QPen(QColor(150, 150, 150), 2)  # 밝은 회색
        pen.setStyle(Qt.SolidLine)
        self.setPen(pen)

        # 화살표 선택 가능하게 설정
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)

        # 레이블 텍스트 (배경과 함께, 다크 테마)
        self.label = QGraphicsTextItem(self)
        self.label.setPlainText(label_text)
        self.label.setDefaultTextColor(QColor(220, 220, 220))  # 밝은 텍스트
        font = self.label.font()
        font.setPointSize(10)
        font.setBold(True)
        self.label.setFont(font)

        # 레이블 배경 추가 (가독성 향상, 다크 테마)
        self.label.setFlag(QGraphicsItem.ItemIgnoresTransformations, False)
        self.label_bg = QGraphicsRectItem(self)
        self.label_bg.setBrush(QBrush(QColor(45, 45, 45, 220)))  # 반투명 다크 배경
        self.label_bg.setPen(QPen(Qt.NoPen))
        self.label_bg.setZValue(-0.5)

        # 초기 업데이트
        self.update_position()

    def update_position(self):
        """노드 위치에 따라 화살표 업데이트"""
        import math

        # 시작/끝 노드의 중심점과 경계
        start_rect = self.start_node.sceneBoundingRect()
        end_rect = self.end_node.sceneBoundingRect()

        start_center = start_rect.center()
        end_center = end_rect.center()

        # 방향 계산
        dx = end_center.x() - start_center.x()
        dy = end_center.y() - start_center.y()

        if dx == 0 and dy == 0:
            return

        angle = math.atan2(dy, dx)

        # 시작 노드 경계 지점 계산 (라운드 사각형 고려)
        start_point = self.get_intersection_point(start_rect, start_center, angle, self.start_node.corner_radius)

        # 끝 노드 경계 지점 계산 (반대 방향)
        end_point = self.get_intersection_point(end_rect, end_center, angle + math.pi, self.end_node.corner_radius)

        # 화살표 경로 생성
        path = QPainterPath()
        path.moveTo(start_point)
        path.lineTo(end_point)

        self.setPath(path)

        # 레이블을 화살표 중간에 배치
        mid_x = (start_point.x() + end_point.x()) / 2
        mid_y = (start_point.y() + end_point.y()) / 2

        # 레이블 크기 고려하여 중앙 정렬
        label_rect = self.label.boundingRect()
        label_x = mid_x - label_rect.width() / 2
        label_y = mid_y - label_rect.height() / 2

        self.label.setPos(label_x, label_y)

        # 레이블 배경 위치 및 크기 설정
        padding = 3
        self.label_bg.setRect(
            label_x - padding,
            label_y - padding,
            label_rect.width() + padding * 2,
            label_rect.height() + padding * 2
        )

        # 화살표 전체를 다시 그리도록 강제 (잔상 제거)
        self.prepareGeometryChange()
        self.update()

    def get_intersection_point(self, rect, center, angle, corner_radius):
        """사각형 경계와 각도의 교점 계산"""
        import math

        # 방향 벡터
        dx = math.cos(angle)
        dy = math.sin(angle)

        # 사각형의 반 너비/높이
        half_width = rect.width() / 2
        half_height = rect.height() / 2

        # 교점 계산 (사각형 경계)
        # 수평 방향이 더 크면 좌우 경계, 수직 방향이 더 크면 상하 경계
        if abs(dx) > 0.001:
            # 좌/우 경계와의 교점
            if dx > 0:  # 오른쪽
                x = center.x() + half_width
            else:  # 왼쪽
                x = center.x() - half_width
            y = center.y() + (x - center.x()) * dy / dx

            # y가 범위를 벗어나면 상/하 경계 사용
            if abs(y - center.y()) > half_height:
                if dy > 0:  # 아래
                    y = center.y() + half_height
                else:  # 위
                    y = center.y() - half_height
                x = center.x() + (y - center.y()) * dx / dy
        else:
            # 수직선
            x = center.x()
            if dy > 0:
                y = center.y() + half_height
            else:
                y = center.y() - half_height

        return QPointF(x, y)

    def boundingRect(self):
        """화살표의 경계 사각형 (화살촉 포함)"""
        # 기본 경로의 경계 + 여유 공간
        path_rect = super().boundingRect()

        # 화살촉 크기를 고려하여 여유 공간 추가
        margin = 20
        return path_rect.adjusted(-margin, -margin, margin, margin)

    def paint(self, painter, option, widget):
        """화살표 그리기 (화살촉 포함)"""
        super().paint(painter, option, widget)

        # 화살촉 그리기
        import math

        start_rect = self.start_node.sceneBoundingRect()
        end_rect = self.end_node.sceneBoundingRect()

        start_center = start_rect.center()
        end_center = end_rect.center()

        # 방향 계산
        dx = end_center.x() - start_center.x()
        dy = end_center.y() - start_center.y()

        if dx == 0 and dy == 0:
            return

        angle = math.atan2(dy, dx)

        # 끝 노드 경계 지점 계산
        end_point = self.get_intersection_point(end_rect, end_center, angle + math.pi, self.end_node.corner_radius)

        # 화살촉 크기 축소
        arrow_size = 10

        # 화살촉 좌표 (끝 노드 경계에서 시작)
        arrow_p1 = QPointF(
            end_point.x() - arrow_size * math.cos(angle - math.pi / 6),
            end_point.y() - arrow_size * math.sin(angle - math.pi / 6)
        )
        arrow_p2 = QPointF(
            end_point.x() - arrow_size * math.cos(angle + math.pi / 6),
            end_point.y() - arrow_size * math.sin(angle + math.pi / 6)
        )

        # 화살촉 그리기
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QBrush(QColor(100, 100, 100)))
        painter.setPen(QPen(QColor(100, 100, 100), 1))
        painter.drawPolygon([end_point, arrow_p1, arrow_p2])


class EditableTextItem(QGraphicsTextItem):
    """편집 가능한 텍스트 아이템 (포커스 유지 개선)"""
    def __init__(self, parent=None):
        super().__init__(parent)
        # 기본은 편집 가능하게 설정 (이전 방식으로 복원)
        self.setTextInteractionFlags(Qt.TextEditorInteraction)
        self.default_text = ""
        self.is_name_field = True
        self.is_editing = False  # 편집 중인지 추적
        self.select_on_focus = False  # 포커스 시 선택 여부
        # 포커스를 잃지 않도록 설정
        self.setFlag(QGraphicsItem.ItemIsFocusable, True)

        # 텍스트 변경 시 부모 노드에게 알림
        self.document().contentsChanged.connect(self.on_text_changed)

    def on_text_changed(self):
        """텍스트가 변경되면 부모 노드의 크기 업데이트"""
        if self.is_name_field and isinstance(self.parentItem(), FileNode):
            self.parentItem().update_node_size()

    def mousePressEvent(self, event):
        """마우스 클릭 시 전체 텍스트 선택"""
        # 부모 클래스의 이벤트 처리 (포커스 얻기)
        super().mousePressEvent(event)

        # 포커스를 얻은 직후 전체 텍스트 선택
        if self.hasFocus():
            from PySide2.QtGui import QTextCursor
            cursor = self.textCursor()
            cursor.select(QTextCursor.Document)
            self.setTextCursor(cursor)

    def focusInEvent(self, event):
        """포커스를 얻을 때 편집 모드 시작"""
        self.is_editing = True
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        """포커스를 잃을 때 빈 텍스트 방지 및 편집 모드 종료"""
        self.is_editing = False
        text = self.toPlainText().strip()
        if not text:
            # 빈 텍스트면 기본값 설정
            if self.is_name_field:
                self.setPlainText("새 노드")
            else:
                self.setPlainText("링크 없음")

        # 텍스트 선택 해제
        from PySide2.QtGui import QTextCursor
        cursor = self.textCursor()
        cursor.clearSelection()
        self.setTextCursor(cursor)

        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        """키 입력 이벤트 - 포커스 유지"""
        # 엔터 키를 누르면 편집 종료 (줄바꿈 방지)
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.clearFocus()
            # view에 포커스를 주어 재편집 방지
            if self.scene() and self.scene().views():
                self.scene().views()[0].setFocus()
            event.accept()
            return

        # 30자 제한 (이름 필드인 경우만)
        if self.is_name_field:
            current_text = self.toPlainText()
            if len(current_text) >= 30 and event.text() and not event.key() in (Qt.Key_Backspace, Qt.Key_Delete, Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
                event.ignore()
                return

        # 백스페이스나 Delete로 모든 텍스트를 지울 때도 포커스 유지
        super().keyPressEvent(event)

        # 텍스트가 완전히 비어있어도 커서를 유지
        if not self.toPlainText():
            cursor = self.textCursor()
            cursor.setPosition(0)
            self.setTextCursor(cursor)


class ClickableLinkText(QGraphicsTextItem):
    """클릭 가능한 링크 텍스트 (파일 경로 열기, elided 처리)"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextInteractionFlags(Qt.NoTextInteraction)  # 읽기 전용
        self.is_name_field = False
        self.setAcceptHoverEvents(True)
        self.is_hovering = False
        self.full_text = ""  # 원본 텍스트 저장
        self.max_width = 113  # 최대 너비 (원래 크기로 복원)

    def setPlainText(self, text):
        """텍스트 설정 (elided 처리)"""
        self.full_text = text
        self.updateElidedText()

    def toPlainText(self):
        """원본 텍스트 반환"""
        return self.full_text

    def updateElidedText(self):
        """텍스트를 elided 처리하여 표시"""
        from PySide2.QtGui import QFontMetrics

        if not self.full_text:
            super().setPlainText("")
            return

        fm = QFontMetrics(self.font())
        elided = fm.elidedText(self.full_text, Qt.ElideMiddle, self.max_width)
        super().setPlainText(elided)

        # 툴팁에 전체 텍스트 표시
        self.setToolTip(self.full_text)

    def hoverEnterEvent(self, event):
        """마우스 호버 시 커서 변경"""
        from PySide2.QtGui import QCursor
        from PySide2.QtCore import Qt as QtCore
        self.is_hovering = True
        self.setCursor(QCursor(QtCore.PointingHandCursor))
        # 텍스트 색상 변경 (다크 테마)
        self.setDefaultTextColor(QColor(170, 200, 255))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        """마우스 호버 종료"""
        self.is_hovering = False
        self.unsetCursor()
        # 텍스트 색상 복원 (다크 테마)
        self.setDefaultTextColor(QColor(130, 170, 255))
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event):
        """클릭 시 파일 위치 열기"""
        if isinstance(self.parentItem(), FileNode):
            node = self.parentItem()
            if node.connected_file:
                self.open_file_location(node.connected_file)
        event.accept()

    def open_file_location(self, file_path):
        """파일이 있는 폴더를 파인더/탐색기로 열기"""
        import subprocess
        import os
        import platform

        if not os.path.exists(file_path):
            from PySide2.QtWidgets import QMessageBox
            QMessageBox.warning(None, "파일 없음", f"파일을 찾을 수 없습니다:\n{file_path}")
            return

        folder_path = os.path.dirname(file_path)

        system = platform.system()
        try:
            if system == "Darwin":  # macOS
                subprocess.run(["open", folder_path])
            elif system == "Windows":
                subprocess.run(["explorer", folder_path])
            else:  # Linux
                subprocess.run(["xdg-open", folder_path])
        except Exception as e:
            from PySide2.QtWidgets import QMessageBox
            QMessageBox.warning(None, "오류", f"폴더를 열 수 없습니다:\n{str(e)}")


class FileNode(QGraphicsItem):
    """드래그 가능한 파일 노드"""
    def __init__(self, x=0, y=0):
        super().__init__()
        self.setFlag(QGraphicsItem.ItemIsMovable)
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges)

        # 노드 크기 (width는 원래대로, height만 2/3로 축소)
        self.width = 133  # 원래 크기 유지
        self.height = 53  # 80 * 2/3
        self.corner_radius = 7

        # 연결된 화살표들
        self.arrows = []

        # 연결된 파일 정보
        self.connected_file = None  # 연결된 파일 경로
        self.file_annotations = {}  # 라인별 주석 {line_number: annotation_text}
        self.cached_content = ""  # 캐시된 파일 내용
        self.original_hash = ""  # 원본 파일 해시

        # 위치 설정
        self.setPos(x, y)

        # 이름 텍스트 (개선된 EditableTextItem 사용)
        self.name_text = EditableTextItem(self)
        self.name_text.is_name_field = True
        self.name_text.setPlainText("새 노드")
        self.name_text.setPos(10, 5)  # 패딩 조정
        self.name_text.setDefaultTextColor(QColor(220, 220, 220))  # 밝은 회색 (다크 테마)
        font = self.name_text.font()
        font.setPointSize(11)  # 폰트 크기
        font.setBold(True)
        self.name_text.setFont(font)

        # 텍스트 줄바꿈 비활성화
        self.name_text.setFlag(QGraphicsItem.ItemIsFocusable, True)
        self.name_text.setTextWidth(-1)  # -1로 설정하면 줄바꿈 없음

        # 링크 텍스트 (하단, 클릭 가능)
        self.link_text = ClickableLinkText(self)
        self.link_text.is_name_field = False
        self.link_text.setPlainText("링크 없음")
        self.link_text.setPos(10, self.height - 20)  # 크기에 맞게 위치 조정
        self.link_text.setDefaultTextColor(QColor(130, 170, 255))  # 밝은 파란색 (다크 테마)
        link_font = self.link_text.font()
        link_font.setPointSize(8)  # 폰트 크기
        self.link_text.setFont(link_font)

        # 링크 텍스트도 줄바꿈 비활성화
        self.link_text.setFlag(QGraphicsItem.ItemIsFocusable, True)
        self.link_text.setTextWidth(-1)

    def update_node_size(self):
        """텍스트 너비에 맞춰 노드 크기 조정"""
        # 이름 텍스트 너비 계산
        name_width = self.name_text.boundingRect().width() + 20  # 패딩
        link_width = self.link_text.boundingRect().width() + 20

        # 최소 너비 133, 최대 너비 제한 없음
        new_width = max(133, name_width, link_width)

        if new_width != self.width:
            self.prepareGeometryChange()
            self.width = new_width

            # 링크 텍스트 위치 업데이트 (노드 크기 변경 시)
            self.link_text.setPos(10, self.height - 20)

            # 연결된 화살표 업데이트
            for arrow in self.arrows:
                arrow.update_position()

    def boundingRect(self):
        """노드의 경계 사각형"""
        return QRectF(0, 0, self.width, self.height)

    def paint(self, painter, option, widget):
        """노드 그리기 (다크 테마)"""
        # 배경은 항상 동일, 테두리만 변경
        painter.setBrush(QBrush(QColor(60, 60, 60)))  # 회색 배경

        if self.isSelected():
            painter.setPen(QPen(QColor(150, 50, 50), 3))  # 선택 시 어두운 붉은색 테두리 (더 두껍게)
        else:
            painter.setPen(QPen(QColor(100, 100, 100), 1))  # 기본 회색 테두리

        # 라운드 사각형 그리기
        painter.drawRoundedRect(0, 0, self.width, self.height,
                               self.corner_radius, self.corner_radius)

    def itemChange(self, change, value):
        """아이템 변경 이벤트 (이동 시 화살표 업데이트)"""
        if change == QGraphicsItem.ItemPositionHasChanged:
            # 연결된 모든 화살표 업데이트
            for arrow in self.arrows:
                arrow.update_position()

        return super().itemChange(change, value)

    def add_arrow(self, arrow):
        """화살표 추가"""
        self.arrows.append(arrow)

    def remove_arrow(self, arrow):
        """화살표 제거"""
        if arrow in self.arrows:
            self.arrows.remove(arrow)


class NodeGraphicsView(QGraphicsView):
    """노드를 표시하는 GraphicsView (확대/축소 지원)"""
    def __init__(self, parent=None):
        super().__init__(parent)

        # Scene 설정 - 초기 크기를 작게 설정하되, 동적으로 확장 가능하게
        self.scene = QGraphicsScene(self)
        # 초기 Scene 크기
        self.min_scene_size = 1000
        self.scene.setSceneRect(-500, -500, self.min_scene_size, self.min_scene_size)
        self.setScene(self.scene)

        # View 설정
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)  # 러버밴드로 노드 선택
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

        # 키보드 포커스 활성화
        self.setFocusPolicy(Qt.StrongFocus)

        # 배경 색상 (에딧창과 동일하게)
        self.setBackgroundBrush(QBrush(QColor(30, 30, 30)))

        # 스크롤바 스타일 설정 (두께감 있는 3D 효과)
        self.setStyleSheet("""
            QScrollBar:vertical {
                border: 1px solid #1a1a1a;
                background: #2b2b2b;
                width: 10px;
                margin: 0px 0px 0px 0px;
            }
            QScrollBar::handle:vertical {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #666666, stop:0.5 #555555, stop:1 #444444);
                min-height: 20px;
                border-radius: 0px;
                border: 1px solid #333333;
            }
            QScrollBar::handle:vertical:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #777777, stop:0.5 #666666, stop:1 #555555);
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }

            QScrollBar:horizontal {
                border: 1px solid #1a1a1a;
                background: #2b2b2b;
                height: 10px;
                margin: 0px 0px 0px 0px;
            }
            QScrollBar::handle:horizontal {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #666666, stop:0.5 #555555, stop:1 #444444);
                min-width: 20px;
                border-radius: 0px;
                border: 1px solid #333333;
            }
            QScrollBar::handle:horizontal:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #777777, stop:0.5 #666666, stop:1 #555555);
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
            }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                background: none;
            }
        """)

        # 확대/축소 레벨
        self.zoom_level = 1.0

        # 패닝 관련 변수
        self.panning = False
        self.pan_start_pos = None

        # 화살표 생성 모드
        self.arrow_mode = None  # None, 'import', 'reference', 'evaluation'
        self.arrow_start_node = None
        self.temp_line = None

        # 초기 뷰를 중앙으로 설정
        self.centerOn(0, 0)

        # 노드 선택 변경 감지
        self.scene.selectionChanged.connect(self.on_selection_changed)

    def mousePressEvent(self, event):
        """마우스 클릭 이벤트"""
        # 우클릭: 컨텍스트 메뉴
        if event.button() == Qt.RightButton:
            self.show_context_menu(event.pos())
            event.accept()
            return

        # 화살표 생성 모드에서 왼쪽 클릭 (목표 노드 선택)
        if self.arrow_mode and self.arrow_start_node and event.button() == Qt.LeftButton:
            item = self.itemAt(event.pos())

            # 아이템이 노드인지 확인
            end_node = None
            if isinstance(item, FileNode):
                end_node = item
            elif item and hasattr(item, 'parentItem') and isinstance(item.parentItem(), FileNode):
                end_node = item.parentItem()

            if end_node:
                # 시작 노드와 다른 노드인지 확인
                if end_node != self.arrow_start_node:
                    # 화살표 생성
                    arrow = Arrow(self.arrow_start_node, end_node, self.arrow_mode)
                    self.scene.addItem(arrow)

                    # 노드에 화살표 등록
                    self.arrow_start_node.add_arrow(arrow)
                    end_node.add_arrow(arrow)

            # 임시 라인 제거 및 모드 종료
            if self.temp_line:
                self.scene.removeItem(self.temp_line)
                self.temp_line = None
            self.arrow_start_node = None
            self.arrow_mode = None
            event.accept()
            return

        # 마우스 가운데 버튼 또는 Option(Alt) + 왼쪽 버튼으로 패닝
        if event.button() == Qt.MiddleButton or (event.button() == Qt.LeftButton and event.modifiers() == Qt.AltModifier):
            self.panning = True
            self.pan_start_pos = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
            self.setDragMode(QGraphicsView.NoDrag)  # 패닝 중에는 러버밴드 비활성화
            event.accept()
        else:
            super().mousePressEvent(event)
            # 노드 선택 후 view에 포커스를 다시 줌 (F 키 포커싱이 작동하도록)
            self.setFocus(Qt.MouseFocusReason)

    def mouseMoveEvent(self, event):
        """마우스 이동 이벤트"""
        # 화살표 생성 중 임시 라인 업데이트
        if self.arrow_mode and self.temp_line and self.arrow_start_node:
            start_center = self.arrow_start_node.sceneBoundingRect().center()
            end_pos = self.mapToScene(event.pos())
            self.temp_line.setLine(start_center.x(), start_center.y(), end_pos.x(), end_pos.y())
            event.accept()
            return

        if self.panning and self.pan_start_pos:
            # 패닝 처리
            delta = event.pos() - self.pan_start_pos
            self.pan_start_pos = event.pos()

            # 스크롤바 이동
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())

            # Scene 크기 동적 확장
            self.expand_scene_if_needed()

            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """마우스 릴리즈 이벤트"""
        if event.button() == Qt.MiddleButton or (event.button() == Qt.LeftButton and self.panning):
            self.panning = False
            self.pan_start_pos = None
            self.setCursor(Qt.ArrowCursor)
            self.setDragMode(QGraphicsView.RubberBandDrag)  # 패닝 종료 후 러버밴드 복원
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        """마우스 휠 이벤트"""
        from PySide2.QtCore import Qt as QtCore

        modifiers = event.modifiers()

        # 핀치 제스처 감지 (macOS에서 두 손가락 거리 변화)
        # phase를 통해 핀치 제스처인지 확인
        if hasattr(event, 'phase'):
            phase = event.phase()
            # ScrollUpdate 또는 ScrollEnd 상태이고 pixelDelta가 0이면 핀치일 가능성
            if event.pixelDelta().y() == 0 and event.pixelDelta().x() == 0:
                # angleDelta의 변화량으로 줌 처리
                if abs(event.angleDelta().y()) > 0:
                    zoom_factor = 1.0 + (event.angleDelta().y() / 1200.0)

                    new_zoom = self.zoom_level * zoom_factor

                    # 줌 레벨 제한 (0.1 ~ 3.0)
                    if new_zoom < 0.1:
                        new_zoom = 0.1
                        zoom_factor = new_zoom / self.zoom_level
                    elif new_zoom > 3.0:
                        new_zoom = 3.0
                        zoom_factor = new_zoom / self.zoom_level

                    self.zoom_level = new_zoom
                    self.scale(zoom_factor, zoom_factor)
                    event.accept()
                    return

        # Ctrl 키를 누른 상태: 확대/축소
        if modifiers == Qt.ControlModifier:
            zoom_in_factor = 1.15
            zoom_out_factor = 1 / zoom_in_factor

            if event.angleDelta().y() > 0:
                zoom_factor = zoom_in_factor
                self.zoom_level *= zoom_factor
            else:
                zoom_factor = zoom_out_factor
                self.zoom_level *= zoom_factor

            # 줌 레벨 제한 (0.1 ~ 3.0)
            if self.zoom_level < 0.1:
                self.zoom_level = 0.1
                return
            elif self.zoom_level > 3.0:
                self.zoom_level = 3.0
                return

            self.scale(zoom_factor, zoom_factor)
            event.accept()

        # Shift 키를 누른 상태: 수평 스크롤
        elif modifiers == Qt.ShiftModifier:
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - event.angleDelta().y()
            )
            event.accept()

        # 기본: 수직 스크롤 (두 손가락 스와이프)
        else:
            # 수평 이동
            if event.angleDelta().x() != 0:
                self.horizontalScrollBar().setValue(
                    self.horizontalScrollBar().value() - event.angleDelta().x()
                )
            # 수직 이동
            if event.angleDelta().y() != 0:
                self.verticalScrollBar().setValue(
                    self.verticalScrollBar().value() - event.angleDelta().y()
                )

            # Scene 크기 동적 확장
            self.expand_scene_if_needed()

            event.accept()

    def event(self, event):
        """Native 제스처 이벤트 처리"""
        from PySide2.QtCore import QEvent

        # macOS Native Magnification 이벤트
        if event.type() == QEvent.NativeGesture:
            if hasattr(event, 'gestureType'):
                # Magnification 제스처 (핀치 줌)
                gesture_type = event.gestureType()

                # Qt.ZoomNativeGesture 또는 값 3
                if gesture_type == 3 or (hasattr(Qt, 'ZoomNativeGesture') and gesture_type == Qt.ZoomNativeGesture):
                    if hasattr(event, 'value'):
                        # value는 확대/축소 비율 (-1.0 ~ 1.0)
                        zoom_delta = event.value()

                        # 줌 팩터 계산 (감도 조절)
                        zoom_factor = 1.0 + (zoom_delta * 2.0)

                        new_zoom = self.zoom_level * zoom_factor

                        # 줌 레벨 제한
                        if new_zoom < 0.1:
                            new_zoom = 0.1
                            zoom_factor = new_zoom / self.zoom_level
                        elif new_zoom > 3.0:
                            new_zoom = 3.0
                            zoom_factor = new_zoom / self.zoom_level

                        self.zoom_level = new_zoom
                        self.scale(zoom_factor, zoom_factor)

                        return True

        return super().event(event)

    def expand_scene_if_needed(self):
        """현재 뷰 위치에 따라 Scene 크기를 동적으로 확장"""
        # 현재 뷰의 가시 영역을 Scene 좌표로 가져오기
        visible_rect = self.mapToScene(self.viewport().rect()).boundingRect()

        # 현재 Scene 크기
        scene_rect = self.scene.sceneRect()

        # 확장이 필요한지 확인 (여유 공간 200px)
        margin = 200
        need_expand = False

        new_left = scene_rect.left()
        new_top = scene_rect.top()
        new_right = scene_rect.right()
        new_bottom = scene_rect.bottom()

        # 왼쪽 확장
        if visible_rect.left() < scene_rect.left() + margin:
            new_left = visible_rect.left() - 500
            need_expand = True

        # 오른쪽 확장
        if visible_rect.right() > scene_rect.right() - margin:
            new_right = visible_rect.right() + 500
            need_expand = True

        # 위쪽 확장
        if visible_rect.top() < scene_rect.top() + margin:
            new_top = visible_rect.top() - 500
            need_expand = True

        # 아래쪽 확장
        if visible_rect.bottom() > scene_rect.bottom() - margin:
            new_bottom = visible_rect.bottom() + 500
            need_expand = True

        # Scene 크기 업데이트
        if need_expand:
            self.scene.setSceneRect(
                new_left,
                new_top,
                new_right - new_left,
                new_bottom - new_top
            )

    def keyPressEvent(self, event):
        """키보드 이벤트 처리"""
        # Escape 키: 화살표 생성 모드 취소
        if event.key() == Qt.Key_Escape:
            if self.arrow_mode:
                # 임시 라인 제거 및 모드 종료
                if self.temp_line:
                    self.scene.removeItem(self.temp_line)
                    self.temp_line = None
                self.arrow_start_node = None
                self.arrow_mode = None
                event.accept()
                return

        # Delete 키 또는 Backspace 키: 선택된 아이템 삭제
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            # 텍스트 편집 중인지 확인
            focus_item = self.scene.focusItem()
            if isinstance(focus_item, EditableTextItem) and focus_item.is_editing:
                # 텍스트 편집 중이면 일반 키 입력으로 처리
                super().keyPressEvent(event)
                return

            # 선택된 아이템 삭제
            selected_items = self.scene.selectedItems()
            if selected_items:
                for item in selected_items:
                    if isinstance(item, FileNode):
                        # 노드 삭제 시 연결된 화살표도 삭제
                        self.remove_node(item)
                    elif isinstance(item, Arrow):
                        # 화살표 삭제
                        self.remove_arrow(item)
                event.accept()
                return

        # F 키 확인: 소문자 'f' 또는 Qt.Key_F (70)
        is_f_key = (event.key() == Qt.Key_F) or (event.text().lower() == 'f')

        # 수정자 키가 없는지 확인 (Shift는 허용)
        modifiers = int(event.modifiers())
        no_modifier = (modifiers == int(Qt.NoModifier)) or (modifiers == int(Qt.ShiftModifier))

        if is_f_key and no_modifier:
            # 텍스트 편집 중인지 확인
            focus_item = self.scene.focusItem()
            if isinstance(focus_item, EditableTextItem) and focus_item.is_editing:
                # 텍스트 편집 중이면 일반 키 입력으로 처리
                super().keyPressEvent(event)
                return

            # 선택된 노드가 있으면 포커싱
            selected_items = self.scene.selectedItems()
            if selected_items:
                # 선택된 모든 FileNode 수집
                selected_nodes = []
                for item in selected_items:
                    if isinstance(item, FileNode):
                        selected_nodes.append(item)
                    elif hasattr(item, 'parentItem') and isinstance(item.parentItem(), FileNode):
                        parent = item.parentItem()
                        if parent not in selected_nodes:
                            selected_nodes.append(parent)

                if selected_nodes:
                    self.focus_on_nodes(selected_nodes)
                    event.accept()
                    return

        super().keyPressEvent(event)

    def focus_on_node(self, node):
        """선택된 노드를 화면 중앙에 50% 크기로 포커스"""
        if not node:
            return

        # 노드의 경계 사각형 가져오기
        node_rect = node.sceneBoundingRect()

        # 뷰의 크기
        view_rect = self.viewport().rect()

        # 노드가 뷰의 50% 크기가 되도록 줌 레벨 계산
        target_ratio = 0.5

        # 가로/세로 비율 중 작은 값 사용
        width_ratio = (view_rect.width() * target_ratio) / node_rect.width()
        height_ratio = (view_rect.height() * target_ratio) / node_rect.height()
        target_zoom = min(width_ratio, height_ratio)

        # 현재 줌 레벨과 비교하여 스케일 팩터 계산
        scale_factor = target_zoom / self.zoom_level

        # 줌 레벨 제한 확인
        new_zoom = self.zoom_level * scale_factor
        if new_zoom < 0.1:
            scale_factor = 0.1 / self.zoom_level
            new_zoom = 0.1
        elif new_zoom > 3.0:
            scale_factor = 3.0 / self.zoom_level
            new_zoom = 3.0

        # 줌 적용
        self.zoom_level = new_zoom
        self.scale(scale_factor, scale_factor)

        # 노드 중앙으로 이동
        self.centerOn(node_rect.center())

    def focus_on_nodes(self, nodes):
        """선택된 모든 노드들을 화면에 맞춰 포커스"""
        if not nodes:
            return

        # 모든 노드를 포함하는 경계 사각형 계산
        combined_rect = nodes[0].sceneBoundingRect()
        for node in nodes[1:]:
            combined_rect = combined_rect.united(node.sceneBoundingRect())

        # 뷰의 크기
        view_rect = self.viewport().rect()

        # 모든 노드가 뷰의 80% 크기에 맞도록 줌 레벨 계산
        target_ratio = 0.8

        # 가로/세로 비율 중 작은 값 사용
        width_ratio = (view_rect.width() * target_ratio) / combined_rect.width()
        height_ratio = (view_rect.height() * target_ratio) / combined_rect.height()
        target_zoom = min(width_ratio, height_ratio)

        # 현재 줌 레벨과 비교하여 스케일 팩터 계산
        scale_factor = target_zoom / self.zoom_level

        # 줌 레벨 제한 확인
        new_zoom = self.zoom_level * scale_factor
        if new_zoom < 0.1:
            scale_factor = 0.1 / self.zoom_level
            new_zoom = 0.1
        elif new_zoom > 3.0:
            scale_factor = 3.0 / self.zoom_level
            new_zoom = 3.0

        # 줌 적용
        self.zoom_level = new_zoom
        self.scale(scale_factor, scale_factor)

        # 모든 노드의 중앙으로 이동
        self.centerOn(combined_rect.center())

    def remove_node(self, node):
        """노드와 연결된 화살표 삭제"""
        if not isinstance(node, FileNode):
            return

        # 노드에 연결된 모든 화살표 찾기
        arrows_to_remove = []
        for item in self.scene.items():
            if isinstance(item, Arrow):
                if item.start_node == node or item.end_node == node:
                    arrows_to_remove.append(item)

        # 화살표 삭제
        for arrow in arrows_to_remove:
            self.scene.removeItem(arrow)

        # 노드 삭제
        self.scene.removeItem(node)

    def remove_arrow(self, arrow):
        """화살표 삭제"""
        if not isinstance(arrow, Arrow):
            return

        self.scene.removeItem(arrow)

    def add_node(self, x=0, y=0):
        """새 노드 추가"""
        # 노드를 현재 뷰의 중앙에 생성
        if x == 0 and y == 0:
            # 뷰의 중앙 좌표를 Scene 좌표로 변환
            center_point = self.mapToScene(self.viewport().rect().center())
            x = center_point.x() - 100  # 노드 너비의 절반만큼 왼쪽으로
            y = center_point.y() - 60   # 노드 높이의 절반만큼 위로

        node = FileNode(x, y)
        self.scene.addItem(node)

        # 노드를 선택 상태로 설정
        node.setSelected(True)

        return node

    def show_context_menu(self, pos):
        """컨텍스트 메뉴 표시"""
        item = self.itemAt(pos)

        # 노드 위에서 우클릭
        if isinstance(item, FileNode) or (hasattr(item, 'parentItem') and isinstance(item.parentItem(), FileNode)):
            node = item if isinstance(item, FileNode) else item.parentItem()
            self.show_node_context_menu(pos, node)
        # 빈 공간에서 우클릭
        else:
            self.show_view_context_menu(pos)

    def show_view_context_menu(self, pos):
        """그래픽뷰 컨텍스트 메뉴 (빈 공간)"""
        menu = QMenu()

        add_file_action = QAction("Add File", menu)
        add_file_action.triggered.connect(lambda: self.add_node_at_pos(pos))
        menu.addAction(add_file_action)

        # 메뉴 표시
        menu.exec_(self.mapToGlobal(pos))

    def show_node_context_menu(self, pos, node):
        """노드 컨텍스트 메뉴"""
        menu = QMenu()

        connect_file_action = QAction("Connect File", menu)
        connect_file_action.triggered.connect(lambda: self.connect_file_to_node(node))
        menu.addAction(connect_file_action)

        menu.addSeparator()

        import_action = QAction("Import", menu)
        import_action.triggered.connect(lambda: self.start_arrow_mode('import', node))
        menu.addAction(import_action)

        reference_action = QAction("Reference", menu)
        reference_action.triggered.connect(lambda: self.start_arrow_mode('reference', node))
        menu.addAction(reference_action)

        evaluation_action = QAction("Evaluation", menu)
        evaluation_action.triggered.connect(lambda: self.start_arrow_mode('evaluation', node))
        menu.addAction(evaluation_action)

        # 메뉴 표시
        menu.exec_(self.mapToGlobal(pos))

    def connect_file_to_node(self, node):
        """노드에 파일 연결"""
        from PySide2.QtWidgets import QFileDialog
        import hashlib

        print(f"[DEBUG] connect_file_to_node 시작")

        # 파일 선택 다이얼로그
        file_path, _ = QFileDialog.getOpenFileName(
            None,
            "연결할 파일 선택",
            "",
            "All Files (*)"
        )

        if not file_path:
            print(f"[DEBUG] 파일 선택 취소됨")
            return

        print(f"[DEBUG] 선택된 파일: {file_path}")

        # 파일 읽기
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            from PySide2.QtWidgets import QMessageBox
            QMessageBox.warning(None, "파일 읽기 오류", f"파일을 읽을 수 없습니다:\n{str(e)}")
            return

        # 파일 해시 계산
        file_hash = hashlib.md5(content.encode('utf-8')).hexdigest()

        # 노드에 파일 정보 저장
        node.connected_file = file_path
        node.cached_content = content
        node.original_hash = file_hash

        # 노드 이름을 파일명으로 변경
        import os
        file_name = os.path.basename(file_path)
        node.name_text.setPlainText(file_name)
        node.link_text.setPlainText(file_path)

        # 메인 윈도우에 파일 뷰어 열기 요청
        main_window = self.get_main_window()
        print(f"[DEBUG] 메인 윈도우 찾기: {main_window}")
        if main_window:
            print(f"[DEBUG] open_file_viewer 호출 중...")
            main_window.open_file_viewer(node)
        else:
            print(f"[DEBUG] 메인 윈도우를 찾을 수 없음!")

    def get_main_window(self):
        """메인 윈도우 찾기"""
        from PySide2.QtWidgets import QApplication
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, FileReferenceAnalyzer):
                return widget
        return None

    def on_selection_changed(self):
        """노드 선택 변경 시 파일 뷰어 자동 업데이트"""
        selected_items = self.scene.selectedItems()

        # 선택된 파일 노드만 필터링
        selected_nodes = [item for item in selected_items if isinstance(item, FileNode)]

        main_window = self.get_main_window()
        if not main_window:
            return

        # 다중 선택 시
        if len(selected_nodes) > 1:
            # 기존 파일 뷰어 자동 저장
            old_layout = main_window.node_file_viewer.layout()
            if old_layout:
                for i in range(old_layout.count()):
                    item = old_layout.itemAt(i)
                    widget = item.widget()
                    if isinstance(widget, FileViewerWidget):
                        widget.save_content(silent=True)
                        break

                # 모든 자식 위젯 제거
                while old_layout.count():
                    item = old_layout.takeAt(0)
                    widget = item.widget()
                    if widget:
                        widget.hide()
                        widget.setParent(None)

            # 다중 선택 메시지 표시
            file_viewer = FileViewerWidget(None, main_window, multi_selection=True)

            if not old_layout:
                new_layout = QVBoxLayout()
                new_layout.setContentsMargins(5, 5, 5, 5)
                main_window.node_file_viewer.setLayout(new_layout)
                old_layout = new_layout

            old_layout.addWidget(file_viewer)

        # 단일 노드 선택 시
        elif len(selected_nodes) == 1:
            node = selected_nodes[0]
            # 파일이 연결된 노드만 뷰어 열기
            if node.connected_file:
                main_window.open_file_viewer(node)

        # 선택 해제 시 (아무것도 선택 안 됨)
        else:
            # 기존 파일 뷰어 자동 저장
            old_layout = main_window.node_file_viewer.layout()
            if old_layout:
                for i in range(old_layout.count()):
                    item = old_layout.itemAt(i)
                    widget = item.widget()
                    if isinstance(widget, FileViewerWidget):
                        widget.save_content(silent=True)
                        break

                # 모든 자식 위젯 제거하여 빈 화면 표시
                while old_layout.count():
                    item = old_layout.takeAt(0)
                    widget = item.widget()
                    if widget:
                        widget.hide()
                        widget.setParent(None)

    def add_node_at_pos(self, pos):
        """특정 위치에 노드 추가"""
        scene_pos = self.mapToScene(pos)
        node = FileNode(scene_pos.x() - 100, scene_pos.y() - 60)
        self.scene.addItem(node)
        node.setSelected(True)

    def start_arrow_mode(self, mode, node):
        """화살표 생성 모드 시작"""
        self.arrow_mode = mode
        self.arrow_start_node = node
        # 커서는 기본 화살표 그대로 유지

        # 임시 라인 생성 (노드 중심에서 시작)
        start_center = node.sceneBoundingRect().center()
        self.temp_line = QGraphicsLineItem()
        self.temp_line.setPen(QPen(QColor(100, 100, 100), 2, Qt.DashLine))
        self.temp_line.setLine(start_center.x(), start_center.y(), start_center.x(), start_center.y())

        # 임시 라인이 마우스 이벤트를 받지 않도록 설정
        self.temp_line.setFlag(QGraphicsItem.ItemIsSelectable, False)
        self.temp_line.setAcceptedMouseButtons(Qt.NoButton)

        # Z-order를 낮게 설정 (노드 아래)
        self.temp_line.setZValue(-10)

        self.scene.addItem(self.temp_line)

    def save_to_file(self, file_path):
        """노드 그래프를 JSON 파일로 저장"""
        import json

        data = {
            "nodes": [],
            "arrows": [],
            "file_annotations": {}
        }

        # 노드 정보 수집
        node_id_map = {}  # 노드 객체 -> ID 매핑
        for i, item in enumerate(self.scene.items()):
            if isinstance(item, FileNode):
                node_id = f"node_{i}"
                node_id_map[item] = node_id

                node_data = {
                    "id": node_id,
                    "x": item.pos().x(),
                    "y": item.pos().y(),
                    "name": item.name_text.toPlainText(),
                    "link": item.link_text.toPlainText()
                }
                data["nodes"].append(node_data)

                # 파일 연결 정보 저장
                if item.connected_file:
                    data["file_annotations"][node_id] = {
                        "original_path": item.connected_file,
                        "original_hash": item.original_hash,
                        "cached_content": item.cached_content,
                        "annotations": item.file_annotations
                    }

        # 화살표 정보 수집
        for item in self.scene.items():
            if isinstance(item, Arrow):
                if item.start_node in node_id_map and item.end_node in node_id_map:
                    arrow_data = {
                        "start": node_id_map[item.start_node],
                        "end": node_id_map[item.end_node],
                        "label": item.label.toPlainText()
                    }
                    data["arrows"].append(arrow_data)

        # JSON 파일로 저장
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load_from_file(self, file_path):
        """JSON 파일에서 노드 그래프를 불러오기"""
        import json

        # 기존 노드와 화살표 제거
        for item in self.scene.items():
            if isinstance(item, (FileNode, Arrow)):
                self.scene.removeItem(item)

        # JSON 파일 읽기
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # 노드 생성
        node_map = {}  # ID -> 노드 객체 매핑
        for node_data in data.get("nodes", []):
            node = FileNode(node_data["x"], node_data["y"])
            node.name_text.setPlainText(node_data["name"])
            node.link_text.setPlainText(node_data["link"])
            self.scene.addItem(node)
            node_map[node_data["id"]] = node

            # 파일 연결 정보 복원
            node_id = node_data["id"]
            if node_id in data.get("file_annotations", {}):
                file_info = data["file_annotations"][node_id]
                node.connected_file = file_info.get("original_path", "")
                node.original_hash = file_info.get("original_hash", "")
                node.cached_content = file_info.get("cached_content", "")
                node.file_annotations = file_info.get("annotations", {})

        # 화살표 생성
        for arrow_data in data.get("arrows", []):
            start_node = node_map.get(arrow_data["start"])
            end_node = node_map.get(arrow_data["end"])
            if start_node and end_node:
                arrow = Arrow(start_node, end_node, arrow_data["label"])
                self.scene.addItem(arrow)
                start_node.add_arrow(arrow)
                end_node.add_arrow(arrow)


class TerminalWidget(QPlainTextEdit):
    """간단한 명령 실행 터미널"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_command = ""
        self.interactive_mode = None  # None, 'python', 'node' 등
        self.interactive_process = None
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
        if self.interactive_mode == 'python':
            prompt = ">>> "
        elif self.interactive_mode:
            prompt = f"{self.interactive_mode}> "
        else:
            current_dir = os.path.basename(os.getcwd())
            prompt = f"{current_dir} % "
        
        self.insertPlainText(prompt)
        self.prompt_pos = self.textCursor().position()
    
    def keyPressEvent(self, event):
        """키 입력 처리"""
        key = event.key()
        text = event.text()
        
        if key == Qt.Key_Return or key == Qt.Key_Enter:
            # 현재 줄에서 명령 추출
            cursor = self.textCursor()
            cursor.movePosition(QTextCursor.End)
            self.setTextCursor(cursor)
            
            # 프롬프트 이후의 텍스트를 명령으로 추출
            full_text = self.toPlainText()
            lines = full_text.split('\n')
            last_line = lines[-1]
            
            if ' % ' in last_line:
                command = last_line.split(' % ', 1)[1].strip()
            else:
                command = last_line.strip()
            
            self.insertPlainText('\n')
            
            if command:
                if self.interactive_mode:
                    self.handle_interactive_command(command)
                else:
                    self.execute_command(command)
            else:
                self.show_prompt()
                
        elif key == Qt.Key_Backspace:
            # 프롬프트 이전으로는 백스페이스 불가
            cursor = self.textCursor()
            if hasattr(self, 'prompt_pos') and cursor.position() > self.prompt_pos:
                super().keyPressEvent(event)
        elif text and text.isprintable():
            super().keyPressEvent(event)
    
    def execute_command(self, command):
        """명령 실행"""
        import subprocess
        import os
        
        try:
            # cd 명령 특별 처리
            if command.startswith('cd '):
                path = command[3:].strip()
                if path == '~':
                    path = os.path.expanduser('~')
                elif not os.path.isabs(path):
                    path = os.path.join(os.getcwd(), path)
                
                if os.path.exists(path) and os.path.isdir(path):
                    os.chdir(path)
                    self.insertPlainText(f"Changed to: {os.getcwd()}\n")
                else:
                    self.insertPlainText(f"cd: {path}: No such file or directory\n")
            # 파이썬 인터랙티브 세션 시작
            elif command in ['python', 'python3']:
                self.start_interactive_session('python')
                return
            # 다른 인터랙티브 프로그램들
            elif command in ['node', 'nodejs']:
                self.start_interactive_session('node')
                return
            elif command in ['irb']:
                self.start_interactive_session('ruby')
                return
            else:
                # 다른 명령들 실행
                result = subprocess.run(
                    command, 
                    shell=True, 
                    capture_output=True, 
                    text=True, 
                    cwd=os.getcwd()
                )
                
                if result.stdout:
                    self.insertPlainText(result.stdout)
                if result.stderr:
                    self.insertPlainText(result.stderr)
                    
        except Exception as e:
            self.insertPlainText(f"Error: {str(e)}\n")
        
        self.show_prompt()
    
    def start_interactive_session(self, mode):
        """인터랙티브 세션 시작"""
        import subprocess
        
        # 기존 프로세스가 있으면 종료
        if self.interactive_process:
            self.interactive_process.terminate()
            self.interactive_process = None
        
        self.interactive_mode = mode
        
        try:
            # 인터랙티브 프로세스 시작
            if mode == 'python':
                self.interactive_process = subprocess.Popen(
                    ['python3', '-i'],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1
                )
                self.insertPlainText(f"Python {subprocess.check_output(['python3', '--version']).decode().strip()} on darwin\\n")
                self.insertPlainText('Type \"help\", \"copyright\", \"credits\" or \"license\" for more information.\\n')
            elif mode == 'node':
                self.interactive_process = subprocess.Popen(
                    ['node'],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1
                )
                self.insertPlainText("Node.js interactive session started\\n")
                
        except Exception as e:
            self.insertPlainText(f"Failed to start {mode}: {str(e)}\\n")
            self.interactive_mode = None
            self.interactive_process = None
        
        self.show_prompt()
    
    def handle_interactive_command(self, command):
        """인터랙티브 모드에서 명령 처리"""
        if command in ['exit', 'quit', 'exit()']:
            self.exit_interactive_session()
            return
            
        if not self.interactive_process:
            self.insertPlainText("Interactive session not running\\n")
            self.exit_interactive_session()
            return
        
        try:
            # 명령을 프로세스에 전송
            self.interactive_process.stdin.write(command + '\\n')
            self.interactive_process.stdin.flush()
            
            # 간단한 출력 처리
            import time
            time.sleep(0.1)  # 짧은 대기
            
            # 프로세스가 살아있는지 확인
            if self.interactive_process.poll() is None:
                # 결과가 있을 경우에만 출력
                try:
                    output = self.interactive_process.stdout.readline()
                    while output:
                        self.insertPlainText(output)
                        output = self.interactive_process.stdout.readline()
                except:
                    pass
                    
        except Exception as e:
            self.insertPlainText(f"Error: {str(e)}\\n")
            self.exit_interactive_session()
            return
        
        self.show_prompt()
    
    def exit_interactive_session(self):
        """인터랙티브 세션 종료"""
        if self.interactive_process:
            self.interactive_process.terminate()
            self.interactive_process = None
        
        self.interactive_mode = None
        self.insertPlainText("\\n")
        self.show_prompt()
    
    def close_terminal(self):
        """터미널 종료"""
        if self.interactive_process:
            self.interactive_process.terminate()
            self.interactive_process = None
        pass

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
        self.analysis_results = {}  # 분석 결과 저장
        self.analyzed_files = set()  # 이미 분석된 파일들 추적

        # 프로젝트 폴더 설정
        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.project_folder = os.path.join(script_dir, "node_graphs")

        # 현재 작업 파일 경로 (노드 그래프용)
        self.current_graph_file = None

        self.init_ui()
        
    def init_ui(self):
        """UI 초기화"""
        self.setWindowTitle("파일 참조 분석기")
        self.setGeometry(100, 100, 800, 600)

        # 다크 테마 적용
        self.apply_dark_theme()

        # 메뉴바 설정
        self.create_menu_bar()

        # 중앙 위젯 설정
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # 메인 레이아웃
        main_layout = QVBoxLayout()

        # 탭 위젯 생성
        self.tab_widget = QTabWidget()

        # 첫 번째 탭: 노드 그래프 뷰 (좌우 분할)
        node_graph_tab = self.create_node_graph_tab()
        self.tab_widget.addTab(node_graph_tab, "노드 그래프")

        # 두 번째 탭: 파일 참조 분석
        self.analyzer_tab = self.create_analyzer_tab()
        self.tab_widget.addTab(self.analyzer_tab, "파일 참조 분석")

        # 메인 레이아웃에 탭 위젯 추가
        main_layout.addWidget(self.tab_widget)
        central_widget.setLayout(main_layout)

    def create_node_graph_tab(self):
        """노드 그래프 탭 생성 (좌: 그래프, 우: 파일 뷰어)"""
        # 컨테이너 위젯 생성 (여백 추가)
        container = QWidget()
        container.setStyleSheet("background-color: #404040;")  # 선택된 탭과 동일한 배경색
        container_layout = QVBoxLayout()
        container_layout.setContentsMargins(10, 10, 10, 10)  # 상하좌우 여백 10px

        # 수평 스플리터
        self.node_graph_splitter = QSplitter(Qt.Horizontal)

        # 좌측: 노드 그래프 뷰
        self.node_view = NodeGraphicsView()
        self.node_graph_splitter.addWidget(self.node_view)

        # 우측: 파일 뷰어 영역 (처음에는 안내 메시지)
        self.node_file_viewer = QWidget()
        viewer_layout = QVBoxLayout()
        viewer_layout.setContentsMargins(5, 5, 5, 5)

        default_label = QLabel("노드를 우클릭하여 'Connect File'을 선택하면\n파일 내용이 여기에 표시됩니다.")
        default_label.setAlignment(Qt.AlignCenter)
        default_label.setStyleSheet("color: gray; font-size: 14px;")
        viewer_layout.addWidget(default_label)

        self.node_file_viewer.setLayout(viewer_layout)
        self.node_graph_splitter.addWidget(self.node_file_viewer)

        # 스플리터 비율 설정 (60:40)
        self.node_graph_splitter.setSizes([600, 400])

        # 스플리터 핸들 스타일 설정 (더 명확하게)
        self.node_graph_splitter.setHandleWidth(5)
        self.node_graph_splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: #cccccc;
            }
            QSplitter::handle:hover {
                background-color: #999999;
            }
        """)

        container_layout.addWidget(self.node_graph_splitter)
        container.setLayout(container_layout)
        return container

    def open_file_viewer(self, node):
        """파일 뷰어를 우측 패널에 표시"""
        print(f"[DEBUG] open_file_viewer 호출됨: {node.name_text.toPlainText() if node else 'None'}")

        # 노드 그래프 탭으로 전환
        self.tab_widget.setCurrentIndex(0)

        # 기존 파일 뷰어가 있으면 자동 저장
        old_layout = self.node_file_viewer.layout()
        if old_layout:
            for i in range(old_layout.count()):
                item = old_layout.itemAt(i)
                widget = item.widget()
                if isinstance(widget, FileViewerWidget):
                    widget.save_content(silent=True)  # 조용히 자동 저장
                    break

            # 모든 자식 위젯 제거
            while old_layout.count():
                item = old_layout.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.hide()
                    widget.setParent(None)

        # 새 파일 뷰어 생성
        file_viewer = FileViewerWidget(node, self)

        # 레이아웃이 없으면 새로 생성
        if not old_layout:
            new_layout = QVBoxLayout()
            new_layout.setContentsMargins(5, 5, 5, 5)
            self.node_file_viewer.setLayout(new_layout)
            old_layout = new_layout

        # 새 위젯 추가
        old_layout.addWidget(file_viewer)
        print(f"[DEBUG] 파일 뷰어 표시 완료")

    def create_analyzer_tab(self):
        """파일 참조 분석 탭 생성"""
        tab_widget = QWidget()
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(10, 10, 10, 10)  # 상하좌우 여백 10px
        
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
        self.result_tree.setHeaderLabels(["파일 참조 관계 (재귀적 분석)", ""])
        self.result_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.result_tree.customContextMenuRequested.connect(self.show_tree_context_menu)
        font = self.result_tree.font()
        font.setPointSize(font.pointSize() + 1)
        self.result_tree.setFont(font)
        # 컬럼 너비 조정
        self.result_tree.setColumnWidth(0, 300)
        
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
        
        # 편집 모드 토글 버튼
        self.edit_button = QPushButton("✏️")
        self.edit_button.setToolTip("편집 모드 토글")
        self.edit_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                font-size: 12px;
                padding: 5px;
            }
            QPushButton:hover {
                background-color: #ddd;
                border-radius: 3px;
            }
        """)
        self.edit_button.setMaximumWidth(30)
        self.edit_button.setMaximumHeight(25)
        self.edit_button.clicked.connect(self.toggle_edit_mode)
        
        # 저장 버튼
        self.save_button = QPushButton("💾")
        self.save_button.setToolTip("파일 저장")
        self.save_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                font-size: 12px;
                padding: 5px;
            }
            QPushButton:hover {
                background-color: #ddd;
                border-radius: 3px;
            }
        """)
        self.save_button.setMaximumWidth(30)
        self.save_button.setMaximumHeight(25)
        self.save_button.clicked.connect(self.save_current_file)
        self.save_button.setVisible(False)  # 기본적으로 숨김
        
        title_layout.addWidget(self.file_title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.edit_button)
        title_layout.addWidget(self.save_button)
        title_layout.addWidget(self.fullscreen_button)
        title_bar.setLayout(title_layout)
        
        # 파일 에디터 (기본적으로 읽기 전용) - QTextEdit으로 변경해서 하이라이팅 지원
        from PySide2.QtWidgets import QTextEdit
        self.file_viewer = QTextEdit()
        self.file_viewer.setReadOnly(True)  # 기본적으로 읽기 전용
        self.file_viewer.setPlainText("파일을 선택하고 우클릭하여 'Edit'를 선택하면 파일 내용이 표시됩니다.")
        self.current_file_path = None  # 현재 열린 파일 경로
        self.is_editor_mode = False  # 편집 모드 여부
        # 에디터 스타일 설정
        self.file_viewer.setStyleSheet("""
            QTextEdit {
                font-family: 'SF Mono', 'Monaco', 'Menlo', monospace;
                font-size: 13px;
                background-color: #ffffff;
                color: #000000;
                border: 1px solid #ccc;
                selection-background-color: #3399ff;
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

        tab_widget.setLayout(main_layout)
        return tab_widget
    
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
            
            # 현재 파일 경로 설정
            self.current_file_path = file_path
            self.current_file = file_name
            self.file_title_label.setText(f"{file_name}")
            
            # 참조된 파일들 정보 가져오기
            references = set()
            if hasattr(self, 'analysis_results') and file_name in self.analysis_results:
                references = self.analysis_results[file_name]
            
            # 하이라이팅 적용 후 에디터에 표시
            if references:
                self.highlight_referenced_lines(content, references, file_name)
            else:
                self.file_viewer.setPlainText(content)
                
        except Exception as e:
            self.file_viewer.setPlainText(f"파일 읽기 오류: {str(e)}")
            self.current_file_path = None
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
        if item is None:
            return None
            
        item_text = item.text(0)
        
        # 최상위 아이템이거나 재귀 트리의 하위 파일인 경우
        if item.parent() is None:
            # 최상위 아이템 (분석된 파일)
            return item_text
        else:
            # 자식 아이템들 처리
            if item_text.startswith("→ "):
                # 참조 파일 형태: "→ filename" 또는 "→ filename (파일 없음)"
                filename = item_text[2:].replace(" (파일 없음)", "")
                # 경로가 포함된 경우 파일명만 추출
                if '/' in filename:
                    filename = filename.split('/')[-1]
                return filename
            elif item_text.startswith("    ↪ "):
                # 순환 참조 파일: "    ↪ filename (이미 분석됨)"
                filename = item_text[6:].replace(" (이미 분석됨)", "")
                return filename
            elif not item_text.startswith("참조 없음") and not item_text.startswith("→"):
                # 재귀 트리의 하위 파일명 (직접 파일명)
                return item_text
                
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
        self.analysis_results = {}
        self.analyzed_files = set()
        
        # 1단계: 검색 범위의 모든 파일 수집 및 매핑 생성
        self.build_file_mapping()
        
        # 2단계: 선택된 파일들부터 재귀적 분석 시작
        files_to_analyze = list(self.selected_files)
        
        while files_to_analyze:
            file_path = files_to_analyze.pop(0)
            
            # 이미 분석한 파일은 스킵
            if file_path in self.analyzed_files:
                continue
                
            # 파일 분석 및 트리 추가
            item = self.analyze_single_file_recursive(file_path)
            if item:
                self.result_tree.addTopLevelItem(item)
                
            # 참조된 존재하는 파일들을 분석 대상에 추가
            file_name = os.path.basename(file_path)
            if file_name in self.analysis_results:
                references = self.analysis_results[file_name]
                for status, ref_file in references:
                    if status == '존재':  # 존재하는 파일만 추가 분석
                        ref_path = self.find_file_path(ref_file.split('/')[-1])
                        if ref_path and ref_path not in self.analyzed_files:
                            files_to_analyze.append(ref_path)
            
        self.result_tree.expandAll()
    
    def analyze_single_file_recursive(self, file_path, depth=0, max_depth=5):
        """단일 파일을 재귀적으로 분석하여 트리 아이템 반환"""
        if depth > max_depth:  # 무한 재귀 방지
            return None
            
        file_name = os.path.basename(file_path)
        
        # 이미 분석한 파일은 스킵
        if file_path in self.analyzed_files:
            return None
            
        self.analyzed_files.add(file_path)
        references = self.find_references(file_path)
        
        # 분석 결과 저장
        self.analysis_results[file_name] = references
        
        # 트리 아이템 생성 (depth에 따라 색상 구분)
        item = QTreeWidgetItem([file_name, ""])
        
        # depth에 따른 색상 구분
        if depth == 0:
            # 최초 선택된 파일은 굵게
            item.setFont(0, QFont("", 10, QFont.Bold))
        elif depth == 1:
            # 1차 참조 파일은 파란색
            item.setForeground(0, QColor(0, 0, 255))
        elif depth == 2:
            # 2차 참조 파일은 초록색
            item.setForeground(0, QColor(0, 128, 0))
        else:
            # 3차 이상은 보라색
            item.setForeground(0, QColor(128, 0, 128))
        
        if references:
            for ref in references:
                if isinstance(ref, tuple):
                    status, ref_path = ref
                    if status == '존재':
                        child_item = QTreeWidgetItem([f"→ {ref_path}", ""])
                        
                        # 존재하는 파일인 경우 재귀적으로 분석
                        ref_filename = ref_path.split('/')[-1]
                        ref_full_path = self.find_file_path(ref_filename)
                        
                        if ref_full_path and ref_full_path not in self.analyzed_files and depth < max_depth:
                            sub_item = self.analyze_single_file_recursive(ref_full_path, depth + 1, max_depth)
                            if sub_item:
                                child_item.addChild(sub_item)
                        elif ref_full_path and ref_full_path in self.analyzed_files:
                            # 이미 분석된 파일은 참조만 표시
                            circular_item = QTreeWidgetItem([f"    ↪ {ref_filename} (이미 분석됨)", ""])
                            circular_item.setForeground(0, QColor(100, 100, 100))  # 회색으로 표시
                            child_item.addChild(circular_item)
                        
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
            
        return item
    
    
    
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

    def apply_dark_theme(self):
        """다크 테마 적용"""
        dark_stylesheet = """
            QMainWindow, QWidget {
                background-color: #2b2b2b;
                color: #d4d4d4;
            }

            QMenuBar {
                background-color: #3c3c3c;
                color: #d4d4d4;
                border-bottom: 1px solid #555;
            }

            QMenuBar::item {
                background-color: transparent;
                padding: 4px 12px;
            }

            QMenuBar::item:selected {
                background-color: #094771;
            }

            QMenu {
                background-color: #3c3c3c;
                color: #d4d4d4;
                border: 1px solid #555;
            }

            QMenu::item:selected {
                background-color: #094771;
            }

            QTabWidget::pane {
                border: none;
                background-color: #404040;
            }

            QTabBar::tab {
                background-color: #353535;
                color: #d4d4d4;
                padding: 8px 16px;
                border: 1px solid #666;
                border-bottom: 1px solid #555;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }

            QTabBar::tab:selected {
                background-color: #404040;
                border-bottom: 1px solid #404040;
            }

            QTabBar::tab:!selected {
                margin-top: 2px;
            }

            QPushButton {
                background-color: #3c3c3c;
                color: #d4d4d4;
                border: 1px solid #555;
                padding: 5px 15px;
                border-radius: 3px;
            }

            QPushButton:hover {
                background-color: #094771;
            }

            QPushButton:pressed {
                background-color: #063a5f;
            }

            QTextEdit, QPlainTextEdit {
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #555;
                selection-background-color: #264f78;
            }

            QTreeWidget {
                background-color: #252526;
                color: #d4d4d4;
                border: 1px solid #555;
                alternate-background-color: #2a2a2a;
            }

            QTreeWidget::item:selected {
                background-color: #094771;
            }

            QTreeWidget::item:hover {
                background-color: #2a373e;
            }

            QLabel {
                color: #d4d4d4;
            }

            QSplitter::handle {
                background-color: #555;
            }

            QScrollBar:vertical {
                background-color: #2b2b2b;
                width: 14px;
                border: none;
            }

            QScrollBar::handle:vertical {
                background-color: #555;
                min-height: 20px;
                border-radius: 7px;
            }

            QScrollBar::handle:vertical:hover {
                background-color: #666;
            }

            QScrollBar:horizontal {
                background-color: #2b2b2b;
                height: 14px;
                border: none;
            }

            QScrollBar::handle:horizontal {
                background-color: #555;
                min-width: 20px;
                border-radius: 7px;
            }

            QScrollBar::handle:horizontal:hover {
                background-color: #666;
            }

            QScrollBar::add-line, QScrollBar::sub-line {
                border: none;
                background: none;
            }
        """
        self.setStyleSheet(dark_stylesheet)

    def create_menu_bar(self):
        """메뉴바 생성"""
        menubar = self.menuBar()

        # 파일 메뉴
        file_menu = menubar.addMenu('File')

        # New File 액션
        new_file_action = QAction('New File', self)
        new_file_action.setShortcut('Ctrl+N')
        new_file_action.setStatusTip('새 파일을 만듭니다')
        new_file_action.triggered.connect(self.new_file)
        file_menu.addAction(new_file_action)

        file_menu.addSeparator()

        # Open 액션
        open_action = QAction('Open', self)
        open_action.setShortcut('Ctrl+O')
        open_action.setStatusTip('파일을 엽니다')
        open_action.triggered.connect(self.open_file)
        file_menu.addAction(open_action)

        file_menu.addSeparator()

        # Save 액션
        save_action = QAction('Save', self)
        save_action.setShortcut('Ctrl+S')
        save_action.setStatusTip('현재 파일을 저장합니다')
        save_action.triggered.connect(self.save_current_file)
        file_menu.addAction(save_action)

        # Save As 액션
        save_as_action = QAction('Save As', self)
        save_as_action.setShortcut('Ctrl+Shift+S')
        save_as_action.setStatusTip('다른 이름으로 저장합니다')
        save_as_action.triggered.connect(self.save_as_file)
        file_menu.addAction(save_as_action)

        # 편집 메뉴
        edit_menu = menubar.addMenu('편집')

        # 편집 모드 토글 액션
        toggle_edit_action = QAction('편집 모드 토글', self)
        toggle_edit_action.setShortcut('Ctrl+E')
        toggle_edit_action.setStatusTip('편집 모드를 토글합니다')
        toggle_edit_action.triggered.connect(self.toggle_edit_mode)
        edit_menu.addAction(toggle_edit_action)

    def toggle_edit_mode(self):
        """편집 모드 토글"""
        self.is_editor_mode = not self.is_editor_mode
        self.file_viewer.setReadOnly(not self.is_editor_mode)
        
        # 편집 모드에 따라 버튼 표시/숨김
        if self.is_editor_mode:
            self.save_button.setVisible(True)
            self.edit_button.setText("🔒")  # 잠금 아이콘으로 변경
            self.edit_button.setToolTip("읽기 전용 모드로 전환")
            # 에디터 배경색을 편집 가능하게 변경
            self.file_viewer.setStyleSheet("""
                QTextEdit {
                    font-family: 'SF Mono', 'Monaco', 'Menlo', monospace;
                    font-size: 13px;
                    background-color: #fffff8;
                    color: #000000;
                    border: 1px solid #ccc;
                    selection-background-color: #3399ff;
                }
            """)
        else:
            self.save_button.setVisible(False)
            self.edit_button.setText("✏️")  # 편집 아이콘으로 변경
            self.edit_button.setToolTip("편집 모드로 전환")
            # 에디터 배경색을 읽기 전용으로 변경
            self.file_viewer.setStyleSheet("""
                QTextEdit {
                    font-family: 'SF Mono', 'Monaco', 'Menlo', monospace;
                    font-size: 13px;
                    background-color: #ffffff;
                    color: #000000;
                    border: 1px solid #ccc;
                    selection-background-color: #3399ff;
                }
            """)
    
    def new_file(self):
        """새 노드 그래프 시작 (저장 확인 후 빈 탭)"""
        from PySide2.QtWidgets import QMessageBox

        # 노드 그래프 탭으로 전환
        self.tab_widget.setCurrentIndex(0)

        # 현재 씬에 노드가 있는지 확인
        has_nodes = False
        for item in self.node_view.scene.items():
            if isinstance(item, FileNode):
                has_nodes = True
                break

        # 노드가 있으면 저장 여부 확인
        if has_nodes:
            reply = QMessageBox.question(
                self,
                "저장 확인",
                "현재 작업 중인 노드 그래프를 저장하시겠습니까?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel
            )

            if reply == QMessageBox.Yes:
                # 저장
                self.save_current_file()
            elif reply == QMessageBox.Cancel:
                # 취소
                return

        # 기존 노드와 화살표 모두 제거 (빈 탭)
        for item in list(self.node_view.scene.items()):
            if isinstance(item, (FileNode, Arrow)):
                self.node_view.scene.removeItem(item)

        # 현재 파일 경로 초기화
        self.current_graph_file = None

        # 에딧창 비우기
        old_layout = self.node_file_viewer.layout()
        if old_layout:
            while old_layout.count():
                item = old_layout.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.hide()
                    widget.setParent(None)

        # 씬을 중앙으로 이동
        self.node_view.centerOn(0, 0)

    def open_file(self):
        """파일 열기 다이얼로그"""
        # 현재 탭이 노드 그래프 탭인지 확인
        current_tab_index = self.tab_widget.currentIndex()

        if current_tab_index == 0:  # 노드 그래프 탭
            # 프로젝트 폴더를 기본 경로로 사용 (폴더가 없으면 홈 디렉토리)
            default_path = self.project_folder if os.path.exists(self.project_folder) else os.path.expanduser("~")

            file_path, _ = QFileDialog.getOpenFileName(
                self, "노드 그래프 열기", default_path,
                "Node Graph Files (*.ngraph);;JSON Files (*.json);;All Files (*)"
            )

            if file_path:
                try:
                    self.node_view.load_from_file(file_path)
                    self.current_graph_file = file_path
                    from PySide2.QtWidgets import QMessageBox
                    QMessageBox.information(self, "불러오기 완료", f"노드 그래프를 불러왔습니다:\n{file_path}")
                except Exception as e:
                    from PySide2.QtWidgets import QMessageBox
                    QMessageBox.critical(self, "열기 오류", f"파일 열기 중 오류가 발생했습니다:\n{str(e)}")
        else:  # 기타 탭
            file_path, _ = QFileDialog.getOpenFileName(
                self, "파일 열기", os.path.expanduser("~"),
                "모든 파일 (*);; Python (*.py);; Shell (*.sh *.bash);; YAML (*.yaml *.yml);; JSON (*.json)"
            )

            if file_path:
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()

                    # 새 탭의 에디터에 파일 내용 표시
                    # TODO: 새 탭에 에디터 추가 후 구현
                    from PySide2.QtWidgets import QMessageBox
                    QMessageBox.information(self, "알림", f"파일 열기 기능은 아직 구현 중입니다:\n{file_path}")

                except Exception as e:
                    from PySide2.QtWidgets import QMessageBox
                    QMessageBox.critical(self, "열기 오류", f"파일 열기 중 오류가 발생했습니다:\n{str(e)}")

    def save_current_file(self):
        """현재 파일 저장"""
        # 현재 탭이 노드 그래프 탭인지 확인
        current_tab_index = self.tab_widget.currentIndex()

        if current_tab_index == 0:  # 노드 그래프 탭
            # 먼저 현재 에딧창의 내용을 자동 저장
            old_layout = self.node_file_viewer.layout()
            if old_layout:
                for i in range(old_layout.count()):
                    item = old_layout.itemAt(i)
                    widget = item.widget()
                    if isinstance(widget, FileViewerWidget):
                        widget.save_content(silent=True)
                        break

            if not self.current_graph_file:
                # 파일이 선택되지 않은 경우 Save As 다이얼로그 표시
                self.save_as_file()
                return

            try:
                self.node_view.save_to_file(self.current_graph_file)
                from PySide2.QtWidgets import QMessageBox
                QMessageBox.information(self, "저장 완료", f"노드 그래프가 저장되었습니다:\n{self.current_graph_file}")

            except Exception as e:
                from PySide2.QtWidgets import QMessageBox
                QMessageBox.critical(self, "저장 오류", f"파일 저장 중 오류가 발생했습니다:\n{str(e)}")
        else:  # 기타 탭
            if not self.current_file_path:
                # 파일이 선택되지 않은 경우 Save As 다이얼로그 표시
                self.save_as_file()
                return

            try:
                # 파일 내용 저장 - HTML이 설정된 경우 원본 텍스트로 변환
                if hasattr(self.file_viewer, 'toPlainText'):
                    content = self.file_viewer.toPlainText()
                else:
                    content = self.file_viewer.document().toPlainText()
                with open(self.current_file_path, 'w', encoding='utf-8') as f:
                    f.write(content)

                from PySide2.QtWidgets import QMessageBox
                QMessageBox.information(self, "저장 완료", f"파일이 저장되었습니다:\n{self.current_file_path}")

            except Exception as e:
                from PySide2.QtWidgets import QMessageBox
                QMessageBox.critical(self, "저장 오류", f"파일 저장 중 오류가 발생했습니다:\n{str(e)}")

    def save_as_file(self):
        """다른 이름으로 저장"""
        # 현재 탭이 노드 그래프 탭인지 확인
        current_tab_index = self.tab_widget.currentIndex()

        if current_tab_index == 0:  # 노드 그래프 탭
            # 먼저 현재 에딧창의 내용을 자동 저장
            old_layout = self.node_file_viewer.layout()
            if old_layout:
                for i in range(old_layout.count()):
                    item = old_layout.itemAt(i)
                    widget = item.widget()
                    if isinstance(widget, FileViewerWidget):
                        widget.save_content(silent=True)
                        break

            # 프로젝트 폴더가 없으면 생성
            if not os.path.exists(self.project_folder):
                os.makedirs(self.project_folder)

            # 프로젝트 폴더를 기본 경로로 사용
            file_path, _ = QFileDialog.getSaveFileName(
                self, "노드 그래프 다른 이름으로 저장", self.project_folder,
                "Node Graph Files (*.ngraph);;JSON Files (*.json);;All Files (*)"
            )

            if file_path:
                try:
                    self.node_view.save_to_file(file_path)
                    self.current_graph_file = file_path
                    from PySide2.QtWidgets import QMessageBox
                    QMessageBox.information(self, "저장 완료", f"노드 그래프가 저장되었습니다:\n{file_path}")

                except Exception as e:
                    from PySide2.QtWidgets import QMessageBox
                    QMessageBox.critical(self, "저장 오류", f"파일 저장 중 오류가 발생했습니다:\n{str(e)}")
        else:  # 기타 탭
            file_path, _ = QFileDialog.getSaveFileName(
                self, "다른 이름으로 저장", os.path.expanduser("~"),
                "모든 파일 (*);; Python (*.py);; Shell (*.sh *.bash);; YAML (*.yaml *.yml);; JSON (*.json)"
            )

            if file_path:
                try:
                    # 파일 내용 저장
                    if hasattr(self.file_viewer, 'toPlainText'):
                        content = self.file_viewer.toPlainText()
                    else:
                        content = self.file_viewer.document().toPlainText()
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(content)

                    # 현재 파일 경로 업데이트
                    self.current_file_path = file_path
                    self.file_title_label.setText(os.path.basename(file_path))

                    from PySide2.QtWidgets import QMessageBox
                    QMessageBox.information(self, "저장 완료", f"파일이 저장되었습니다:\n{file_path}")

                except Exception as e:
                    from PySide2.QtWidgets import QMessageBox
                    QMessageBox.critical(self, "저장 오류", f"파일 저장 중 오류가 발생했습니다:\n{str(e)}")
    
    def highlight_referenced_lines(self, content, references, current_filename):
        """참조된 파일들의 라인을 하이라이트"""
        if not references:
            self.file_viewer.setPlainText(content)
            return
        
        # 참조된 파일명들 추출
        ref_files = set()
        for status, ref_file in references:
            if '/' in ref_file:
                filename = ref_file.split('/')[-1]
            else:
                filename = ref_file
            ref_files.add(filename)
        
        # HTML 형태로 하이라이팅 적용
        lines = content.split('\n')
        highlighted_lines = []
        
        # 존재하는 파일과 존재하지 않는 파일 분류
        existing_files = set()
        missing_files = set()
        for status, ref_file in references:
            if '/' in ref_file:
                filename = ref_file.split('/')[-1]
            else:
                filename = ref_file
            if status == '존재':
                existing_files.add(filename)
            else:  # '없음'
                missing_files.add(filename)
        
        for line in lines:
            line_has_reference = False
            line_has_missing_reference = False
            highlighted_line = line
            
            # 존재하는 파일 참조 확인
            for ref_file in existing_files:
                if ref_file in line:
                    if self.is_valid_reference_in_line(line, ref_file, current_filename):
                        line_has_reference = True
                        # 존재하는 파일은 노란색 배경
                        highlighted_line = highlighted_line.replace(
                            ref_file, 
                            f'<span style="background-color: #ffeb3b; color: #000000; font-weight: bold;">{ref_file}</span>'
                        )
            
            # 존재하지 않는 파일 참조 확인
            for ref_file in missing_files:
                if ref_file in line:
                    if self.is_valid_reference_in_line(line, ref_file, current_filename):
                        line_has_missing_reference = True
                        # 존재하지 않는 파일은 빨간색 배경
                        highlighted_line = highlighted_line.replace(
                            ref_file, 
                            f'<span style="background-color: #f8d7da; color: #721c24; font-weight: bold; text-decoration: line-through;">{ref_file}</span>'
                        )
            
            # 라인 배경 설정
            if line_has_reference:
                # 존재하는 파일 참조가 있는 라인: 연한 노란색 배경
                highlighted_line = f'<div style="background-color: #fff3cd; padding: 2px 0;">{highlighted_line}</div>'
            elif line_has_missing_reference:
                # 존재하지 않는 파일 참조가 있는 라인: 연한 빨간색 배경
                highlighted_line = f'<div style="background-color: #f8d7da; padding: 2px 0;">{highlighted_line}</div>'
            else:
                highlighted_line = f'<div>{highlighted_line}</div>'
                
            highlighted_lines.append(highlighted_line)
        
        # HTML로 설정
        html_content = '<pre style="margin: 0; font-family: monospace;">' + '\n'.join(highlighted_lines) + '</pre>'
        self.file_viewer.setHtml(html_content)
    
    def is_valid_reference_in_line(self, line, ref_file, current_filename):
        """라인에서 참조가 유효한지 검증"""
        import re
        
        # 자기 자신을 참조하는 경우 제외
        if ref_file == current_filename:
            return False
        
        # 주석인 경우 제외
        if line.strip().startswith('#') or line.strip().startswith('//'):
            return False
        
        # 문자열이나 경로 형태로 참조되는 경우 확인
        patterns = [
            fr'\b{re.escape(ref_file)}\b',  # 단어 경계로 구분된 파일명
            fr'["\'].*{re.escape(ref_file)}.*["\']',  # 따옴표 내의 파일명
            fr'import.*{re.escape(ref_file)}',  # import 문
            fr'from.*{re.escape(ref_file)}',  # from import 문
            fr'include.*{re.escape(ref_file)}',  # include 문
            fr'require.*{re.escape(ref_file)}',  # require 문
        ]
        
        for pattern in patterns:
            if re.search(pattern, line, re.IGNORECASE):
                return True
        
        return False
    


def main():
    app = QApplication(sys.argv)
    
    analyzer = FileReferenceAnalyzer()
    analyzer.show()
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()