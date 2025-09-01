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
                               QTextEdit, QSplitter, QTabWidget, QGraphicsView, 
                               QGraphicsScene, QGraphicsEllipseItem, QGraphicsTextItem,
                               QGraphicsLineItem, QGraphicsItem, QGraphicsRectItem,
                               QMenu, QAction, QDialog, QScrollArea)
from PySide2.QtCore import Qt, QPointF, QRectF
from PySide2.QtGui import QColor, QBrush, QPen, QFont, QPainter, QPainterPath, QWheelEvent


class ZoomableGraphicsView(QGraphicsView):
    """마우스 기반 확대/축소 및 드래그를 지원하는 그래프 뷰"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setRenderHint(QPainter.Antialiasing)
        
        # 확대/축소 비율 제한
        self.min_scale = 0.1
        self.max_scale = 5.0
        
        # 마우스 드래그를 위한 변수들
        self.last_mouse_pos = None
        self.is_dragging = False
    
    def wheelEvent(self, event):
        """마우스 휠 확대/축소 처리"""
        # 각도 델타로 확대/축소 방향 확인
        angle_delta = event.angleDelta().y()
        
        if angle_delta != 0:
            # 마우스 휠: 위로 굴리면 확대, 아래로 굴리면 축소
            if angle_delta > 0:
                scale_factor = 1.15  # 확대
            else:
                scale_factor = 1.0 / 1.15  # 축소
            
            # 현재 변환 행렬 확인
            current_scale = self.transform().m11()
            new_scale = current_scale * scale_factor
            
            # 확대/축소 비율 제한
            if self.min_scale <= new_scale <= self.max_scale:
                self.scale(scale_factor, scale_factor)
        else:
            # 일반 스크롤
            super().wheelEvent(event)
    
    def mousePressEvent(self, event):
        """마우스 누르기 이벤트"""
        if event.button() == Qt.LeftButton:
            self.last_mouse_pos = event.pos()
            self.is_dragging = True
            self.setDragMode(QGraphicsView.NoDrag)  # 기본 드래그 모드 비활성화
        else:
            super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """마우스 움직임 이벤트"""
        if self.is_dragging and self.last_mouse_pos is not None:
            # 이동량 계산
            delta = event.pos() - self.last_mouse_pos
            
            # 스크롤바를 통한 화면 이동
            h_scroll = self.horizontalScrollBar()
            v_scroll = self.verticalScrollBar()
            
            h_scroll.setValue(h_scroll.value() - delta.x())
            v_scroll.setValue(v_scroll.value() - delta.y())
            
            self.last_mouse_pos = event.pos()
        else:
            super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event):
        """마우스 놓기 이벤트"""
        if event.button() == Qt.LeftButton:
            self.is_dragging = False
            self.last_mouse_pos = None
            self.setDragMode(QGraphicsView.RubberBandDrag)  # 기본 드래그 모드 복원
        else:
            super().mouseReleaseEvent(event)
    
    def zoom_in(self):
        """확대"""
        current_scale = self.transform().m11()
        if current_scale < self.max_scale:
            self.scale(1.25, 1.25)
    
    def zoom_out(self):
        """축소"""
        current_scale = self.transform().m11()
        if current_scale > self.min_scale:
            self.scale(0.8, 0.8)
    
    def reset_zoom(self):
        """전체 보기"""
        if self.scene():
            self.fitInView(self.scene().sceneRect(), Qt.KeepAspectRatio)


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


class FileNode(QGraphicsItem):
    """파일을 나타내는 둥근 모서리 직사각형 노드"""
    def __init__(self, filename, x, y, exists=True, file_path=None):
        super().__init__()
        self.filename = filename
        self.file_path = file_path  # 전체 파일 경로
        self.exists = exists
        self.width = 180
        self.height = 60
        self.corner_radius = 10
        
        # 노드 위치 설정
        self.setPos(x, y)
        
        # 드래그 가능하게 설정
        self.setFlag(QGraphicsItem.ItemIsMovable)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges)
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        
        # 노드를 연결선보다 위에 표시
        self.setZValue(1)
        
        # 컨텍스트 메뉴 활성화
        self.setAcceptedMouseButtons(Qt.LeftButton | Qt.RightButton)
        
        # 연결된 엣지들 저장
        self.edges = []
    
    def boundingRect(self):
        """노드의 경계 사각형 반환"""
        return QRectF(0, 0, self.width, self.height)
    
    def paint(self, painter, option, widget):
        """노드 그리기"""
        # 둥근 모서리 직사각형 경로 생성
        path = QPainterPath()
        path.addRoundedRect(self.boundingRect(), self.corner_radius, self.corner_radius)
        
        # 노드 스타일 설정
        if self.exists:
            brush = QBrush(QColor(173, 216, 230))  # 연한 파란색
            pen = QPen(QColor(0, 100, 200), 2)
        else:
            brush = QBrush(QColor(220, 220, 220))  # 회색
            pen = QPen(QColor(128, 128, 128), 2)
        
        # 선택된 상태이면 테두리 강조
        if self.isSelected():
            pen.setWidth(3)
            pen.setColor(QColor(255, 0, 0))
        
        painter.setBrush(brush)
        painter.setPen(pen)
        painter.drawPath(path)
        
        # 파일명만 추출 (경로 정보 제외)
        display_filename = os.path.basename(self.filename)
        folder_path = ""
        
        if self.file_path:
            # 검색 범위 기준으로 상대 경로 계산
            from pathlib import Path
            path_obj = Path(self.file_path)
            parent_path = path_obj.parent
            if parent_path.name != '.' and str(parent_path) != '.':
                folder_path = str(parent_path)
        
        # 파일명 그리기 (크고 볼드)
        painter.setPen(QPen(QColor(0, 0, 0)))
        title_font = QFont()
        title_font.setPointSize(12)
        title_font.setBold(True)
        painter.setFont(title_font)
        
        # 파일명 영역
        title_rect = QRectF(8, 8, self.width - 16, 25)
        painter.drawText(title_rect, Qt.AlignCenter, display_filename)
        
        # 폴더 경로 그리기 (작고 일반체)
        if folder_path and folder_path != ".":
            painter.setPen(QPen(QColor(100, 100, 100)))  # 회색
            path_font = QFont()
            path_font.setPointSize(8)
            path_font.setBold(False)
            painter.setFont(path_font)
            
            # 경로가 너무 길면 줄임
            if len(folder_path) > 20:
                folder_path = "..." + folder_path[-17:]
            
            path_rect = QRectF(8, 35, self.width - 16, 15)
            painter.drawText(path_rect, Qt.AlignCenter, folder_path)
    
    def add_edge(self, edge):
        """연결된 엣지 추가"""
        self.edges.append(edge)
    
    def itemChange(self, change, value):
        """노드가 움직일 때 연결된 엣지들도 업데이트"""
        if change == QGraphicsItem.ItemPositionChange:
            for edge in self.edges:
                edge.adjust()
        return super().itemChange(change, value)
    
    def mousePressEvent(self, event):
        """마우스 클릭 이벤트"""
        if event.button() == Qt.RightButton:
            self.show_context_menu(event)
        else:
            super().mousePressEvent(event)
    
    def show_context_menu(self, event):
        """컨텍스트 메뉴 표시"""
        menu = QMenu()
        
        # 파일 정보 메뉴
        action_info = QAction("파일 정보", menu)
        action_info.triggered.connect(self.show_file_info)
        
        # 다른 메뉴 아이템들 (추후 구현)
        action_open = QAction("파일 열기", menu)
        action_explore = QAction("폴더에서 보기", menu)
        
        menu.addAction(action_info)
        menu.addSeparator()
        menu.addAction(action_open)
        menu.addAction(action_explore)
        
        # 메뉴 표시
        menu.exec_(event.screenPos())
    
    def show_file_info(self):
        """파일 정보 다이얼로그 표시"""
        dialog = FileInfoDialog(
            filename=self.filename,
            file_path=self.file_path,
            exists=self.exists,
            parent=None
        )
        dialog.exec_()
    
    def get_center_point(self):
        """노드 중심점 반환"""
        return self.pos() + QPointF(self.width / 2, self.height / 2)


class FileEdge(QGraphicsLineItem):
    """파일 간의 참조 관계를 나타내는 엣지"""
    def __init__(self, source_node, dest_node):
        super().__init__()
        self.source_node = source_node
        self.dest_node = dest_node
        
        # 화살표 스타일 설정
        self.setPen(QPen(QColor(100, 100, 100), 2))
        
        # 연결선을 노드보다 뒤에 표시
        self.setZValue(0)
        
        # 노드들에 이 엣지 등록
        source_node.add_edge(self)
        dest_node.add_edge(self)
        
        self.adjust()
    
    def adjust(self):
        """노드 위치에 맞춰 엣지 위치 조정"""
        if not self.source_node or not self.dest_node:
            return
        
        # 노드 중심점 계산
        source_center = self.source_node.get_center_point()
        dest_center = self.dest_node.get_center_point()
        
        # 선 그리기
        self.setLine(source_center.x(), source_center.y(), 
                    dest_center.x(), dest_center.y())


class FileReferenceAnalyzer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.selected_files = []  # 분석할 파일들
        self.search_root = None   # 파일 검색 범위 (상위 폴더)
        self.all_files = {}       # 파일명 -> 경로 매핑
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
        self.file_label = QLabel("선택된 파일이 없습니다")
        
        file_layout.addWidget(self.file_button)
        file_layout.addWidget(self.file_label)
        file_layout.addStretch()
        
        # 검색 범위 섹션
        search_layout = QHBoxLayout()
        self.search_button = QPushButton("파일 검색 범위 설정")
        self.search_button.clicked.connect(self.select_search_root)
        self.search_label = QLabel("검색 범위가 설정되지 않았습니다")
        
        search_layout.addWidget(self.search_button)
        search_layout.addWidget(self.search_label)
        search_layout.addStretch()
        
        # 분석 버튼
        self.analyze_button = QPushButton("분석 시작")
        self.analyze_button.clicked.connect(self.analyze_references)
        self.analyze_button.setEnabled(False)
        
        # 탭 위젯으로 트리뷰와 그래프뷰 분리
        self.tab_widget = QTabWidget()
        
        # 트리 뷰 탭
        tree_widget = QWidget()
        tree_layout = QVBoxLayout()
        self.result_tree = QTreeWidget()
        self.result_tree.setHeaderLabels(["파일명", "참조하는 파일들"])
        tree_layout.addWidget(self.result_tree)
        tree_widget.setLayout(tree_layout)
        
        # 그래프 뷰 탭
        graph_widget = QWidget()
        graph_layout = QVBoxLayout()
        
        # 그래프 뷰 컨트롤 버튼들 (작게)
        graph_controls = QHBoxLayout()
        zoom_in_btn = QPushButton("+")
        zoom_out_btn = QPushButton("-")
        reset_zoom_btn = QPushButton("전체")
        
        # 버튼 크기 설정
        for btn in [zoom_in_btn, zoom_out_btn]:
            btn.setMaximumWidth(40)
            btn.setMaximumHeight(30)
        
        # '전체' 버튼은 텍스트가 잘리지 않도록 더 크게
        reset_zoom_btn.setMaximumWidth(60)
        reset_zoom_btn.setMaximumHeight(30)
        
        self.graph_view = ZoomableGraphicsView()
        self.graph_scene = QGraphicsScene()
        self.graph_view.setScene(self.graph_scene)
        
        zoom_in_btn.clicked.connect(self.graph_view.zoom_in)
        zoom_out_btn.clicked.connect(self.graph_view.zoom_out)
        reset_zoom_btn.clicked.connect(self.graph_view.reset_zoom)
        
        graph_controls.addWidget(QLabel("확대/축소:"))
        graph_controls.addWidget(zoom_in_btn)
        graph_controls.addWidget(zoom_out_btn)
        graph_controls.addWidget(reset_zoom_btn)
        graph_controls.addStretch()
        
        graph_layout.addLayout(graph_controls)
        graph_layout.addWidget(self.graph_view)
        graph_widget.setLayout(graph_layout)
        
        # 탭 추가
        self.tab_widget.addTab(tree_widget, "트리 뷰")
        self.tab_widget.addTab(graph_widget, "그래프 뷰")
        
        # 레이아웃 구성
        main_layout.addLayout(file_layout)
        main_layout.addLayout(search_layout)
        main_layout.addWidget(self.analyze_button)
        main_layout.addWidget(self.tab_widget)
        
        central_widget.setLayout(main_layout)
        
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
            self.check_ready_to_analyze()
            
    def select_search_root(self):
        """파일 검색 범위 설정 다이얼로그"""
        folder_path = QFileDialog.getExistingDirectory(
            self, "파일 검색 범위 선택 (상위 폴더)", os.path.expanduser("~")
        )
        
        if folder_path:
            self.search_root = folder_path
            self.search_label.setText(f"검색 범위: {folder_path}")
            self.check_ready_to_analyze()
    
    def check_ready_to_analyze(self):
        """분석 준비 상태 확인"""
        ready = bool(self.selected_files and self.search_root)
        self.analyze_button.setEnabled(ready)
            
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
        
        # 3단계: 그래프 뷰 업데이트
        self.update_graph_view()
    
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
    
    def update_graph_view(self):
        """그래프 뷰 업데이트"""
        self.graph_scene.clear()
        
        # 파일별 참조 관계 수집
        file_references = {}
        
        # 트리에서 참조 관계 정보 추출
        for i in range(self.result_tree.topLevelItemCount()):
            parent_item = self.result_tree.topLevelItem(i)
            parent_file = parent_item.text(0)
            references = []
            
            for j in range(parent_item.childCount()):
                child_item = parent_item.child(j)
                ref_text = child_item.text(0)
                if ref_text != "참조 없음" and ref_text.startswith("→ "):
                    ref_file = ref_text[2:].replace(" (파일 없음)", "")
                    exists = "(파일 없음)" not in ref_text
                    references.append((ref_file, exists))
            
            file_references[parent_file] = references
        
        # 노드 생성 및 위치 설정
        nodes = {}
        all_files = set(file_references.keys())
        
        # 참조되는 파일들도 추가
        for refs in file_references.values():
            for ref_file, _ in refs:
                all_files.add(ref_file)
        
        # 원형 배치로 노드 위치 계산
        import math
        center_x, center_y = 400, 300
        radius = 200
        angle_step = 2 * math.pi / len(all_files) if all_files else 0
        
        for i, filename in enumerate(all_files):
            angle = i * angle_step
            x = center_x + radius * math.cos(angle)
            y = center_y + radius * math.sin(angle)
            
            # 선택된 파일인지 확인
            is_selected = any(os.path.basename(f) == filename for f in self.selected_files)
            
            # 파일 경로 찾기
            file_path = None
            exists = True
            
            # 실제 파일인 경우 경로 찾기
            if filename in self.all_files:
                if isinstance(self.all_files[filename], list):
                    file_path = self.all_files[filename][0]  # 첫 번째 경로 사용
                else:
                    file_path = self.all_files[filename]
            else:
                # 존재하지 않는 파일의 경우
                exists = False
                for refs in file_references.values():
                    for ref_file, ref_exists in refs:
                        if ref_file == filename:
                            exists = ref_exists
                            break
            
            # 노드 생성 (파일 경로 정보 포함)
            node = FileNode(filename, x, y, exists, file_path)
            
            # 선택된 파일은 다른 색상으로 표시하기 위해 선택 상태로 설정
            if is_selected:
                node.setSelected(True)
            
            nodes[filename] = node
            self.graph_scene.addItem(node)
        
        # 엣지 생성
        for source_file, references in file_references.items():
            if source_file in nodes:
                for ref_file, exists in references:
                    if ref_file in nodes:
                        edge = FileEdge(nodes[source_file], nodes[ref_file])
                        
                        # 존재하지 않는 파일로의 연결은 점선으로
                        if not exists:
                            pen = QPen(QColor(128, 128, 128), 2)
                            pen.setStyle(Qt.DashLine)
                            edge.setPen(pen)
                        
                        self.graph_scene.addItem(edge)
        
        # 뷰 영역 조정
        self.graph_scene.setSceneRect(self.graph_scene.itemsBoundingRect())
        self.graph_view.fitInView(self.graph_scene.sceneRect(), Qt.KeepAspectRatio)
    
    def zoom_in(self):
        """그래프 뷰 확대"""
        self.graph_view.scale(1.25, 1.25)
    
    def zoom_out(self):
        """그래프 뷰 축소"""
        self.graph_view.scale(0.8, 0.8)
    
    def reset_zoom(self):
        """그래프 뷰 전체 보기"""
        self.graph_view.fitInView(self.graph_scene.sceneRect(), Qt.KeepAspectRatio)
    
    def graph_wheel_event(self, event):
        """마우스 휠로 확대/축소"""
        if event.modifiers() == Qt.ControlModifier:
            # Ctrl + 휠: 확대/축소
            if event.angleDelta().y() > 0:
                self.zoom_in()
            else:
                self.zoom_out()
        else:
            # 일반 휠: 기본 스크롤 동작
            QGraphicsView.wheelEvent(self.graph_view, event)
    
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
        filename_positions = []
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