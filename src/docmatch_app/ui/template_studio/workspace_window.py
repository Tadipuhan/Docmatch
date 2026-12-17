"""Unified workspace foundation: shared PDF preview and read-only tool context."""
from PySide6.QtCore import Qt, QTimer, QSize, Signal, QPoint, QSettings
from PySide6.QtNetwork import QNetworkInformation
from PySide6.QtGui import QFont, QColor, QPen, QPainterPath, QBrush, QPainter, QPixmap, QIcon, QIconEngine, QShortcut, QKeySequence
from PySide6.QtWidgets import (QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QButtonGroup, QSplitter, QComboBox, QFileDialog, QMessageBox,
    QPlainTextEdit, QListWidget, QCheckBox, QSizePolicy, QGraphicsSimpleTextItem, QGraphicsItem, QInputDialog, QApplication, QTabWidget, QScrollArea, QStackedWidget, QFrame, QTabBar, QGridLayout, QGraphicsView, QDoubleSpinBox, QToolButton, QMenu)
from docmatch_app.ui.template_manager.visual_field_editor import FieldCanvas
from docmatch_app.core.extraction.visual_field_engine import page_rect, normalize_rect
from docmatch_app.templates.annotation_settings import default_settings
import pymupdf as fitz
import tempfile
import json
from .layout_preferences import decode, DEFAULTS
from .responsive_layout import toolbar_mode, window_bounds, inspector_width
from pathlib import Path
from .workspace_state import WorkspaceState, TOOLS
from .canvas_tools import tool_policy
from .context_menu import menu_groups
from .properties_geometry import region_to_xywh, xywh_to_region

class CanvasLineIcon(QIconEngine):
    """Paint vector paths at the actual device resolution, including disabled state."""
    paths = (
        'M12 3V21 M3 12H21 M9 6L12 3L15 6 M9 18L12 21L15 18 M6 9L3 12L6 15 M18 9L21 12L18 15',
        'M5 3L19 13L12 14L9 20Z',
        'M4 4H20V20H4Z',
        'M4 4H20V20H4Z M8 12H16 M12 8V16',
        'M4 3H20V21H4Z M8 8H16 M8 12H16 M8 16H16',
        'M8 8H21V21H8Z M16 8V3H3V16H8',
        'M4 6H20 M9 6V3H15V6 M6 6L7 21H17L18 6 M10 10V17 M14 10V17',
        'M15 15L21 21 M6 10H14 M10 6V14',
        'M15 15L21 21 M6 10H14',
        'M6 3H18V21H6Z M9 8H15 M9 16H15',
    )
    def __init__(self, index):
        super().__init__(); self.index=index
    def clone(self):
        return CanvasLineIcon(self.index)
    def paint(self, painter, rect, mode, state):
        import re
        painter.save(); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale=min(rect.width(),rect.height())/24.0
        painter.translate(rect.x()+(rect.width()-24*scale)/2,rect.y()+(rect.height()-24*scale)/2)
        painter.scale(scale,scale)
        pen=QPen(QColor('#858A92' if mode==QIcon.Mode.Disabled else '#292B30'),1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen); painter.setBrush(Qt.BrushStyle.NoBrush)
        path=QPainterPath(); x=y=0
        for cmd, a, b in re.findall(r'([MLHVZ])(?:\s*(\d+))?(?:\s+(\d+))?',self.paths[self.index]):
            if cmd=='M': x,y=int(a),int(b); path.moveTo(x,y)
            elif cmd=='L': x,y=int(a),int(b); path.lineTo(x,y)
            elif cmd=='H': x=int(a); path.lineTo(x,y)
            elif cmd=='V': y=int(a); path.lineTo(x,y)
            else: path.closeSubpath()
        if self.index in (7,8): path.addEllipse(3,3,14,14)
        painter.drawPath(path); painter.restore()
    def pixmap(self, size, mode, state):
        from PySide6.QtCore import QRect
        pix=QPixmap(size); pix.fill(Qt.GlobalColor.transparent)
        painter=QPainter(pix); self.paint(painter,QRect(0,0,size.width(),size.height()),mode,state); painter.end(); return pix

class StudioCanvas(FieldCanvas):
    contextRequested = Signal(object, object)
    picked = Signal(int, int)
    cancelled = Signal()
    zoomRequested = Signal(int, object)
    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and self.bounds:
            delta = event.angleDelta().y()
            if delta:
                self.zoomRequested.emit(1 if delta > 0 else -1, event.position().toPoint())
            event.accept(); return
        super().wheelEvent(event)

    def contextMenuEvent(self,event):
        if not self.drag:
            p=self.mapToScene(event.pos())
            self.contextRequested.emit(fitz.Point(p.x(),p.y()),event.globalPos())
        event.accept()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.RightButton:
            event.accept(); return
        if self.mode == 'pick' and self.bounds and event.button() == Qt.MouseButton.LeftButton:
            point = self._point(event)
            from .drag_geometry import hit_region
            hit = hit_region(point, self.targets, self.active_target, 8/self.zoom)
            if hit is not None:
                rect, field, region = hit
                self.picked.emit(field, region)
                super().mousePressEvent(event)
            event.accept(); return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self,event):
        if self.drag and event.button() != Qt.MouseButton.LeftButton:
            event.accept(); return
        if self.drag:
            r = self._candidate(self._point(event))
            if r.width < 2 or r.height < 2:
                self.drag = None; self.cancelled.emit(); event.accept(); return
        if event.button()==Qt.MouseButton.RightButton:
            event.accept(); return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self,event):
        if self.drag and event.key() == Qt.Key.Key_Escape:
            self.drag = None; self.cancelled.emit(); event.accept(); return
        super().keyPressEvent(event)

class StudioWindow(QDialog):
    def __init__(self, parent=None, template=None):
        super().__init__(parent)
        self.state = WorkspaceState(template)
        self.annotation_preview = None
        self.setStyleSheet("""
            QDialog { background:#F3F4F6; color:#20232A; }
            QLabel { background:transparent; color:#292B30; border:none; padding:0; }
            QPushButton { padding:3px 8px; min-height:22px; border:1px solid #D8DADF; border-radius:7px; background:white; color:#292B30; }
            QPushButton:hover { border-color:#850D1C; background:#F9EDEF; }
            QPushButton:disabled { color:#92969D; background:#ECEEF0; }
            QComboBox { min-height:24px; padding:3px 25px 3px 9px; background:white; border:1px solid #D8DADF; border-radius:6px; color:#292B30; }
            QComboBox:hover, QComboBox:focus { border-color:#A56A73; }
            QComboBox::drop-down { subcontrol-origin:padding; subcontrol-position:top right; width:24px; border:0; }
            QComboBox::down-arrow { image:url("CHEVRON_PATH"); width:12px; height:12px; }
            QComboBox QAbstractItemView { background:white; border:1px solid #D8DADF; selection-background-color:#F6DCE0; selection-color:#292B30; outline:0; }
            QScrollBar:vertical { background:#F0F1F3; width:8px; margin:2px 0; border:0; }
            QScrollBar::handle:vertical { background:#B9BEC5; min-height:24px; border-radius:4px; }
            QScrollBar::handle:vertical:hover { background:#9299A2; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; border:0; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:transparent; }
            QScrollBar:horizontal { background:#F0F1F3; height:8px; margin:0 2px; border:0; }
            QScrollBar::handle:horizontal { background:#B9BEC5; min-width:24px; border-radius:4px; }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; border:0; }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background:transparent; }
            QListWidget { background:#FFFFFF; border:1px solid #E5E7EB; border-radius:9px; padding:4px; outline:0; }
            QListWidget::item { padding:4px 9px; min-height:22px; border:0; border-radius:5px; margin:1px 0; }
            QListWidget::item:hover { background:#F3F4F6; }
            QListWidget::item:selected { background:#F6DCE0; color:#850D1C; }
            QTabWidget::pane { border:0; margin:0; padding:0; background:#F3F4F6; }
            QTabBar::tab { padding:8px 0; background:#E8EAED; color:#555B64; border:0; border-radius:6px; }
            QTabBar::tab:selected { background:#850D1C; color:white; }
            QTabBar::tab:!selected:hover { background:#DFE2E6; }
            QSplitter::handle { background:transparent; border:0; }
            QSplitter::handle:horizontal:hover, QSplitter::handle:horizontal:pressed { background:transparent; border-left:1px solid #B87983; }
            QSplitter::handle:vertical:hover, QSplitter::handle:vertical:pressed { background:transparent; border-top:1px solid #B87983; } QToolButton { border:0; border-radius:5px; background:#E8EAED; color:#292B30; font-size:20px; } QToolButton::menu-indicator { image:none; } QScrollArea { border:0; background:transparent; }
            QPlainTextEdit { background:white; border:1px solid #E5E7EB; border-radius:9px; padding:7px; }
        """.replace("CHEVRON_PATH", Path(__file__).with_name("studio_chevron.svg").as_posix()))
        self.setWindowTitle('DocMatch — Universal Template Studio | Contextual Right-Click Menu')
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        geometry = self.screen().availableGeometry()
        mw, mh, w, h = window_bounds(geometry.width(), geometry.height())
        self.setMinimumSize(mw, mh)
        self.resize(w, h)
        root = QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(0)
        body = QSplitter(Qt.Orientation.Horizontal); self.workspace_split=body; body.setChildrenCollapsible(False); body.setHandleWidth(3); root.addWidget(body,1)
        left = QWidget(); left.setObjectName('studioNavigation'); left.setMinimumWidth(160); left.setMaximumWidth(360); self.navigation=left
        left.setStyleSheet("""
            QWidget#studioNavigation { background:#292B30; }
            QWidget#studioNavigation QLabel { background:transparent; border:0; color:#D8DADF; padding:0; }
            QWidget#studioNavigation QPushButton { background:transparent; color:white; text-align:left; padding:3px 9px; border:0; border-radius:6px; min-height:0; }
            QWidget#studioNavigation QPushButton:hover { background:#414349; }
            QWidget#studioNavigation QPushButton:checked { background:#850D1C; }
            QWidget#studioNavigation QPushButton:disabled { color:#8E9299; background:transparent; }
        """)
        nav_outer=QVBoxLayout(left); nav_outer.setContentsMargins(0,0,0,0)
        nav_scroll=QScrollArea(); nav_scroll.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Expanding); nav_scroll.setWidgetResizable(True); nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); nav_outer.addWidget(nav_scroll)
        nav_content=QWidget(); nav_content.setObjectName("studioNavigationContent"); nav_content.setStyleSheet("QWidget#studioNavigationContent { background:#292B30; }"); nav_scroll.setWidget(nav_content)
        ll=QVBoxLayout(nav_content); ll.setContentsMargins(10,12,10,10); ll.setSpacing(4); body.addWidget(left)
        def section(text, separator=True):
            if separator:
                ll.addSpacing(10)
            label=QLabel(text); label.setStyleSheet('background:transparent;color:#AEB4BF;font-size:10px;font-weight:600;border:0;padding:0'); ll.addWidget(label)
        def nav(text,action):
            button=QPushButton(text); button.setIcon(self.navigation_icon(text)); button.setIconSize(QSize(15,15)); button.setFixedHeight(30); button.setToolTip(text); button.setAccessibleName(text); button.clicked.connect(action); ll.addWidget(button); return button
        section('PROYEK TEMPLATE', separator=False)
        project=QFrame(); project.setObjectName('studioProjectCard'); project.setStyleSheet('QFrame#studioProjectCard { background:#363940; border:1px solid #484C54; border-radius:9px; }')
        project_layout=QVBoxLayout(project); project_layout.setContentsMargins(9,9,9,9); project_layout.setSpacing(7)
        self.template_label=QLabel(); self.template_label.setWordWrap(True); self.template_label.setStyleSheet('QLabel { background:transparent; border:0; padding:0; color:white; font-weight:600; }'); project_layout.addWidget(self.template_label)
        change=QPushButton('Ganti template…  ›'); change.setAccessibleName('Ganti template'); change.setStyleSheet('QPushButton { background:#484C54; border:0; border-radius:6px; padding:6px 8px; text-align:left; color:white; } QPushButton:hover { background:#555B64; }'); change.clicked.connect(self.choose_template); project_layout.addWidget(change)
        self.detection_label=QLabel('Buka PDF untuk deteksi'); self.detection_label.setWordWrap(True); self.detection_label.setStyleSheet('QLabel { background:transparent; border:0; padding:0; color:#B9BEC8; font-size:11px; }'); project_layout.addWidget(self.detection_label); ll.addWidget(project)
        section('ALAT KONFIGURASI'); self.group=QButtonGroup(self); self.group.setExclusive(True)
        for tool in TOOLS:
            b=nav(tool,lambda checked=False,t=tool:self.select_tool(t)); b.setCheckable(True); self.group.addButton(b, TOOLS.index(tool)); b.setChecked(tool==self.state.tool)
        section('AKSI WORKSPACE'); self.undo_button=nav('Undo',lambda:self.history_move(False)); self.redo_button=nav('Redo',lambda:self.history_move(True)); nav('Riwayat',self.show_history)
        section('PUBLISH & AKTIVASI'); self.nav_validate=nav('Validasi Template',self.run_validation); self.nav_publish=nav('Publish Draft',self.publish_draft)
        ll.addStretch(); self.connection_label=QLabel(); ll.addWidget(self.connection_label); self.init_connection_status()
        main=QWidget(); ml=QVBoxLayout(main); ml.setContentsMargins(2,8,8,8); ml.setSpacing(6); body.addWidget(main); body.setStretchFactor(0,0); body.setStretchFactor(1,1); body.setSizes([190,1000]); self.main_area=main
        # Single row on wide screens; compact fallback uses two balanced groups.
        toolbar=QWidget(); self.toolbar_content=toolbar; toolbar.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Fixed); self.toolbar_grid=QGridLayout(toolbar); self.toolbar_grid.setContentsMargins(0,0,0,0); self.toolbar_grid.setSpacing(6); self.toolbar_scroll=QScrollArea(); self.toolbar_scroll.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed); self.toolbar_scroll.setWidgetResizable(True); self.toolbar_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.toolbar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded); self.toolbar_scroll.setWidget(toolbar); ml.addWidget(self.toolbar_scroll)
        self.view_group=QWidget(); bar=QHBoxLayout(self.view_group); bar.setContentsMargins(0,0,0,0); bar.setSpacing(5)
        self.action_group=QWidget(); action_bar=QHBoxLayout(self.action_group); action_bar.setContentsMargins(0,0,0,0); action_bar.setSpacing(5)
        self.toolbar_grid.addWidget(self.view_group,0,0); self.toolbar_grid.addWidget(self.action_group,0,1)
        self.toolbar_grid.setColumnStretch(0,1); self.toolbar_grid.setColumnStretch(1,0)
        def control(layout, text, action, tip, color=None):
            button=QPushButton(text); button.clicked.connect(action)
            button.setToolTip(tip); button.setAccessibleName(tip)
            button.setMinimumHeight(30); layout.addWidget(button)
            if color:
                button.setStyleSheet(f'QPushButton {{background:{color};color:white;font-weight:bold}} QPushButton:disabled {{background:#ECEEF0;color:#92969D}} QPushButton:hover:!disabled {{border:1px solid #555B64}}')
            return button
        self.open_button=control(bar,'Buka PDF',self.open_pdf,'Buka dokumen PDF (Ctrl+O)','#850D1C')
        self.prev_button=control(bar,'‹',lambda:self.navigate(-1),'Halaman sebelumnya (Alt+Left)')
        self.page_label=QLabel('0 / 0'); self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter); self.page_label.setMinimumWidth(40); bar.addWidget(self.page_label)
        self.next_button=control(bar,'›',lambda:self.navigate(1),'Halaman berikutnya (Alt+Right)')
        self.zoom=QComboBox(); self.zoom.addItems(['Fit Page','Fit Width','50%','75%','100%','125%','150%','200%','300%','400%']); self.zoom.setToolTip('Skala tampilan PDF'); self.zoom.setAccessibleName('Zoom PDF'); bar.addWidget(self.zoom)
        self.labels=QComboBox(); self.labels.addItems(['Label terpilih','Semua label','Tanpa label']); self.labels.setToolTip('Visibilitas label region'); self.labels.setAccessibleName('Visibilitas label'); bar.addWidget(self.labels)
        self.panel_toggle=QPushButton('Properti'); self.panel_toggle.setCheckable(True); self.panel_toggle.setChecked(True); self.panel_toggle.setToolTip('Tampilkan atau sembunyikan panel properti (Ctrl+I)'); bar.addWidget(self.panel_toggle)
        bar.addStretch()
        self.reset_button=control(action_bar,'Reset Draft',self.reset_draft,'Buang perubahan draft sementara')
        self.validate_button=control(action_bar,'Validasi',self.run_validation,'Validasi scope template','#27845B')
        self.publish_button=control(action_bar,'Publish Draft',self.publish_draft,'Simpan draft lokal nonaktif','#850D1C')
        control(action_bar,'Kembali',self.reject,'Kembali ke Template Manager')
        self.shortcut_specs=[('Ctrl+O','Buka PDF',self.open_button.click),('Alt+Left','Halaman sebelumnya',self.prev_button.click),('Alt+Right','Halaman berikutnya',self.next_button.click),('Ctrl+I','Tampilkan / sembunyikan Properti',self.panel_toggle.click),('Ctrl+Z','Undo',self.undo_button.click),('Ctrl+Shift+Z','Redo',self.redo_button.click),('Ctrl+Y','Redo',self.redo_button.click),('F1','Panduan keyboard shortcut',self.show_shortcut_guide)]
        self.shortcuts=[]
        for key, description, callback in self.shortcut_specs:
            shortcut=QShortcut(QKeySequence(key),self); shortcut.setContext(Qt.ShortcutContext.WindowShortcut); shortcut.activated.connect(callback); self.shortcuts.append(shortcut)
        split=QSplitter(Qt.Orientation.Horizontal); split.setHandleWidth(5); self.split=split; ml.addWidget(split,1)
        center=QWidget(); cl=QHBoxLayout(center); cl.setContentsMargins(0,0,0,0); cl.setSpacing(3)
        rail=QScrollArea(); rail.setObjectName('canvasRail'); rail.setFixedWidth(38); rail.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Expanding); rail.setWidgetResizable(True); rail.setFrameShape(QFrame.Shape.NoFrame)
        rail.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rail.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        rail_body=QWidget(); rail_body.setObjectName('canvasRailBody'); rail.setWidget(rail_body); cl.addWidget(rail)
        rail.setStyleSheet("""
            QScrollArea#canvasRail, QWidget#canvasRailBody { background:#F3F4F6; border:0; }
            QPushButton#canvasTool { background:transparent; border:1px solid transparent; border-radius:6px; padding:0; min-height:0; }
            QPushButton#canvasTool:hover { background:#E4E7EB; }
            QPushButton#canvasTool:pressed { background:#EAD0D5; }
            QPushButton#canvasTool:checked { background:#F1D7DC; border:1px solid #B87983; }
            QPushButton#canvasTool:checked:hover { background:#EBC9D0; }
            QPushButton#canvasTool:focus { border:1px solid #B87983; }
            QPushButton#canvasTool:disabled { background:transparent; border:1px solid transparent; }
            QPushButton#canvasTool:disabled:checked { background:transparent; border:1px solid transparent; }
            QScrollBar:vertical { width:4px; background:transparent; margin:0; }
            QScrollBar::handle:vertical { background:#B9BEC5; border-radius:2px; min-height:20px; }
        """)
        tools=QVBoxLayout(rail_body); tools.setContentsMargins(0,4,0,4); tools.setSpacing(4)
        self.interaction=QComboBox(); self.interaction.addItems(['Pan','Pilih region','Gambar draft','Tambah region']); self.interaction.hide(); tools.addWidget(self.interaction)
        self.canvas_group_gaps={}
        def rail_button(label, icon_index, tip):
            b=QPushButton(); b.setObjectName('canvasTool'); b.setFixedSize(32,32)
            b.setIcon(self.canvas_icon(icon_index)); b.setIconSize(QSize(22,22))
            b.setAccessibleName(label); b.setToolTip(tip)
            tools.addWidget(b,0,Qt.AlignmentFlag.AlignHCenter)
            return b
        self.canvas_buttons=QButtonGroup(self); self.canvas_buttons.setExclusive(True)
        for i,(label,tip) in enumerate([('Pan','Geser dokumen'),('Pilih','Pilih region'),('Gambar','Ganti region'),('Tambah','Tambah region')]):
            b=rail_button(label,i,tip); b.setCheckable(True); self.canvas_buttons.addButton(b,i); b.clicked.connect(lambda checked=False,n=i:self.interaction.setCurrentIndex(n)); b.setChecked(i==0)
        self.extra_canvas_buttons={}
        for key, label, icon_index, callback in (
            ('extract','Quick Extraction (uji Before / After)',4,self.run_extraction),
            ('duplicate','Duplicate Region',5,self.duplicate_canvas_region),
            ('delete','Delete Region',6,self.delete_canvas_region),
            ('zoom_in','Zoom In',7,lambda:self.toolbar_zoom(1)),
            ('zoom_out','Zoom Out',8,lambda:self.toolbar_zoom(-1)),
            ('fit','Fit Page',9,lambda:self.zoom.setCurrentText('Fit Page'))):
            if key in ('extract','zoom_in'):
                gap=QWidget(); gap.setFixedHeight(4); tools.addWidget(gap); self.canvas_group_gaps[key]=gap
            b=rail_button(label,icon_index,label); b.clicked.connect(callback); self.extra_canvas_buttons[key]=b
        tools.addStretch(); self.canvas=StudioCanvas(); self.canvas.targets=[]; self.canvas.active_target=None; self.canvas.set_mode('pan'); self.canvas.setMinimumWidth(220); self.canvas.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter); self.canvas.zoomRequested.connect(self.canvas_zoom)
        self.canvas_stack=QStackedWidget(); cl.addWidget(self.canvas_stack,1)
        empty=QWidget(); empty.setStyleSheet('background:#E2E5E9;border-radius:5px'); em=QVBoxLayout(empty); em.addStretch()
        title=QLabel('Belum ada dokumen PDF'); title.setAlignment(Qt.AlignmentFlag.AlignCenter); title.setStyleSheet('background:transparent;font-size:18px;font-weight:bold;color:#292B30'); em.addWidget(title)
        hint=QLabel('Gunakan Buka PDF pada toolbar untuk memulai.'); hint.setAlignment(Qt.AlignmentFlag.AlignCenter); hint.setWordWrap(True); em.addWidget(hint)
        em.addStretch()
        empty.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        empty.customContextMenuRequested.connect(lambda pos:self.open_canvas_menu(None,empty.mapToGlobal(pos)))
        self.canvas.contextRequested.connect(self.open_canvas_menu)
        self.canvas_stack.addWidget(empty); self.canvas_stack.addWidget(self.canvas); split.addWidget(center)
        right=QWidget(); self.right=right; right.setMinimumWidth(300); outer=QVBoxLayout(right); outer.setContentsMargins(0,0,0,0); outer.setSpacing(7)
        self.inspector_header=QWidget(); header=QHBoxLayout(self.inspector_header); header.setContentsMargins(0,0,8,0); header.setSpacing(4); outer.addWidget(self.inspector_header)
        self.tabs=QTabWidget(); self.tabs.tabBar().hide(); outer.addWidget(self.tabs,1)
        self.inspector_tabs=QButtonGroup(self); self.inspector_tabs.setExclusive(True)
        for index,label in enumerate(('Properti','Validasi','Riwayat')):
            button=QPushButton(label); button.setObjectName('inspectorTab'); button.setCheckable(True); button.setFixedHeight(36); button.setMinimumWidth(0); button.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed); self.inspector_tabs.addButton(button,index); header.addWidget(button,1)
        self.inspector_tabs.button(0).setChecked(True)
        self.inspector_tabs.idClicked.connect(self.tabs.setCurrentIndex)
        self.tabs.currentChanged.connect(lambda index: self.inspector_tabs.button(index).setChecked(True) if self.inspector_tabs.button(index) else None)
        self.inspector_header.setStyleSheet('QPushButton#inspectorTab { background:#E8EAED; border:0; border-radius:7px; padding:0; color:#555B64; font-weight:600; } QPushButton#inspectorTab:hover { background:#F6DCE0; } QPushButton#inspectorTab:checked { background:#850D1C; color:white; }')
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn); scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.tabs.addTab(scroll,'Properti')
        prop=QWidget(); scroll.setWidget(prop); rl=QVBoxLayout(prop); rl.setContentsMargins(0,9,0,6); rl.setSpacing(5); self.heading=QLabel(); self.heading.setStyleSheet('font-weight:600;color:#555B64'); self.heading.setWordWrap(True); rl.addWidget(self.heading)
        self.fields = QListWidget(); self.fields.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.fields.setWordWrap(True); self.fields.setMinimumHeight(90); rl.addWidget(self.fields)
        self.editor = QWidget(); el = QVBoxLayout(self.editor); el.setContentsMargins(0,0,0,0); el.setSpacing(5)
        self.region_list = QComboBox(); el.addWidget(self.region_list)
        coordinates=QGridLayout(); coordinates.setSpacing(5); el.addLayout(coordinates)
        self.coordinate_inputs=[]
        for n,label in enumerate(('X','Y','W','H')):
            spin=QDoubleSpinBox(); spin.setDecimals(6); spin.setRange(0,1); spin.setSingleStep(0.001); spin.setPrefix(label+'  '); spin.setKeyboardTracking(False); spin.setAccessibleName(label); spin.setMinimumWidth(0); spin.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
            coordinates.addWidget(spin,n//2,n%2); self.coordinate_inputs.append(spin)
        self.apply_coordinates=QPushButton('Terapkan koordinat'); self.apply_coordinates.clicked.connect(self.commit_coordinates); el.addWidget(self.apply_coordinates)
        self.region_list.currentIndexChanged.connect(self.refresh_context)
        actions = QHBoxLayout(); actions.setSpacing(6); el.addLayout(actions)
        for label, action in [('Koordinat','coords'),('Hapus','remove'),('↑','up'),('↓','down')]:
            b=QPushButton(label); b.clicked.connect(lambda checked=False,a=action:self.region_action(a)); b.setMinimumWidth(0); b.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed); actions.addWidget(b,1)
        self.ocr = QCheckBox('Regional OCR (review)'); el.addWidget(self.ocr)
        test=QPushButton('Uji Before / After'); test.clicked.connect(self.run_extraction); el.addWidget(test)
        rl.addWidget(self.editor)
        self.annotation_editor=QWidget(); al=QVBoxLayout(self.annotation_editor); al.setContentsMargins(0,0,0,0)
        for label, action in [('Atur posisi & garis',self.configure_annotation),('Offset manual / instance',self.offset_annotation),('Reset anotasi parameter',self.reset_annotation),('Render Preview PDF',self.render_annotation)]:
            b=QPushButton(label); b.clicked.connect(action); al.addWidget(b)
        rl.addWidget(self.annotation_editor)
        self.layout_editor=QWidget(); lay=QVBoxLayout(self.layout_editor); lay.setContentsMargins(0,0,0,0)
        for label,action in [('Layout baru',lambda:self.create_layout(False)),('Duplikasi layout',lambda:self.create_layout(True)),('Tambah parameter',lambda:self.edit_parameter('add')),('Hapus parameter',lambda:self.edit_parameter('remove')),('Deteksi PDF',self.detect_layout)]:
            b=QPushButton(label); b.clicked.connect(action); lay.addWidget(b)
        rl.addWidget(self.layout_editor)
        self.context_summary=QLabel(); self.context_summary.setWordWrap(True); self.context_summary.setStyleSheet("background:white;border:1px solid #E5E7EB;border-radius:7px;padding:7px"); rl.addWidget(self.context_summary)
        self.result_heading=QLabel("Hasil uji / preview"); rl.addWidget(self.result_heading)
        self.properties=QPlainTextEdit(); self.properties.setReadOnly(True); self.properties.setMinimumHeight(72); self.properties.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred); rl.addWidget(self.properties,1); rl.addStretch()
        for title,description,action in [('Validasi','Validasi independen menggunakan engine yang tersedia.',self.run_validation),('Riwayat','Riwayat sesi aktif (Before / After).',self.show_history)]:
            tab=QWidget(); tl=QVBoxLayout(tab); tl.setContentsMargins(0,9,0,6); label=QLabel(description); label.setWordWrap(True); tl.addWidget(label); button=QPushButton('Buka '+title); button.clicked.connect(action); tl.addWidget(button); tl.addStretch(); self.tabs.addTab(tab,title)
        self.template_info=QLabel(); self.template_info.setWordWrap(True); self.template_info.setStyleSheet('background:#FFFFFF;border:1px solid #E5E7EB;border-radius:9px;padding:9px'); rl.insertWidget(rl.count()-1,self.template_info)
        # Reparent existing controls into independently resizable sections.
        self.parameter_section=QWidget(); pl=QVBoxLayout(self.parameter_section); pl.setContentsMargins(0,0,0,0); pl.addWidget(self.heading); pl.addWidget(self.fields,1)
        self.controls_section=QWidget(); ctl=QVBoxLayout(self.controls_section); ctl.setContentsMargins(0,0,0,0); ctl.setSpacing(5)
        for widget in (self.editor,self.annotation_editor,self.layout_editor,self.context_summary): ctl.addWidget(widget)
        ctl.addStretch(1)
        self.preview_section=QWidget(); pv=QVBoxLayout(self.preview_section); pv.setContentsMargins(0,0,0,0); pv.addWidget(self.result_heading); pv.addWidget(self.properties,1)
        while rl.count(): rl.takeAt(0)
        self.property_split=QSplitter(Qt.Orientation.Vertical); self.property_split.setHandleWidth(5); self.property_split.setChildrenCollapsible(False)
        for widget in (self.parameter_section,self.controls_section,self.preview_section,self.template_info): self.property_split.addWidget(widget)
        self.property_split.setSizes([160,280,120,75]); rl.addWidget(self.property_split,1)
        self.more_button=QToolButton(); self.more_button.setText('⋯'); self.more_button.setFixedSize(32,36); self.more_button.setAccessibleName('Pengaturan panel'); self.more_button.setToolTip('Pengaturan panel dan pintasan')
        menu=QMenu(self.more_button)
        for label,widget in [('Daftar parameter',self.parameter_section),('Kontrol konfigurasi',self.controls_section),('Hasil uji / preview',self.preview_section),('Informasi template',self.template_info)]:
            action=menu.addAction(label); action.setCheckable(True); action.setChecked(True); action.toggled.connect(widget.setVisible)
        menu.addSeparator(); menu.addAction('Reset tampilan panel',self.reset_workspace_layout); menu.addAction('Keyboard Shortcut',self.show_shortcut_guide)
        self.panel_menu=menu; header.addWidget(self.more_button,0)
        self.more_button.setStyleSheet('QToolButton { background:#E8EAED; border:0; border-radius:7px; color:#292B30; font-size:20px; } QToolButton:hover, QToolButton:pressed { background:#F6DCE0; color:#850D1C; }')
        menu.setStyleSheet("""QMenu { background:#FFFFFF; border:1px solid #E1E3E7; border-radius:9px; padding:6px; color:#292B30; }
            QMenu::item { padding:8px 12px 8px 30px; border-radius:5px; margin:1px 0; }
            QMenu::item:selected { background:#F8E9EC; color:#850D1C; }
            QMenu::indicator { width:14px; height:14px; left:9px; }
            QMenu::indicator:checked { image:url(CHECK_PATH); }
            QMenu::indicator:unchecked { image:none; }
            QMenu::separator { height:1px; background:#E8EAED; margin:5px 8px; }
        """.replace('CHECK_PATH', '"'+Path(__file__).with_name('studio_menu_check.svg').as_posix()+'"'))
        self.more_button.clicked.connect(self.open_panel_menu)
        split.addWidget(right); split.setSizes([760,300]); split.setChildrenCollapsible(False); split.setStretchFactor(0,1); split.setStretchFactor(1,0)
        self.status=QLabel(); self.status.setStyleSheet('background:white;color:#292B30;padding:3px 8px;border-top:1px solid #D8DADF'); self.status.setFixedHeight(26); root.addWidget(self.status)
        self.zoom.currentTextChanged.connect(self.change_zoom)
        self.labels.currentIndexChanged.connect(self.refresh_context)
        self.panel_toggle.toggled.connect(self.toggle_panel)
        body.splitterMoved.connect(self.navigation_resized)
        split.splitterMoved.connect(lambda *_: QTimer.singleShot(0,self.apply_zoom))
        self.fields.currentRowChanged.connect(self.field_changed)
        self.interaction.currentIndexChanged.connect(self.update_mode)
        self.canvas.picked.connect(self.pick_region)
        self.canvas.cancelled.connect(self.refresh_context)
        self.canvas.regionEdited.connect(self.edit_region)
        for field in (self.state.template or {}).get('fields',[]): self.fields.addItem(field['name'])
        if self.fields.count(): self.fields.setCurrentRow(0)
        self.refresh_context()
        self.layout_settings = QSettings("DocMatch", "UniversalStudio")
        self.layout_key = "workspace/layout_v1"
        self._layout_restored = False

    def showEvent(self, event):
        super().showEvent(event)
        if not self._layout_restored:
            self._layout_restored = True
            self.restore_layout_preferences()
            handle=self.windowHandle()
            if handle is not None: handle.screenChanged.connect(self.screen_changed)
            QTimer.singleShot(0,self.update_toolbar_layout)

    def restore_layout_preferences(self):
        prefs = decode(self.layout_settings.value(self.layout_key, ""))
        self._section_sizes = prefs["sections"][:]
        self._inspector_width = prefs["inspector"]
        self.workspace_split.setSizes([prefs["sidebar"], max(300,self.width()-prefs["sidebar"])])
        width = inspector_width(self.main_area.width()-16,prefs["inspector"])
        self.split.setSizes([max(250,self.main_area.width()-width),width])
        self.property_split.setSizes(prefs["sections"])
        for action, visible in zip(self.section_actions(),prefs["visible"]):
            action.setChecked(visible)
        self.tabs.setCurrentIndex(prefs["tab"])
        self.panel_toggle.setChecked(prefs["panel"])
        self.navigation_resized()

    def section_actions(self):
        return [a for a in self.panel_menu.actions() if a.isCheckable()]

    def save_layout_preferences(self):
        if not self._layout_restored: return
        sizes = self.property_split.sizes()
        previous = getattr(self,"_section_sizes",DEFAULTS["sections"])
        widths = self.split.sizes()
        prefs = {"schema":1,"sidebar":self.workspace_split.sizes()[0],
                 "inspector":widths[1] or self._inspector_width,
                 "sections":[v or old for v,old in zip(sizes,previous)],
                 "visible":[a.isChecked() for a in self.section_actions()],
                 "panel":self.panel_toggle.isChecked(),"tab":self.tabs.currentIndex()}
        self.layout_settings.setValue(self.layout_key,json.dumps(decode(json.dumps(prefs))))
        self.layout_settings.sync()

    def open_panel_menu(self):
        menu=self.panel_menu
        menu.ensurePolished()
        size=menu.sizeHint()
        anchor=self.more_button.mapToGlobal(QPoint(self.more_button.width(),self.more_button.height()+4))
        screen=self.more_button.screen().availableGeometry()
        x=max(screen.left(),min(anchor.x()-size.width(),screen.right()-size.width()+1))
        y=anchor.y()
        if y+size.height()>screen.bottom()+1:
            y=self.more_button.mapToGlobal(QPoint(0,0)).y()-size.height()-4
        y=max(screen.top(),min(y,screen.bottom()-size.height()+1))
        menu.popup(QPoint(x,y))

    def init_connection_status(self):
        # OS reachability only: no HTTP requests, DNS probes or document transfers.
        self.network_info = None
        try:
            QNetworkInformation.loadDefaultBackend()
            self.network_info = QNetworkInformation.instance()
            if self.network_info is not None:
                self.network_info.reachabilityChanged.connect(self.refresh_connection_status)
        except (AttributeError, RuntimeError):
            pass
        self.refresh_connection_status()

    def refresh_connection_status(self, *_):
        state = self.network_info.reachability() if self.network_info is not None else QNetworkInformation.Reachability.Unknown
        if state == QNetworkInformation.Reachability.Online:
            text, bg, fg = 'Online', '#234B39', '#D4F5DF'
        elif state == QNetworkInformation.Reachability.Unknown:
            text, bg, fg = 'Status tidak diketahui', '#414349', '#E1E3E6'
        else:
            text, bg, fg = 'Offline', '#651C29', '#FFE0E4'
        self.connection_label.setText('●  ' + text)
        self.connection_label.setStyleSheet(f'background:{bg};color:{fg};border-radius:5px;padding:6px')
        self.connection_label.setToolTip('Status internet menurut sistem operasi. DocMatch tetap bekerja offline.')

    @staticmethod
    def navigation_icon(name):
        # Draw flat monochrome glyphs independently of the OS icon theme.
        paths = {
            'Keyboard Shortcut': [[(1,4),(19,4),(19,16),(1,16),(1,4)],[(4,7),(6,7)],[(9,7),(11,7)],[(14,7),(16,7)],[(4,10),(6,10)],[(9,10),(11,10)],[(14,10),(16,10)],[(5,13),(15,13)]],
            'Extraction': [[(4,2),(14,2),(14,18),(4,18),(4,2)],[(7,6),(11,6)],[(7,10),(11,10)],[(7,14),(11,14)]],
            'Annotation': [[(2,3),(18,3),(18,14),(8,14),(4,18),(4,14),(2,14),(2,3)],[(6,7),(14,7)],[(6,10),(12,10)]],
            'Layout': [[(2,2),(18,2),(18,18),(2,18),(2,2)],[(10,2),(10,18)],[(2,8),(18,8)]],
            'Undo': [[(7,3),(2,8),(7,13)],[(2,8),(13,8),(17,12),(17,17)]],
            'Redo': [[(13,3),(18,8),(13,13)],[(18,8),(7,8),(3,12),(3,17)]],
            'Riwayat': [[(10,5),(10,10),(14,12)]],
            'Validasi Template': [[(3,10),(8,15),(17,5)]],
            'Publish Draft': [[(10,13),(10,2)],[(5,7),(10,2),(15,7)],[(3,12),(3,18),(17,18),(17,12)]],
        }
        icon = QIcon()
        for mode, color in [(QIcon.Mode.Normal,'#E4E6EA'),(QIcon.Mode.Active,'#FFFFFF'),(QIcon.Mode.Selected,'#FFFFFF'),(QIcon.Mode.Disabled,'#858A94')]:
            pix=QPixmap(40,40); pix.fill(Qt.GlobalColor.transparent); pix.setDevicePixelRatio(2)
            painter=QPainter(pix); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen=QPen(QColor(color),1.5); pen.setCapStyle(Qt.PenCapStyle.RoundCap); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin); painter.setPen(pen)
            for points in paths[name]:
                path=QPainterPath(); path.moveTo(*points[0])
                for point in points[1:]: path.lineTo(*point)
                painter.drawPath(path)
            if name=='Riwayat': painter.drawEllipse(2,2,16,16)
            painter.end()
            for state in (QIcon.State.On,QIcon.State.Off): icon.addPixmap(pix,mode,state)
        return icon

    @staticmethod
    def canvas_icon(index):
        return QIcon(CanvasLineIcon(index))

    def run_validation(self):
        from .independent_validation import validate, SCOPES
        import json
        scope, ok = QInputDialog.getItem(self, 'Validasi independen', 'Scope', list(SCOPES), SCOPES.index(self.state.tool), False)
        if not ok: return
        samples = []
        if scope != 'Layout':
            paths, _ = QFileDialog.getOpenFileNames(self, 'Pilih PDF sampel (maksimal 10)', '', 'PDF (*.pdf)')
            if not paths: return
            for path in paths:
                expected = {}
                if scope == 'Extraction':
                    for field in (self.state.template or {}).get('fields', []):
                        value, ok = QInputDialog.getMultiLineText(self, 'Nilai acuan', Path(path).name + ' | ' + field['name'])
                        if not ok: return
                        expected[field['name']] = value
                samples.append((path, expected))
        try:
            from .smart_publish import save_evidence
            report = save_evidence(Path(self.parent().path), self.state.template, scope, samples) if hasattr(self.parent(), 'path') else validate(self.state.template, scope, samples)
            dialog = QDialog(self); dialog.setWindowTitle('Validasi — ' + report['status']); dialog.resize(720,480)
            layout = QVBoxLayout(dialog); output = QPlainTextEdit(); output.setReadOnly(True)
            output.setPlainText(json.dumps(report, ensure_ascii=False, indent=2)); layout.addWidget(output)
            close = QPushButton('Tutup'); close.clicked.connect(dialog.accept); layout.addWidget(close); dialog.exec()
        except Exception as exc: QMessageBox.warning(self, 'Validasi', str(exc))

    def publish_draft(self):
        import json
        from .smart_publish import prepare, publish
        from .independent_validation import SCOPES
        manager = self.parent()
        if not hasattr(manager, 'path'): return
        scope, ok = QInputDialog.getItem(self, 'Publish draft', 'Scope', list(SCOPES), SCOPES.index(self.state.tool), False)
        if not ok: return
        try:
            _, candidate = prepare(manager.data, self.state.baseline, self.state.template, scope)
            dialog = QDialog(self); dialog.setWindowTitle('Before / After — draft lokal'); dialog.resize(760,520)
            layout = QVBoxLayout(dialog); output = QPlainTextEdit(); output.setReadOnly(True)
            output.setPlainText(json.dumps({'before':self.state.baseline,'after':candidate},ensure_ascii=False,indent=2)); layout.addWidget(output)
            confirm = QPushButton('Simpan draft (nonaktif)'); confirm.clicked.connect(dialog.accept); layout.addWidget(confirm)
            if not dialog.exec(): return
            data, candidate, backup = publish(manager.path, manager.data, self.state.baseline, self.state.template, scope)
            self.state.publish_checkpoint(candidate)
            manager.data = data; manager.refresh_carriers(); manager.select_template(candidate['id'])
            QMessageBox.information(self,'Draft tersimpan',f'Backup: {backup}\nAktivasi produksi tetap memerlukan validasi lengkap di Template Manager.')
            self.refresh_context()
        except Exception as exc: QMessageBox.warning(self,'Publish ditolak',str(exc))

    def history_move(self, redo):
        if (self.state.redo() if redo else self.state.undo()):
            self.clear_annotation_preview(); self.reload_fields()

    def show_history(self):
        import json
        dialog=QDialog(self); dialog.setWindowTitle('History — sesi aktif'); dialog.resize(720,500)
        layout=QVBoxLayout(dialog); output=QPlainTextEdit(); output.setReadOnly(True)
        h=self.state.history
        output.setPlainText(h.checkpoint+'\n'+json.dumps([{'status':'Applied' if i<h.cursor else 'Redo available','action':e[0],'before':e[1][0],'after':e[2][0]} for i,e in enumerate(h.entries)],ensure_ascii=False,indent=2))
        layout.addWidget(output); close=QPushButton('Tutup'); close.clicked.connect(dialog.accept); layout.addWidget(close); dialog.exec()

    def reload_fields(self):
        self.fields.blockSignals(True); self.fields.clear()
        for f in (self.state.template or {}).get('fields',[]): self.fields.addItem(f['name'])
        if self.fields.count(): self.fields.setCurrentRow(self.state.selected)
        self.fields.blockSignals(False); self.refresh_context()

    def create_layout(self, duplicate):
        t=self.state.template or {}
        name,ok=QInputDialog.getText(self,'Layout','Nama layout',text=t.get('name','')+' Copy' if duplicate else '')
        if not ok:return
        kind=t.get('kind'); issuer=t.get('shipping_line',t.get('profile',''))
        if not duplicate:
            kind,ok=QInputDialog.getItem(self,'Jenis dokumen','Jenis',['BL / SWB','SI','PL'],0,False)
            if not ok:return
            issuer,ok=QInputDialog.getText(self,'Penerbit','ID profil bawaan atau nama penerbit baru',text=issuer)
            if not ok:return
        if self.state.dirty and QMessageBox.question(self,'Ganti draft','Ganti draft aktif?')!=QMessageBox.StandardButton.Yes:return
        try:
            self.state.create_layout(name,kind,issuer,duplicate); self.clear_annotation_preview(); self.reload_fields()
        except ValueError as exc: QMessageBox.warning(self,'Layout',str(exc))

    def edit_parameter(self,action):
        name=None
        if action=='add':
            name,ok=QInputDialog.getText(self,'Parameter','Nama parameter')
            if not ok:return
        elif QMessageBox.question(self,'Hapus parameter','Hapus parameter beserta region dan pengaturannya?')!=QMessageBox.StandardButton.Yes:return
        try:
            self.state.edit_parameter(action,name); self.reload_fields()
        except ValueError as exc: QMessageBox.warning(self,'Parameter',str(exc))

    def detect_layout(self):
        try:
            result=self.state.detect_layout(); self.properties.setPlainText(result.summary()+'\n'+str(result.evidence)+'\nRekomendasi saja, bukan validasi.')
        except Exception as exc: QMessageBox.warning(self,'Deteksi',str(exc))

    def clear_annotation_preview(self):
        if self.annotation_preview is not None:
            self.annotation_preview.close(); self.annotation_preview=None
            if self.state.document is not None: self.canvas.show_page(self.state.document[self.state.page])

    def configure_annotation(self):
        try:
            cfg=self.state.annotation_config()
            side,ok=QInputDialog.getItem(self,'Posisi','Sisi textbox',['auto','right','left','top','bottom'],['auto','right','left','top','bottom'].index(cfg['side']),False)
            if not ok:return
            leader,ok=QInputDialog.getItem(self,'Garis','Preferensi garis',['adaptive','straight','elbow','marker'],['adaptive','straight','elbow','marker'].index(cfg['leader']),False)
            if not ok:return
            mode,ok=QInputDialog.getItem(self,'Mode','Jumlah anotasi',['single','grouped','individual'],['single','grouped','individual'].index(cfg.get('annotation_mode','single')),False)
            if not ok:return
            values,ok=QInputDialog.getText(self,'Dimensi (pt)','gap, width, height (0=auto), font_size',text=', '.join(str(cfg[k]) for k in ('gap','width','height','font_size')))
            if not ok:return
            nums=list(map(float,values.split(',')))
            if len(nums)!=4:raise ValueError('Masukkan empat angka')
            self.state.edit_annotation(dict(side=side,leader=leader,annotation_mode=mode,**dict(zip(('gap','width','height','font_size'),nums))))
            self.clear_annotation_preview(); self.refresh_context()
        except (ValueError,KeyError,IndexError,TypeError) as exc: QMessageBox.warning(self,'Anotasi',str(exc))

    def offset_annotation(self):
        try:
            cfg=self.state.annotation_config(); key=None
            if cfg.get('annotation_mode','single')!='single':
                keys=[p['position_key'] for p in getattr(self,'annotation_placements',[]) if p.get('position_key') and p['page']==self.state.page]
                if self.annotation_preview is None or not keys:raise ValueError('Render preview pada halaman ini terlebih dahulu')
                key,ok=QInputDialog.getItem(self,'Instance','Pilih instance',keys,0,False)
                if not ok:return
            old=cfg.get('instance_offsets',{}).get(key,[0,0]) if key else cfg.get('manual_offset',[0,0])
            value,ok=QInputDialog.getText(self,'Offset relatif anchor (pt)','dx, dy',text=', '.join(map(str,old)))
            if not ok:return
            offset=list(map(float,value.split(',')))
            if key:
                offsets=cfg.get('instance_offsets',{}); offsets[key]=offset; self.state.edit_annotation({'instance_offsets':offsets})
            else:self.state.edit_annotation({'manual_offset':offset})
            self.clear_annotation_preview(); self.refresh_context()
        except (ValueError,KeyError,IndexError,TypeError) as exc: QMessageBox.warning(self,'Anotasi',str(exc))

    def reset_annotation(self):
        if self.fields.currentRow()<0:return
        self.state.reset_annotation(); self.clear_annotation_preview(); self.refresh_context()

    def render_annotation(self):
        self.clear_annotation_preview()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            with tempfile.TemporaryDirectory(prefix='docmatch-studio-') as tmp:
                target=Path(tmp)/'preview.pdf'; stats=self.state.render_annotation(target)
                self.annotation_preview=fitz.open(stream=target.read_bytes(),filetype='pdf')
            self.annotation_placements=stats['placements']; self.annotation_summary=f"SIMULASI | {stats['boxes']} box | overflow: {stats['overflow']} | {stats['position_summary']}"
            self.render_page()
        except Exception as exc:
            self.clear_annotation_preview(); self.properties.setPlainText('Preview gagal: '+str(exc))
        finally: QApplication.restoreOverrideCursor()

    def field_changed(self,index):
        self.clear_annotation_preview()
        if index >= 0: self.state.select_field(index)
        self.refresh_context()

    def update_mode(self,*_):
        if self.state.tool != 'Extraction':
            self.interaction.setCurrentIndex(0)
        self.canvas_buttons.button(self.interaction.currentIndex()).setChecked(True)
        mode = ['pan','pick','draw','draw'][self.interaction.currentIndex()]
        if self.canvas.drag:
            self.canvas.drag = None; self.refresh_context()
        self.canvas.set_mode(mode if self.state.tool == 'Extraction' else 'pan')

    def open_canvas_menu(self, point, global_pos):
        if self.canvas.drag: return
        from .drag_geometry import hit_region
        loaded=self.state.document is not None
        on_page=bool(loaded and point is not None and self.canvas.bounds and self.canvas.bounds.contains(point))
        hit=None
        if on_page and self.annotation_preview is None:
            hit=hit_region(point,self.canvas.targets,self.canvas.active_target,8/self.canvas.zoom)
        if hit is not None:
            self.pick_region(hit[1],hit[2])
        field=self.fields.currentRow()>=0
        groups=menu_groups(self.state.tool,loaded,field,hit is not None,on_page,bool(self.state.template),self.undo_button.isEnabled(),self.redo_button.isEnabled())
        actions={
            'open':('Buka PDF',self.open_pdf,None),
            'pick':('Pilih region',lambda:self.interaction.setCurrentIndex(1),1),
            'draw':('Gambar ulang region',lambda:self.interaction.setCurrentIndex(2),2),
            'add':('Tambah region',lambda:self.interaction.setCurrentIndex(3),3),
            'move':('Geser region',lambda:self.interaction.setCurrentIndex(1),0),
            'resize':('Ubah ukuran (tarik sudut)',lambda:self.interaction.setCurrentIndex(1),2),
            'duplicate':('Duplikasi region',self.duplicate_canvas_region,5),
            'delete':('Hapus region',self.delete_canvas_region,6),
            'extract':('Uji pembacaan Before / After',self.run_extraction,4),
            'annotation':('Atur posisi anotasi',self.configure_annotation,None),
            'offset':('Offset manual',self.offset_annotation,None),
            'reset_annotation':('Reset anotasi parameter',self.reset_annotation,None),
            'render':('Render preview PDF',self.render_annotation,None),
            'new_layout':('Layout baru',lambda:self.create_layout(False),None),
            'duplicate_layout':('Duplikasi layout',lambda:self.create_layout(True),5),
            'add_field':('Tambah parameter',lambda:self.edit_parameter('add'),3),
            'delete_field':('Hapus parameter',lambda:self.edit_parameter('remove'),6),
            'detect':('Deteksi PDF',self.detect_layout,None),
            'pan':('Pan',lambda:self.interaction.setCurrentIndex(0),0),
            'zoom_in':('Zoom in',lambda:self.toolbar_zoom(1),7),
            'zoom_out':('Zoom out',lambda:self.toolbar_zoom(-1),8),
            'fit':('Fit Page',lambda:self.zoom.setCurrentText('Fit Page'),9),
            'undo':('Undo',lambda:self.history_move(False),None),
            'redo':('Redo',lambda:self.history_move(True),None),
            'properties':('Buka properti',self.show_canvas_properties,None),
            'shortcuts':('Keyboard Shortcut',self.show_shortcut_guide,None),
        }
        menu=QMenu(self)
        menu.setStyleSheet("""QMenu {background:#FFFFFF;color:#292B30;border:1px solid #E1E3E7;border-radius:9px;padding:6px;} QMenu::item {padding:7px 16px 7px 10px;border-radius:5px;} QMenu::item:selected {background:#F8E9EC;color:#850D1C;} QMenu::item:disabled {color:#A0A4AA;} QMenu::separator {height:1px;background:#E8EAED;margin:4px 8px;}""")
        callbacks={}
        for i,group in enumerate(groups):
            if i: menu.addSeparator()
            for key,enabled in group:
                label,callback,icon=actions[key]
                action=menu.addAction(self.canvas_icon(icon),label) if icon is not None else menu.addAction(label)
                action.setEnabled(bool(enabled)); callbacks[action]=callback
        menu.ensurePolished(); size=menu.sizeHint()
        screen=QApplication.screenAt(global_pos) or self.screen(); bounds=screen.availableGeometry()
        pos=QPoint(max(bounds.left(),min(global_pos.x(),bounds.right()-size.width()+1)),max(bounds.top(),min(global_pos.y(),bounds.bottom()-size.height()+1)))
        chosen=menu.exec(pos)
        if chosen in callbacks and chosen.isEnabled(): callbacks[chosen]()
        menu.deleteLater()

    def show_canvas_properties(self):
        self.panel_toggle.setChecked(True); self.tabs.setCurrentIndex(0)

    def pick_region(self, field, region):
        self.fields.setCurrentRow(field)
        self.region_list.setCurrentIndex(region)
        self.refresh_context()

    def edit_region(self,data):
        if self.state.tool != 'Extraction' or self.state.document is None or self.fields.currentRow()<0: return
        try:
            p = self.state.document[self.state.page]
            region=normalize_rect(self.state.page,data[1],p.rect.width,p.rect.height)
            action = 'add' if self.interaction.currentIndex()==3 or self.region_list.count()==0 else 'replace'
            if action == "replace" and self.state.current_field()["regions"][self.region_list.currentIndex()][0] != self.state.page:
                raise ValueError("Region terpilih berada di halaman lain. Pilih region halaman ini atau Tambah region.")
            self.state.edit_regions(action, self.region_list.currentIndex(), region)
            if action == 'add':
                self.region_list.blockSignals(True)
                self.region_list.addItem(f'Region {len(self.state.current_field()["regions"])} · Hal. {self.state.page+1}')
                self.region_list.setCurrentIndex(self.region_list.count()-1)
                self.region_list.blockSignals(False)
        except (ValueError, IndexError, KeyError) as exc:
            QMessageBox.warning(self,'Draft tidak diubah',str(exc))
        self.refresh_context()

    def sync_coordinates(self, *_):
        fields=(self.state.template or {}).get('fields',[])
        row=self.fields.currentRow(); index=self.region_list.currentIndex()
        regions=fields[row].get('regions',[]) if 0<=row<len(fields) else []
        valid=0<=index<len(regions)
        editable=valid and self.state.document is not None and self.state.tool=='Extraction'
        values=region_to_xywh(regions[index]) if valid else (0,0,0,0)
        for spin,value in zip(self.coordinate_inputs,values):
            spin.setValue(value); spin.setEnabled(editable)
        self.apply_coordinates.setEnabled(editable)

    def commit_coordinates(self):
        if not self.apply_coordinates.isEnabled(): return
        try:
            index=self.region_list.currentIndex()
            old=self.state.current_field()['regions'][index]
            region=xywh_to_region(old[0],*[spin.value() for spin in self.coordinate_inputs])
            self.state.edit_regions('replace',index,region)
        except (ValueError,IndexError,KeyError,TypeError) as exc:
            QMessageBox.warning(self,'Koordinat tidak diterapkan',str(exc)); return
        self.refresh_context()

    def region_action(self, action):
        try:
            index=self.region_list.currentIndex()
            if index<0: raise ValueError('Pilih region')
            if action=='coords':
                old=self.state.template['fields'][self.state.selected]['regions'][index]
                value,ok=QInputDialog.getText(self,'Koordinat normalisasi','x0, y0, x1, y1 (0–1)',text=', '.join(str(v) for v in old[1:]))
                if not ok: return
                self.state.edit_regions('replace',index,[old[0],*map(float,value.split(','))])
            else: self.state.edit_regions(action,index)
        except (ValueError,IndexError,KeyError,TypeError) as exc: QMessageBox.warning(self,'Region',str(exc))
        self.refresh_context()

    def toolbar_zoom(self, direction):
        self.canvas_zoom(direction,self.canvas.viewport().rect().center())

    def duplicate_canvas_region(self):
        if not self.extra_canvas_buttons['duplicate'].isEnabled(): return
        index=self.region_list.currentIndex()
        self.state.edit_regions('add',region=list(self.state.current_field()['regions'][index]))
        self.refresh_context(); self.region_list.setCurrentIndex(self.region_list.count()-1)

    def delete_canvas_region(self):
        if not self.extra_canvas_buttons['delete'].isEnabled(): return
        if QMessageBox.question(self,'Hapus region','Hapus region terpilih dari draft?') == QMessageBox.StandardButton.Yes:
            self.region_action('remove')

    def run_extraction(self):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            before,after=self.state.compare_extraction(self.ocr.isChecked())
            lines=[]
            for title,result in [('BEFORE',before),('AFTER',after)]:
                lines.extend([title,result['text'],str(result['aggregate_status']),str(result['validation']['status'])])
                lines.extend(f"Hal. {r['page']+1}: {r['status']} / {r['method']}" for r in result['regions'])
            self.properties.setPlainText('\n'.join(lines))
        except Exception as exc: self.properties.setPlainText('Uji gagal: '+str(exc))
        finally: QApplication.restoreOverrideCursor()

    def reset_draft(self):
        if self.state.dirty and QMessageBox.question(self,'Reset draft','Buang perubahan sementara?') != QMessageBox.StandardButton.Yes: return
        self.clear_annotation_preview(); self.state.reset_draft(); self.reload_fields()

    def open_pdf(self):
        path,_ = QFileDialog.getOpenFileName(self,'Pilih PDF','','PDF (*.pdf)')
        if path: self.load_pdf(path)

    def load_pdf(self,path):
        if self.state.dirty and QMessageBox.question(self,'Ganti PDF','Pertahankan draft sementara untuk PDF baru?') != QMessageBox.StandardButton.Yes: return False
        try: self.state.open_pdf(path)
        except Exception as exc:
            QMessageBox.warning(self,'PDF tidak dapat dibuka',str(exc) or type(exc).__name__); return False
        self.clear_annotation_preview(); self.recommend_template(); self.render_page(); return True

    def catalog_templates(self):
        manager = self.parent()
        return list(manager.all_templates()) if hasattr(manager, 'all_templates') else []

    def choose_template(self):
        choices = self.catalog_templates()
        if not choices:
            QMessageBox.information(self, 'Template', 'Katalog template tidak tersedia.'); return
        labels = [f"{t.get('name', '—')} [{t.get('id', '—')}]" for t in choices]
        current = next((i for i,t in enumerate(choices) if t.get('id') == (self.state.template or {}).get('id')), 0)
        label, ok = QInputDialog.getItem(self, 'Pilih template', 'Template lokal', labels, current, False)
        if ok: self.switch_template(choices[labels.index(label)])

    def switch_template(self, candidate):
        if self.state.dirty and QMessageBox.question(self, 'Ganti template', 'Buang perubahan draft sementara dan riwayat sesi?') != QMessageBox.StandardButton.Yes:
            return False
        self.clear_annotation_preview()
        self.state.switch_template(candidate)
        self.reload_fields()
        if self.state.document is not None: self.render_page()
        return True

    def recommend_template(self):
        from .workspace_state import exact_template_candidate
        from docmatch_app.templates.template_detection import detect_pdf
        result = detect_pdf(self.state.path, allow_visual=False)
        self.detection_label.setText(result.summary())
        self.detection_label.setToolTip('\n'.join(result.evidence))
        candidate = exact_template_candidate(result, self.catalog_templates())
        if candidate is None: return
        if candidate.get('id') == (self.state.template or {}).get('id'): return
        if self.state.dirty:
            self.detection_label.setText(result.summary() + '\nDraft dipertahankan; pilih manual.')
            return
        if QMessageBox.question(self, 'Template terdeteksi', f"Gunakan {candidate['name']}?\nRekomendasi saja, bukan validasi.") == QMessageBox.StandardButton.Yes:
            self.switch_template(candidate)

    def navigate(self,delta):
        self.state.move_page(delta); self.render_page()

    def canvas_zoom(self, direction, point):
        if self.state.document is None or self.canvas.drag: return
        levels = [50,75,100,125,150,200,300,400]
        current = self.state.zoom * 100
        candidates = [n for n in levels if (n > current + .01 if direction > 0 else n < current - .01)]
        if not candidates: return
        target = min(candidates) if direction > 0 else max(candidates)
        anchor = self.canvas.mapToScene(point)
        self.zoom.setCurrentText(f'{target}%')
        moved = self.canvas.mapFromScene(anchor) - point
        for bar, delta in ((self.canvas.horizontalScrollBar(), moved.x()), (self.canvas.verticalScrollBar(), moved.y())):
            bar.setValue(bar.value() + delta)

    def change_zoom(self,text):
        self.apply_zoom()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_toolbar_layout()

    def update_toolbar_layout(self):
        if not hasattr(self, 'toolbar_grid') or not hasattr(self, 'action_group'):
            return
        available = self.main_area.width() - 10 if hasattr(self, "main_area") else self.width() - 206
        required = self.view_group.minimumSizeHint().width() + self.action_group.minimumSizeHint().width() + 6
        compact = available < required
        mode = toolbar_mode(available,self.view_group.minimumSizeHint().width(),self.action_group.minimumSizeHint().width())
        if getattr(self, '_compact_toolbar', None) != compact:
            self._compact_toolbar = compact
            self.toolbar_grid.removeWidget(self.action_group)
            self.toolbar_grid.addWidget(self.action_group, 1 if compact else 0, 0 if compact else 1, Qt.AlignmentFlag.AlignRight)

        if mode != getattr(self,'_toolbar_mode',None):
            self._toolbar_mode=mode
            self.toolbar_content.setMinimumWidth(max(self.view_group.minimumSizeHint().width(),self.action_group.minimumSizeHint().width()) if mode=='scroll' else 0)
        self.toolbar_grid.activate()
        height=self.toolbar_content.minimumSizeHint().height()
        if mode=='scroll': height+=self.toolbar_scroll.horizontalScrollBar().sizeHint().height()
        self.toolbar_scroll.setFixedHeight(max(34,height))
        if hasattr(self, "canvas"): QTimer.singleShot(0,self.apply_zoom)

    def screen_changed(self, screen):
        geometry=screen.availableGeometry()
        mw,mh,_,_=window_bounds(geometry.width(),geometry.height())
        self.setMinimumSize(mw,mh)
        if not self.isMaximized():
            self.resize(min(self.width(),max(mw,geometry.width()-24)),min(self.height(),max(mh,geometry.height()-48)))
        QTimer.singleShot(0,self.update_toolbar_layout)

    def show_shortcut_guide(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('Panduan Keyboard Shortcut')
        dialog.resize(480, 380)
        layout = QVBoxLayout(dialog)
        heading = QLabel('Keyboard Shortcut')
        heading.setStyleSheet('font-size:18px;font-weight:bold;color:#850D1C')
        layout.addWidget(heading)
        layout.addWidget(QLabel('Gunakan tombol berikut untuk mempercepat pekerjaan.'))
        grid = QGridLayout(); grid.setSpacing(8); layout.addLayout(grid)
        for row, (key, description, _) in enumerate(self.shortcut_specs):
            grid.addWidget(QLabel(description), row, 0)
            key_label = QLabel(QKeySequence(key).toString(QKeySequence.SequenceFormat.NativeText))
            key_label.setStyleSheet('background:white;border:1px solid #D8DADF;border-radius:5px;padding:5px')
            grid.addWidget(key_label, row, 1)
        grid.addWidget(QLabel("Zoom pada dokumen"), len(self.shortcut_specs), 0)
        grid.addWidget(QLabel("Ctrl + roda mouse"), len(self.shortcut_specs), 1)
        grid.setColumnStretch(0, 1)
        layout.addStretch()
        close = QPushButton('Tutup'); close.clicked.connect(dialog.accept); layout.addWidget(close)
        dialog.exec()

    def navigation_resized(self,*_):
        self.update_toolbar_layout()
        QTimer.singleShot(0,self.apply_zoom)

    def reset_workspace_layout(self):
        for action in self.panel_menu.actions():
            if action.isCheckable(): action.setChecked(True)
        self.panel_toggle.setChecked(True)
        self.workspace_split.setSizes([190,max(300,self.width()-190)])
        self.split.setSizes([max(250,self.main_area.width()-320),320])
        self.property_split.setSizes([160,280,120,75])
        self.tabs.setCurrentIndex(0)
        self._section_sizes = DEFAULTS["sections"][:]
        self._inspector_width = 320
        self.layout_settings.remove(self.layout_key)
        self.navigation_resized()
        self.save_layout_preferences()

    def toggle_panel(self,visible):
        if not visible and self.split.sizes()[1]: self._inspector_width = self.split.sizes()[1]
        self.right.setVisible(visible)
        if visible and hasattr(self,"_inspector_width"):
            width = inspector_width(self.main_area.width()-16,self._inspector_width)
            self.split.setSizes([max(250,self.main_area.width()-width),width])
        QTimer.singleShot(0,self.apply_zoom)


    def apply_zoom(self):
        text=self.zoom.currentText()
        if text.startswith('Fit'):
            if self.state.document is None: return
            page=(self.annotation_preview or self.state.document)[self.state.page].rect
            viewport=self.canvas.viewport().size()
            z=max(1,viewport.width()-12)/page.width
            if text=='Fit Page': z=min(z,max(1,viewport.height()-12)/page.height)
        else: z=int(text.rstrip('%'))/100
        self.state.zoom=z; self.canvas.set_zoom(z)
        self.refresh_context(preserve_preview=True)

    def select_tool(self,tool):
        self.clear_annotation_preview(); self.state.select_tool(tool)
        self.group.button(TOOLS.index(tool)).setChecked(True)
        self.update_mode(); self.refresh_context()

    def render_page(self):
        if self.state.document is not None:
            self.canvas_stack.setCurrentWidget(self.canvas); self.canvas.show_page((self.annotation_preview or self.state.document)[self.state.page]); self.apply_zoom(); QTimer.singleShot(0,self.apply_zoom)
        self.refresh_context()

    def refresh_context(self,*_,preserve_preview=False):
        self.canvas.drag = None
        self.undo_button.setEnabled(self.state.history.cursor>0)
        self.redo_button.setEnabled(self.state.history.cursor<len(self.state.history.entries))
        s = self.state; t = s.template or {}; fields = t.get('fields',[]); i = self.fields.currentRow(); field = fields[i] if 0 <= i < len(fields) else {}
        self.heading.setText({"Extraction":"Properti pembacaan", "Annotation":"Properti anotasi", "Layout":"Properti layout"}[s.tool])
        self.template_label.setText(t.get('name','Belum dipilih'))
        self.page_label.setText(f'{s.page+1} / {len(s.document)}' if s.document is not None else '0 / 0')
        loaded = s.document is not None
        self.prev_button.setEnabled(loaded and s.page > 0)
        self.next_button.setEnabled(loaded and s.page + 1 < len(s.document))
        self.zoom.setEnabled(loaded); self.labels.setEnabled(loaded)
        self.reset_button.setEnabled(s.dirty)
        self.validate_button.setEnabled(bool(t)); self.publish_button.setEnabled(bool(t) and hasattr(self.parent(), 'path'))
        self.nav_validate.setEnabled(self.validate_button.isEnabled()); self.nav_publish.setEnabled(self.publish_button.isEnabled())
        self.template_info.setText(f"Informasi Template\n{t.get('name','—')}\nDraft: {'diubah' if s.dirty else 'bersih'}  |  History: {s.history.cursor}/{len(s.history.entries)}")
        policy=tool_policy(s.tool,loaded,bool(field),bool(field.get('regions')))
        for n,key in enumerate(('pan','pick','draw','add')):
            b=self.canvas_buttons.button(n); visible,enabled=policy[key]; b.setVisible(visible); b.setEnabled(enabled)
        for key,b in self.extra_canvas_buttons.items():
            visible,enabled=policy[key]; b.setVisible(visible); b.setEnabled(enabled)
        self.canvas_group_gaps['extract'].setVisible(policy['extract'][0])
        self.canvas_group_gaps['zoom_in'].setVisible(policy['zoom_in'][0])
        self.editor.setVisible(s.tool=='Extraction')
        self.annotation_editor.setVisible(s.tool=='Annotation')
        self.layout_editor.setVisible(s.tool=='Layout')
        self.editor.setEnabled(bool(field)); self.annotation_editor.setEnabled(bool(field))
        previous=self.region_list.currentIndex(); self.region_list.blockSignals(True); self.region_list.clear()
        for n,r in enumerate(field.get('regions',[])): self.region_list.addItem(f'Region {n+1} · Hal. {r[0]+1}')
        if self.region_list.count(): self.region_list.setCurrentIndex(max(0,min(previous,self.region_list.count()-1)))
        self.region_list.blockSignals(False); self.sync_coordinates()
        lines = [f"Template: {t.get('name','Belum dipilih')}", f"Parameter: {field.get('name','—')}"]
        if s.tool == 'Extraction': lines += ['Region:', str(field.get('regions',[]))]
        elif s.tool == 'Annotation': lines += ['Konfigurasi anotasi:', str(s.annotation_config()) if field else '—', self.annotation_summary if self.annotation_preview is not None else 'Klik Render Preview PDF untuk hasil terbaru.']
        else: lines += [f"Jenis: {t.get('kind','—')}", f"ID: {t.get('id','—')}", f"Profile: {t.get('profile','—')}"]
        self.context_summary.setText('\n'.join(lines[:2]) + (f"\nJumlah region: {len(field.get('regions',[]))}" if s.tool=='Extraction' else '\n'+'\n'.join(lines[2:])))
        if not preserve_preview: self.properties.setPlainText('Jalankan uji Before / After untuk membaca nilai aktual.' if s.tool=='Extraction' else self.annotation_summary if s.tool=='Annotation' and self.annotation_preview is not None else 'Gunakan aksi pada panel untuk melihat hasil.')
        if s.document is not None and self.annotation_preview is None:
            p = s.document[s.page]; regions=[]; active=None
            self.canvas.targets=[]; self.canvas.active_target=None
            if s.tool in ('Extraction','Layout','Annotation'):
                for index,f in enumerate(fields):
                    if s.tool == 'Annotation' and f is not field: continue
                    for ri,r in enumerate(f.get('regions',[])):
                        if r[0] == s.page:
                            rect=page_rect(r,p.rect.width,p.rect.height); selected=f is field and ri==self.region_list.currentIndex(); regions.append((rect,f['name'],selected)); self.canvas.targets.append((rect,index,ri)); active=rect if selected else active
                            if selected: self.canvas.active_target=(rect,index,ri)
            self.canvas.paint_regions(regions,active)
            # Hide labels independently of region geometry; keep legacy canvas unchanged.
            titles=[item for item in self.canvas.overlays if isinstance(item,QGraphicsSimpleTextItem)]
            for item,(_,_,selected) in zip(titles,regions):
                item.setVisible(self.labels.currentIndex()==1 or (self.labels.currentIndex()==0 and selected))
                font=QFont(item.font()); font.setPixelSize(11); item.setFont(font)
                item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations,True)
        self.status.setText(f'{s.path.name if s.path else "Belum ada PDF"} | Halaman {s.page+1 if s.document is not None else 0}/{len(s.document) if s.document is not None else 0} | Draft {"diubah" if s.dirty else "bersih"} — sementara; belum publish.')

    def done(self,result):
        if self.state.dirty and QMessageBox.question(self,'Tutup studio','Buang draft sementara?') != QMessageBox.StandardButton.Yes: return
        self.save_layout_preferences()
        self.clear_annotation_preview(); self.state.close(); super().done(result)
