"""Template Manager Foundation: light inspection-style workspace, local drafts only."""
from __future__ import annotations
import copy
import json
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QSignalBlocker
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPen, QColor
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QPushButton, QLineEdit, QListWidget, QListWidgetItem,
    QComboBox, QPlainTextEdit, QTabWidget, QWidget, QFrame, QSplitter,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QMessageBox, QFileDialog, QCheckBox, QInputDialog, QScrollArea, QSizePolicy)
from docmatch_app.templates.template_catalog import (default_catalog, default_path, read_catalog, write_catalog,
                              duplicate_template, KINDS, PROFILE_IDS)
from docmatch_app.templates.template_manager import read_templates, write_templates
from docmatch_app.templates import template_lifecycle as lifecycle
from docmatch_app.carriers.custom.custom_shipping import is_custom, clean_name, profile_id, labels as carrier_labels, display_name

# Same light palette, Segoe UI, cards and restrained accent as Pemeriksaan.
STYLE = '''QDialog,QWidget{background:#F3F4F6;color:#20232A;font-family:Segoe UI,Arial;font-size:12px}
QPushButton{background:white;border:1px solid #D8DADF;border-radius:6px;padding:6px 9px;min-height:24px}
QPushButton:hover{border-color:#850D1C;background:#FFF9FA}
QPushButton#primary{background:#850D1C;color:white;border:0;font-weight:700;padding:7px 12px}
QPushButton:disabled{background:#ECEEF1;color:#9199A4;border-color:#DFE2E7}
QPushButton#carrierTool{padding:0;min-height:0;font-size:18px;font-weight:600}
QPushButton#carrierTool:checked{background:#F6DCE0;border:1px solid #850D1C;color:#850D1C}
QPushButton#carrierTool:disabled{background:#ECEEF1;color:#9199A4;border-color:#DFE2E7}
QPushButton#templateMenuToggle{text-align:left;padding:4px 8px;min-height:22px;font-weight:600}
QScrollArea#templateActions{background:white;border:0}
QWidget#templateActionBody{background:white}
QFrame#inspectorPane{background:white;border:1px solid #E1E5EA;border-radius:7px}
QLabel#sectionTitle{background:white;color:#850D1C;font-weight:700}
QLabel#muted{color:#667382;background:transparent}
QLineEdit,QPlainTextEdit,QComboBox,QListWidget,QTableWidget{background:white;border:1px solid #D8DADF;border-radius:6px;padding:5px;selection-background-color:#F6DCE0;selection-color:#242424}
QListWidget::item{padding:10px 6px;border-bottom:1px solid #EEEEEE}
QListWidget::item:selected{background:#F6DCE0;color:#242424}
QTabWidget::pane{background:white;border:1px solid #E1E5EA;border-radius:6px}
QTabBar::tab{background:#F3F4F6;padding:9px 8px;font-weight:600;border-bottom:2px solid transparent}
QTabBar::tab:selected{color:#850D1C;border-bottom:2px solid #850D1C;background:white}
QHeaderView::section{background:#F3F4F6;color:#4B5563;border:0;border-bottom:1px solid #D8DADF;padding:7px;font-weight:600}
QTableWidget{gridline-color:#E5E7EB;alternate-background-color:#F9FAFB}'''


def visual_icon(kind):
    pix=QPixmap(64,64);pix.fill(Qt.GlobalColor.transparent)
    painter=QPainter(pix);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor('#850D1C'),3));painter.setBrush(Qt.BrushStyle.NoBrush)
    if kind=='classic':
        for x in (13,34):
            for y in (13,34):painter.drawRoundedRect(x,y,17,17,2,2)
    elif kind=='studio':
        painter.drawRoundedRect(8,12,48,40,3,3);painter.drawLine(8,22,56,22);painter.drawLine(20,22,20,52);painter.drawLine(44,22,44,52)
    elif kind=='simple':
        for y in (17,32,47):
            painter.drawEllipse(10,y-3,6,6);painter.drawLine(23,y,53,y)
    elif kind=='annotation':
        painter.drawLine(12,32,52,32);painter.drawLine(32,12,32,52)
        for x,y,dx,dy in [(12,32,7,0),(52,32,-7,0),(32,12,0,7),(32,52,0,-7)]:
            painter.drawLine(x,y,x+dx+dy,y+dy+dx);painter.drawLine(x,y,x+dx-dy,y+dy-dx)
    else:
        painter.drawRoundedRect(15,8,34,48,3,3)
        if kind=='new':painter.drawLine(24,32,40,32);painter.drawLine(32,24,32,40)
        else:
            for y in (22,32,42):painter.drawLine(22,y,42,y)
    painter.end();return pix

class VisualCard(QPushButton):
    def __init__(self,title,description,kind,parent=None):
        super().__init__(parent);self.setObjectName('visualCard');self.setAccessibleName(title);self.setAccessibleDescription(description)
        self.setMinimumHeight(190);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout=QVBoxLayout(self);layout.setContentsMargins(14,16,14,16);layout.setSpacing(8)
        icon=QLabel();icon.setPixmap(visual_icon(kind));icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading=QLabel(title);heading.setObjectName('cardHeading');heading.setWordWrap(True);heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        detail=QLabel(description);detail.setObjectName('cardDetail');detail.setWordWrap(True);detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for widget in (icon,heading,detail):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents);layout.addWidget(widget)
        layout.addStretch()

CARD_STYLE = """
QPushButton#visualCard {background:white;border:1px solid #D8DADF;border-radius:10px;padding:0;}
QPushButton#visualCard:hover,QPushButton#visualCard:focus {border:2px solid #850D1C;}
QPushButton#visualCard:checked {background:#FBE9ED;border:2px solid #850D1C;}
QPushButton#visualCard:disabled {background:#ECEEF1;border:1px solid #DFE2E7;}
QPushButton#visualCard QLabel {background:transparent;}
QLabel#cardHeading {font-size:16px;font-weight:700;color:#20232A;}
QLabel#cardDetail {font-size:13px;color:#667382;}
QPushButton#primary:disabled {background:#ECEEF1;color:#9199A4;border:1px solid #DFE2E7;}
"""

def label(text, style=None):
    w=QLabel(text);w.setTextFormat(Qt.TextFormat.PlainText);w.setWordWrap(True)
    if style:w.setObjectName(style)
    return w


def pane(title, controls=()):
    w=QFrame();w.setObjectName('inspectorPane');lay=QVBoxLayout(w);lay.setContentsMargins(12,12,12,12);lay.setSpacing(9)
    heading=label(title,'sectionTitle')
    if controls:
        row=QHBoxLayout();row.setContentsMargins(0,0,0,0);row.setSpacing(4)
        row.addWidget(heading,1)
        for control in controls:row.addWidget(control)
        lay.addLayout(row)
    else:lay.addWidget(heading)
    return w,lay


def carrier_tool(text, description):
    button=QPushButton(text);button.setObjectName('carrierTool');button.setFixedSize(30,30)
    button.setAutoDefault(False);button.setAccessibleName(description);button.setToolTip(description)
    return button


def pencil_icon():
    # Draw a high-DPI vector-style icon; no dependency on installed symbol fonts.
    pix=QPixmap(40,40);pix.setDevicePixelRatio(2);pix.fill(Qt.GlobalColor.transparent)
    painter=QPainter(pix);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor('#850D1C'),1.6,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
    painter.drawLine(4,12,13,3);painter.drawLine(13,3,17,7);painter.drawLine(17,7,8,16)
    painter.drawLine(8,16,3,17);painter.drawLine(3,17,4,12);painter.drawLine(11,5,15,9)
    painter.end();return QIcon(pix)


class TemplateActionsScroll(QScrollArea):
    def sizeHint(self):
        # Prefer the complete menu when there is room, but allow scrolling at small heights.
        content=self.widget()
        if content is None:return super().sizeHint()
        hint=content.sizeHint()
        return QSize(hint.width()+self.verticalScrollBar().sizeHint().width(),hint.height()+2*self.frameWidth())


class MetadataDialog(QDialog):
    def __init__(self,parent,template,duplicating,creating=False):
        super().__init__(parent);self.setWindowTitle('Tambah template' if creating else ('Duplikasi template' if duplicating else 'Edit metadata'));self.resize(480,300)
        lay=QVBoxLayout(self);form=QFormLayout();lay.addLayout(form)
        self.name=QLineEdit((template['name']+' — Salinan')[:120] if duplicating else template['name']);self.name.setMaxLength(120)
        self.kind=QComboBox();self.kind.addItems(KINDS);self.kind.setCurrentText(template['kind'])
        self.notes=QPlainTextEdit(template['notes']);self.notes.setPlaceholderText('Catatan untuk pengembangan template')
        form.addRow('Nama template',self.name);form.addRow('Jenis dokumen',self.kind);form.addRow('Catatan',self.notes)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.button(QDialogButtonBox.StandardButton.Save).setText('Simpan Draft');buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Batal');lay.addWidget(buttons)
        buttons.accepted.connect(self.check);buttons.rejected.connect(self.reject)
    def check(self):
        if not self.name.text().strip() or len(self.notes.toPlainText())>4000:
            QMessageBox.warning(self,'Data belum valid','Nama wajib diisi; catatan maksimal 4000 karakter.');return
        self.accept()
    def values(self):return {'name':self.name.text().strip(),'kind':self.kind.currentText(),'notes':self.notes.toPlainText()}


class TemplateWorkspace(QDialog):
    def __init__(self,parent=None,path=None):
        super().__init__(parent);self.setWindowTitle('DocMatch v1.8.38.3.9.3 — Template Manager (Offline)');self.resize(1100,740);self.setMinimumSize(780,520)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint,True)
        self.setStyleSheet(STYLE);self.path=Path(path) if path is not None else default_path();self.builtins=default_catalog();self.data=self.load_catalog_or_recover()
        self.current=None;self.mode="classic"
        main=QVBoxLayout(self);main.setContentsMargins(12,12,12,12);main.setSpacing(9)
        header=QHBoxLayout();brand=label('DocMatch');brand.setStyleSheet('font-size:18px;font-weight:800;color:#850D1C');header.addWidget(brand)
        title=label('Template Manager');title.setStyleSheet('font-size:18px;font-weight:700');header.addWidget(title);header.addStretch(1)
        studio=QPushButton('Universal Studio');studio.clicked.connect(self.open_studio);header.addWidget(studio)
        detect=QPushButton('Deteksi PDF');detect.clicked.connect(self.detect_sample);header.addWidget(detect)
        back=QPushButton('Kembali');back.clicked.connect(self.reject);header.addWidget(back);main.addLayout(header)
        main.addWidget(label('Kelola katalog, area field, layout, aturan pembandingan, validasi, backup dan riwayat draft. Template bawaan hanya baca. Draft lulus dapat dipilih di Pemeriksaan untuk PDF B yang telah diuji.','muted'))
        split=QSplitter(Qt.Orientation.Horizontal);split.setChildrenCollapsible(False);main.addWidget(split,1)
        self.remove_carrier=carrier_tool('−','Hapus Shipping Line custom terpilih')
        self.add_carrier=carrier_tool('+','Tambah Shipping Line')
        self.edit_carrier=carrier_tool('','Aktifkan mode edit Shipping Line');self.edit_carrier.setIcon(pencil_icon());self.edit_carrier.setIconSize(QSize(20,20));self.edit_carrier.setCheckable(True)
        self.remove_carrier.setEnabled(False);self.add_carrier.setEnabled(False)
        self.remove_carrier.clicked.connect(self.delete_carrier);self.add_carrier.clicked.connect(self.create_carrier);self.edit_carrier.toggled.connect(self.refresh_carrier_actions)
        left,ll=pane('Shipping Line',(self.remove_carrier,self.add_carrier,self.edit_carrier));left.setMinimumWidth(205)
        self.search=QLineEdit();self.search.setPlaceholderText('Cari shipping line...');ll.addWidget(self.search)
        self.carriers=QListWidget();ll.addWidget(self.carriers,1);split.addWidget(left)
        middle,ml=pane('Varian Template');middle.setMinimumWidth(220);self.variants=QListWidget();self.variants.setMinimumHeight(90);ml.addWidget(self.variants,1)
        self.menu_toggle=QPushButton();self.menu_toggle.setObjectName('templateMenuToggle');self.menu_toggle.setCheckable(True);self.menu_toggle.setAutoDefault(False);ml.addWidget(self.menu_toggle)
        self.template_actions=TemplateActionsScroll();self.template_actions.setObjectName('templateActions');self.template_actions.setWidgetResizable(True);self.template_actions.setFrameShape(QFrame.Shape.NoFrame);self.template_actions.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);self.template_actions.setMinimumHeight(100);self.template_actions.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Preferred)
        actions=QWidget();actions.setObjectName('templateActionBody');al=QVBoxLayout(actions);al.setContentsMargins(0,0,2,0);al.setSpacing(5)
        self.add_template=QPushButton('Tambah Template');al.addWidget(self.add_template)
        self.duplicate=QPushButton('Duplikasi sebagai Draft');self.duplicate.setObjectName('primary');al.addWidget(self.duplicate)
        self.edit=QPushButton('Edit metadata');al.addWidget(self.edit);self.annotation=QPushButton('Annotation Layout Editor');al.addWidget(self.annotation);self.visual=QPushButton('Visual Field Editor');al.addWidget(self.visual);self.comparison=QPushButton('Comparison Rules Editor');al.addWidget(self.comparison);self.validation=QPushButton('Template Validation');al.addWidget(self.validation);self.multi_validation=QPushButton('Multi-Sample Validation');al.addWidget(self.multi_validation);self.remove=QPushButton('Hapus Draft');al.addWidget(self.remove)
        self.publish=QPushButton('Publish & Aktifkan');al.addWidget(self.publish);self.publish.clicked.connect(lambda:self.change_activation(True))
        self.deactivate=QPushButton('Nonaktifkan Template');al.addWidget(self.deactivate);self.deactivate.clicked.connect(lambda:self.change_activation(False))
        self.template_actions.setWidget(actions);ml.addWidget(self.template_actions);self.menu_toggle.toggled.connect(self.set_template_menu_expanded);self.set_template_menu_expanded(False);split.addWidget(middle)
        right,rl=pane('Detail Template');right.setMinimumWidth(320);split.addWidget(right);split.setSizes([220,270,570])
        self.title=label('Pilih template');self.title.setStyleSheet('font-size:17px;font-weight:700;background:white');rl.addWidget(self.title)
        self.state=label('','muted');rl.addWidget(self.state)
        self.tabs=QTabWidget();rl.addWidget(self.tabs,1)
        summary=QWidget();sl=QVBoxLayout(summary);self.details=label('');sl.addWidget(self.details);self.notes=label('','muted');sl.addWidget(self.notes);sl.addStretch(1);self.tabs.addTab(summary,'Informasi')
        fields=QWidget();fl=QVBoxLayout(fields);fl.addWidget(label('Area dasar / area draft. Gunakan Visual Field Editor untuk mengubah region dan menguji teks. Aturan dinamis dan OCR belum terintegrasi.','muted'))
        self.table=QTableWidget(0,3);self.table.setHorizontalHeaderLabels(['Parameter','Halaman','Region (x0, y0, x1, y1)']);self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.table.setAlternatingRowColors(True);self.table.verticalHeader().setVisible(False)
        hh=self.table.horizontalHeader();hh.setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch);hh.setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents);hh.setSectionResizeMode(2,QHeaderView.ResizeMode.Interactive);self.table.setColumnWidth(2,190);fl.addWidget(self.table,1);self.field_subset=QPushButton('Pilih Parameter Override');self.field_subset.clicked.connect(self.edit_field_subset);fl.addWidget(self.field_subset);self.tabs.addTab(fields,'Field & Parameter')
        management=QWidget();mg=QVBoxLayout(management)
        mg.addWidget(label('Transfer template & backup','sectionTitle'))
        mg.addWidget(label('Impor membuat draft baru. Backup menyimpan semua draft dan riwayat, bukan PDF sumber. Restore backup mengganti daftar draft aktif; salinan pengaman dibuat lebih dahulu.','muted'))
        for text,slot in [('Impor Template JSON',self.import_draft),('Ekspor Template Terpilih',self.export_draft),('Backup Seluruh Katalog',self.backup_all),('Restore Backup Katalog',self.restore_all),('Arsipkan Riwayat',self.archive_revisions)]:
            btn=QPushButton(text);btn.clicked.connect(slot);mg.addWidget(btn)
            if text=='Ekspor Template Terpilih':self.export_button=btn
        mg.addStretch(1);self.tabs.addTab(management,'Impor / Backup')
        hist=QWidget();hl=QVBoxLayout(hist);hl.addWidget(label('Riwayat versi draft · waktu UTC','sectionTitle'))
        self.history_all=QCheckBox('Tampilkan semua draft, termasuk yang dihapus');self.history_all.setChecked(True);hl.addWidget(self.history_all)
        self.history_table=QTableWidget(0,4);self.history_table.setHorizontalHeaderLabels(['Revisi','Template','Aksi','Waktu UTC']);self.history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);self.history_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection);self.history_table.verticalHeader().hide();self.history_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch);self.history_table.setAlternatingRowColors(True);hl.addWidget(self.history_table,1)
        self.history_detail=label('Pilih revisi untuk melihat detail.','muted');hl.addWidget(self.history_detail)
        hr=QHBoxLayout();self.history_view=QPushButton('Lihat Snapshot');self.history_restore=QPushButton('Restore Revisi');hr.addWidget(self.history_view);hr.addWidget(self.history_restore);hl.addLayout(hr)
        self.history_all.toggled.connect(self.refresh_history);self.history_table.itemSelectionChanged.connect(self.show_history_detail);self.history_view.clicked.connect(self.view_revision);self.history_restore.clicked.connect(self.restore_selected_revision);self.tabs.addTab(hist,'Riwayat Versi')
        footer=QHBoxLayout();self.status=label('100% Offline · Katalog lokal','muted');footer.addWidget(self.status,1);aliases=QPushButton('Alias Parameter (Lama)');aliases.clicked.connect(self.open_aliases);footer.addWidget(aliases);main.addLayout(footer)
        self.search.textChanged.connect(self.refresh_carriers);self.carriers.currentItemChanged.connect(self.refresh_variants);self.variants.currentItemChanged.connect(self.show_template)
        self.validation.clicked.connect(self.edit_validation);self.multi_validation.clicked.connect(self.edit_multi_validation);self.annotation.clicked.connect(self.edit_annotation);self.visual.clicked.connect(self.edit_visual);self.comparison.clicked.connect(self.edit_comparison);self.add_template.clicked.connect(self.create_draft);self.duplicate.clicked.connect(self.clone);self.edit.clicked.connect(self.edit_metadata);self.remove.clicked.connect(self.delete_draft)
        self.refresh_carriers()
        switch=QPushButton('Ganti Mode');switch.clicked.connect(self.choose_mode);header.insertWidget(3,switch)
        self.classic_split=split
        self.simple_panel=QWidget();self.simple_panel.setStyleSheet(CARD_STYLE)
        simple=QVBoxLayout(self.simple_panel);simple.setContentsMargins(18,12,18,12);simple.setSpacing(16)
        selector=QFrame();selector.setObjectName('inspectorPane');form=QFormLayout(selector);form.setContentsMargins(18,16,18,16);form.setSpacing(12)
        self.simple_carrier=QComboBox();self.simple_variant=QComboBox()
        for combo in (self.simple_carrier,self.simple_variant):combo.setMinimumHeight(34)
        form.addRow('Shipping Line',self.simple_carrier);form.addRow('Template',self.simple_variant)
        self.simple_state=label('','muted');form.addRow(self.simple_state);simple.addWidget(selector)
        heading=label('Apa yang ingin Anda lakukan?');heading.setStyleSheet('font-size:18px;font-weight:700;color:#850D1C;background:transparent');simple.addWidget(heading)
        self.simple_buttons=[];cards=QHBoxLayout();cards.setSpacing(14)
        for title,description,kind,action in [('Perbaiki Pembacaan PDF','Atur region dan uji hasil pembacaan.','extraction',self.edit_guided_visual),('Perbaiki Posisi Anotasi','Atur textbox dan garis, lalu periksa preview.','annotation',self.edit_guided_annotation),('Buat Template Layout Baru','Duplikasi template terdekat atau buat draft baru.','new',self.simple_new)]:
            button=VisualCard(title,description,kind);button.clicked.connect(lambda checked=False,a=action:self.simple_action(a));cards.addWidget(button,1);self.simple_buttons.append(button)
        simple.addLayout(cards)
        actions=QHBoxLayout();actions.setSpacing(14)
        self.simple_validate=QPushButton('Validasi Template');self.simple_validate.setMinimumHeight(38);self.simple_validate.clicked.connect(lambda:self.simple_action(self.edit_validation));actions.addWidget(self.simple_validate,1)
        self.simple_publish=QPushButton('Publish && Aktifkan');self.simple_publish.setMinimumHeight(38);self.simple_publish.setObjectName('primary');self.simple_publish.clicked.connect(lambda:self.simple_action(lambda:self.change_activation(True)));actions.addWidget(self.simple_publish,1);simple.addLayout(actions)
        simple.addWidget(label('Validasi lengkap tetap wajib sebelum aktivasi.','muted'))
        advanced=QPushButton('Pengaturan Lanjutan (Classic Mode)');advanced.clicked.connect(lambda:self.set_mode('classic'));simple.addWidget(advanced,0,Qt.AlignmentFlag.AlignRight);simple.addStretch()
        main.insertWidget(main.indexOf(split)+1,self.simple_panel,1);self.simple_panel.hide()
        self.simple_carrier.currentIndexChanged.connect(self.simple_select_carrier);self.simple_variant.currentIndexChanged.connect(self.simple_select_variant)
        self.sync_simple()
    def open_studio(self):
        try:
            from docmatch_app.ui.template_studio.workspace_window import StudioWindow
            StudioWindow(self,self.current).exec()
        except Exception as exc:
            QMessageBox.warning(self,'Studio gagal dibuka',str(exc) or type(exc).__name__)
    def choose_mode(self):
        dlg=QDialog(self);dlg.setWindowTitle('Pilih Mode Template Manager');dlg.setStyleSheet(STYLE+CARD_STYLE);dlg.resize(900,390)
        lay=QVBoxLayout(dlg);lay.setContentsMargins(24,20,24,20);lay.setSpacing(14)
        brand=label('DocMatch');brand.setAlignment(Qt.AlignmentFlag.AlignCenter);brand.setStyleSheet('font-size:24px;font-weight:700;color:#850D1C;background:transparent');lay.addWidget(brand)
        heading=label('Pilih tampilan yang ingin digunakan');heading.setAlignment(Qt.AlignmentFlag.AlignCenter);lay.addWidget(heading)
        cards=QHBoxLayout();cards.setSpacing(14);selected=[self.mode];buttons=[]
        for title,description,mode in [('Classic Mode','Pengaturan lengkap untuk kebutuhan lanjutan.','classic'),('Simple Mode','Panduan sederhana untuk penggunaan umum.','simple'),('Universal Studio','Pengembangan template dalam satu workspace.','studio')]:
            button=VisualCard(title,description,mode);button.setCheckable(True);button.setAutoExclusive(True);button.setChecked(mode==selected[0]);button.clicked.connect(lambda checked=False,m=mode:selected.__setitem__(0,m));cards.addWidget(button,1);buttons.append(button)
        lay.addLayout(cards)
        footer=QHBoxLayout();cancel=QPushButton('Batal');cancel.clicked.connect(dlg.reject);footer.addWidget(cancel,1)
        proceed=QPushButton('Lanjutkan →');proceed.setObjectName('primary');proceed.clicked.connect(dlg.accept);footer.addWidget(proceed,1);lay.addLayout(footer)
        result=dlg.exec()
        if result:
            if selected[0]=='studio':
                self.open_studio()
            else:
                self.set_mode(selected[0])
        return result
    def set_mode(self,mode):
        if mode not in ('classic','simple'):raise ValueError('Mode tidak dikenal.')
        key=self.current['id'] if self.current else None
        self.mode=mode
        if mode=='simple' and self.search.text():
            with QSignalBlocker(self.search):self.search.clear()
            self.refresh_carriers()
            if key:self.select_template(key)
        self.classic_split.setVisible(mode=='classic');self.simple_panel.setVisible(mode=='simple')
        self.sync_simple()
    def sync_simple(self,*_):
        if not hasattr(self,'simple_carrier'):return
        for combo,source in [(self.simple_carrier,self.carriers),(self.simple_variant,self.variants)]:
            with QSignalBlocker(combo):
                combo.clear()
                for i in range(source.count()):
                    item=source.item(i);combo.addItem(item.text().replace('\n',' · '),item.data(Qt.ItemDataRole.UserRole))
                item=source.currentItem()
                combo.setCurrentIndex(combo.findData(item.data(Qt.ItemDataRole.UserRole)) if item else -1)
        self.simple_publish.setToolTip(self.publish.toolTip())
        self.simple_state.setText(self.state.text());self.simple_validate.setEnabled(self.validation.isEnabled());self.simple_publish.setEnabled(self.publish.isEnabled())
        for b in self.simple_buttons:b.setEnabled(self.current is not None)
    def _select_by_id(self,combo,source,index):
        if index<0:return
        key=combo.itemData(index)
        for i in range(source.count()):
            if source.item(i).data(Qt.ItemDataRole.UserRole)==key:
                source.setCurrentRow(i);break
        self.sync_simple()
    def simple_select_carrier(self,index):
        self._select_by_id(self.simple_carrier,self.carriers,index)
    def simple_select_variant(self,index):
        self._select_by_id(self.simple_variant,self.variants,index)
    def simple_new(self):
        answer=QMessageBox.question(self,'Buat layout baru','Duplikasi template terpilih? Pilih No untuk membuat draft baru.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No|QMessageBox.StandardButton.Cancel)
        if answer==QMessageBox.StandardButton.Yes:self.clone()
        elif answer==QMessageBox.StandardButton.No:self.create_draft()
    def simple_action(self,action):
        if action in (self.edit_visual,self.edit_guided_visual,self.edit_annotation,self.edit_guided_annotation) and self.current and self.current['builtin']:
            if QMessageBox.question(self,'Template bawaan','Buat salinan draft terlebih dahulu?')!=QMessageBox.StandardButton.Yes:return
            if not self.clone():return
            if not self.current or self.current['builtin']:return
        action();self.sync_simple()
    def set_template_menu_expanded(self, expanded):
        self.template_actions.setVisible(expanded)
        self.menu_toggle.setText('▾  Sembunyikan menu template' if expanded else '▸  Tampilkan menu template')
        self.menu_toggle.setAccessibleName('Sembunyikan menu template' if expanded else 'Tampilkan menu template')

    def selected_carrier(self):
        item=self.carriers.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def refresh_carrier_actions(self,*_):
        editing=self.edit_carrier.isChecked();profile=self.selected_carrier()
        self.add_carrier.setEnabled(editing)
        self.remove_carrier.setEnabled(editing and is_custom(profile))
        self.edit_carrier.setToolTip('Nonaktifkan mode edit Shipping Line' if editing else 'Aktifkan mode edit Shipping Line')
        self.edit_carrier.setAccessibleName(self.edit_carrier.toolTip())
        self.remove_carrier.setToolTip('Hapus Shipping Line custom terpilih' if is_custom(profile) else 'Shipping Line bawaan tidak dapat dihapus')

    def detect_sample(self):
        from docmatch_app.templates.template_detection import detect_pdf
        from PySide6.QtWidgets import QApplication
        path,_=QFileDialog.getOpenFileName(self,'Deteksi varian PDF','','PDF (*.pdf)')
        if not path:return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:result=detect_pdf(path)
        finally:QApplication.restoreOverrideCursor()
        self.status.setText(result.summary())
        self.status.setToolTip('\n'.join(result.evidence))
        if result.variant and result.recognized:
            self.select_template(result.variant)
            self.tabs.setCurrentIndex(0)
            QMessageBox.information(self,'Varian terdeteksi',result.summary()+'\n\nTemplate bawaan ditampilkan. Ini bukan bukti validasi atau izin penggunaan draft pada PDF baru.')
        else:
            QMessageBox.information(self,'Deteksi PDF',result.summary()+'\n'+'\n'.join(result.evidence)+'\nPilih varian secara manual. Katalog tidak diubah.')

    def load_catalog_or_recover(self):
        try:return read_catalog(self.path)
        except (ValueError,UnicodeError,RecursionError,TypeError) as exc:
            if QMessageBox.question(self,'Katalog tidak dapat dibaca',str(exc)+'\n\nPulihkan dari backup JSON? File rusak akan disalin terlebih dahulu.')!=QMessageBox.StandardButton.Yes:raise
            path,_=QFileDialog.getOpenFileName(self,'Pilih Backup Katalog','','Backup JSON (*.json)')
            if not path:raise
            data,saved=lifecycle.recover_corrupt_catalog(self.path,path)
            QMessageBox.information(self,'Pemulihan berhasil','Salinan file rusak:\n'+str(saved))
            return data
    def all_templates(self):return self.builtins+self.data['drafts']
    def refresh_carriers(self,*_):
        prev=self.carriers.currentItem();key=prev.data(Qt.ItemDataRole.UserRole) if prev else None
        query=self.search.text().casefold();self.carriers.blockSignals(True);self.carriers.clear();selected=0
        for profile,name in carrier_labels(self.data).items():
            if query not in name.casefold() and query not in profile.casefold():continue
            count=sum(t['profile']==profile for t in self.all_templates());item=QListWidgetItem(f'{name}\n{count} template'+(' · Custom' if is_custom(profile) else ''));item.setData(Qt.ItemDataRole.UserRole,profile)
            if profile==key:selected=self.carriers.count()
            self.carriers.addItem(item)
        self.carriers.setCurrentRow(selected if self.carriers.count() else -1);self.carriers.blockSignals(False);self.refresh_variants()
    def refresh_variants(self,*_,select_id=None):
        old=self.variants.currentItem();wanted=select_id or (old.data(Qt.ItemDataRole.UserRole) if old else None)
        carrier=self.carriers.currentItem();profile=carrier.data(Qt.ItemDataRole.UserRole) if carrier else None
        self.variants.blockSignals(True);self.variants.clear();selected=0
        for t in self.all_templates():
            if t['profile']!=profile:continue
            item=QListWidgetItem(t['name']+'\n'+('Bawaan · read-only' if t['builtin'] else 'Draft lokal'));item.setData(Qt.ItemDataRole.UserRole,t['id']);item.setToolTip(t['name'])
            if t['id']==wanted:selected=self.variants.count()
            self.variants.addItem(item)
        self.variants.setCurrentRow(selected if self.variants.count() else -1);self.variants.blockSignals(False);self.show_template()
    def show_template(self,*_):
        self.refresh_carrier_actions()
        item=self.variants.currentItem();key=item.data(Qt.ItemDataRole.UserRole) if item else None;self.current=next((t for t in self.all_templates() if t['id']==key),None);t=self.current
        self.add_template.setEnabled(self.carriers.currentItem() is not None);self.export_button.setEnabled(t is not None);self.refresh_history();self.validation.setEnabled(bool(t and not t['builtin']));self.multi_validation.setEnabled(bool(t and not t['builtin']));self.visual.setEnabled(bool(t and not t['builtin']));self.comparison.setEnabled(bool(t and not t['builtin']));self.annotation.setEnabled(bool(t and not t['builtin']));self.duplicate.setEnabled(t is not None);self.edit.setEnabled(bool(t and not t['builtin']));self.remove.setEnabled(bool(t and not t['builtin']));self.table.setRowCount(0);self.field_subset.setEnabled(bool(t and not t['builtin']))
        from docmatch_app.templates.template_activation import is_active, activation_blockers
        active=is_active(self.data,t)
        reasons=activation_blockers(t)
        self.publish.setEnabled(not reasons and not active)
        self.publish.setToolTip('\n'.join(reasons) or ('Sudah aktif' if active else 'Siap publish'))
        self.deactivate.setEnabled(active)
        if not t:
            self.title.setText('Tidak ada template');self.state.clear();self.details.clear();self.notes.clear();self.sync_simple();return
        self.title.setText(t['name'])
        proof=t.get('validation')
        if t['builtin']:state='Template bawaan · hanya baca'
        elif proof:
            count=len(proof.get('samples',[None]));state=f'Draft · lulus {count} sampel · '+('reuse layout aktif' if proof.get('layout') else 'PDF tervalidasi saja')
        else:state='Draft · belum tervalidasi / tidak tersedia di Pemeriksaan'
        self.state.setText(('AKTIF PRODUKSI · ' if active else '')+state+(' | Publish: '+ '; '.join(reasons) if reasons and not t['builtin'] else ''))
        self.details.setText(f"Shipping line: {display_name(t)}\nJenis dokumen: {t['kind']}\nParameter katalog: {len(t['fields'])}\nAturan pembandingan draft: {len(t.get('comparison_rules',{}))}\nID: {t['id']}")
        self.notes.setText(t['notes'] or 'Belum ada catatan.')
        rows=[]
        for f in t['fields']:
            for r in f['regions'] or [None]:
                rows.append((f['name'],str(r[0]+1) if r else '—',', '.join(f'{v:.3f}' for v in r[1:]) if r else 'Dinamis / belum dipetakan'))
        self.table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row):self.table.setItem(i,j,QTableWidgetItem(value))
        self.sync_simple()
    def change_activation(self, enabled):
        from docmatch_app.templates.template_activation import set_active
        if not self.current or self.current['builtin']:return
        action='Aktifkan' if enabled else 'Nonaktifkan'
        message=('Template aktif dengan cakupan sampel atau sidik layout yang bertabrakan akan diganti. Layout lain tetap aktif. Pemeriksaan tetap memerlukan PDF kompatibel dan konfirmasi.' if enabled else 'Template tetap tersimpan dan dapat dipilih manual jika valid.')
        if QMessageBox.question(self,action+' Template',message)!=QMessageBox.StandardButton.Yes:return
        try:data=set_active(self.data,self.current['id'],enabled)
        except ValueError as exc:QMessageBox.warning(self,'Aktivasi ditolak',str(exc));return
        if self.commit(data,self.current['id'],'publish' if enabled else 'deactivate'):
            self.status.setText(action+' template berhasil · katalog lokal')

    def select_template(self,key):
        t=next((d for d in self.all_templates() if d['id']==key),None)
        if t is not None:
            self.search.clear()
            for i in range(self.carriers.count()):
                if self.carriers.item(i).data(Qt.ItemDataRole.UserRole)==t['profile']:
                    self.carriers.setCurrentRow(i);break
        self.refresh_variants(select_id=key)
    def commit(self,data,select_id=None,action='edit'):
        try:self.data=lifecycle.commit_catalog(self.path,self.data,data,action)
        except Exception as exc:QMessageBox.critical(self,'Gagal menyimpan draft',str(exc));return False
        self.refresh_carriers();
        if select_id:self.select_template(select_id)
        self.sync_simple();self.status.setText('Draft & riwayat tersimpan lokal · pilih ulang setelah validasi');return True
    def edit_field_subset(self):
        from docmatch_app.templates.template_integration import select_override_fields
        from docmatch_app.core.comparison.waybill_rules import profile_field_names
        if not self.current or self.current['builtin']:return
        dlg=QDialog(self);dlg.setWindowTitle('Pilih Parameter Override');dlg.resize(500,520)
        layout=QVBoxLayout(dlg);layout.addWidget(label('Centang parameter yang ingin dipetakan. Custom hanya membaca parameter ini; tidak ada preset pengganti.' if is_custom(self.current['profile']) else 'Centang field yang ingin dikendalikan draft. Field lain kembali ke preset bawaan. Perubahan membatalkan validasi.','muted'))
        items=QListWidget();existing={f['name'] for f in self.current['fields']}
        for name in profile_field_names(self.current['profile']):
            item=QListWidgetItem(name);item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable);item.setCheckState(Qt.CheckState.Checked if name in existing else Qt.CheckState.Unchecked);items.addItem(item)
        layout.addWidget(items,1);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dlg.accept);buttons.rejected.connect(dlg.reject);layout.addWidget(buttons)
        if not dlg.exec():return
        names=[items.item(i).text() for i in range(items.count()) if items.item(i).checkState()==Qt.CheckState.Checked]
        try:updated=select_override_fields(self.current,names)
        except ValueError as exc:QMessageBox.warning(self,'Parameter tidak valid',str(exc));return
        if updated=={k:v for k,v in self.current.items() if k!='validation'}:return
        if QMessageBox.question(self,'Simpan subset','Field yang tidak dicentang beserta aturan draft-nya akan dihapus. Simpan perubahan?')!=QMessageBox.StandardButton.Yes:return
        data=copy.deepcopy(self.data);data['drafts']=[updated if d['id']==updated['id'] else d for d in data['drafts']];self.commit(data,updated['id'])

    def create_carrier(self):
        if not self.edit_carrier.isChecked():return
        raw,ok=QInputDialog.getText(self,'Tambah Shipping Line','Nama shipping line baru:')
        if not ok:return
        try:
            name=clean_name(raw);profile=profile_id(name)
            if profile in carrier_labels(self.data):raise ValueError('Shipping line sudah ada. Pilih dari daftar untuk menambah varian.')
        except ValueError as exc:QMessageBox.warning(self,'Nama tidak valid',str(exc));return
        dlg=MetadataDialog(self,{'name':'Standard '+name[:100],'kind':KINDS[0],'notes':''},False,True)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        try:d=lifecycle.new_template(profile,**dlg.values(),shipping_line=name)
        except ValueError as exc:QMessageBox.warning(self,'Draft tidak valid',str(exc));return
        data=copy.deepcopy(self.data);data['drafts'].append(d)
        if self.commit(data,d['id'],'create'):
            QMessageBox.information(self,'Shipping line ditambahkan','Pilih parameter, petakan area value melalui Visual Field Editor, lalu validasi PDF. Shipping line custom tidak memiliki koordinat bawaan.')
    def confirm_carrier_delete(self, name, count):
        dialog=QMessageBox(self);dialog.setWindowTitle('Hapus Shipping Line');dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(f'Hapus Shipping Line "{name}" beserta {count} varian template lokal?')
        dialog.setInformativeText('Semua varian akan dihapus dari katalog aktif. Konfigurasi dapat dipulihkan melalui Riwayat Versi, tetapi harus divalidasi ulang. PDF sumber tidak dihapus.')
        dialog.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No);dialog.setDefaultButton(QMessageBox.StandardButton.No)
        return dialog.exec()==QMessageBox.StandardButton.Yes

    def delete_carrier(self):
        profile=self.selected_carrier()
        if not self.edit_carrier.isChecked() or not is_custom(profile):return
        try:data=lifecycle.remove_custom_carrier(self.data,profile)
        except ValueError as exc:QMessageBox.warning(self,'Shipping Line tidak dapat dihapus',str(exc));return
        count=len(self.data['drafts'])-len(data['drafts']);name=carrier_labels(self.data)[profile]
        if not self.confirm_carrier_delete(name,count):return
        if self.commit(data,action='delete'):
            self.status.setText(f'{name}: {count} varian dihapus · tersedia di Riwayat Versi')

    def create_draft(self):
        carrier=self.carriers.currentItem()
        if not carrier:return
        profile=carrier.data(Qt.ItemDataRole.UserRole)
        dlg=MetadataDialog(self,{'name':'Template Baru','kind':KINDS[0],'notes':''},False,True)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        try:d=lifecycle.new_template(profile,**dlg.values(),shipping_line=carrier_labels(self.data)[profile] if is_custom(profile) else None)
        except Exception as exc:QMessageBox.warning(self,'Draft tidak valid',str(exc));return
        data=copy.deepcopy(self.data);data['drafts'].append(d);self.commit(data,d['id'],'create')
    def import_draft(self):
        path,_=QFileDialog.getOpenFileName(self,'Impor Template','','Template JSON (*.json)')
        if not path:return
        try:d=lifecycle.import_template(path)
        except Exception as exc:QMessageBox.warning(self,'Impor ditolak',str(exc));return
        data=copy.deepcopy(self.data);data['drafts'].append(d)
        self.commit(data,d['id'],'import')
    def export_draft(self):
        if not self.current:return
        path,_=QFileDialog.getSaveFileName(self,'Ekspor Template','template.json','Template JSON (*.json)')
        if not path:return
        try:lifecycle.export_template(path,self.current,self.path)
        except Exception as exc:QMessageBox.warning(self,'Ekspor gagal',str(exc));return
        self.status.setText('Template diekspor · tanpa status lulus')
    def backup_all(self):
        path,_=QFileDialog.getSaveFileName(self,'Backup Katalog','docmatch-template-backup.json','Backup JSON (*.json)')
        if not path:return
        try:lifecycle.export_backup(path,self.data,self.path)
        except Exception as exc:QMessageBox.warning(self,'Backup gagal',str(exc));return
        self.status.setText('Backup katalog dan riwayat tersimpan')
    def restore_all(self):
        path,_=QFileDialog.getOpenFileName(self,'Restore Backup','','Backup JSON (*.json)')
        if not path:return
        try:backup=lifecycle.read_backup(path)
        except Exception as exc:QMessageBox.warning(self,'Backup ditolak',str(exc));return
        msg=f"Ganti {len(self.data['drafts'])} draft aktif dengan {len(backup['drafts'])} draft dari backup? Riwayat digabung, status lulus dibatalkan, dan backup pengaman dibuat otomatis."
        if QMessageBox.question(self,'Konfirmasi Restore',msg)!=QMessageBox.StandardButton.Yes:return
        try:self.data,saved=lifecycle.restore_backup(self.path,self.data,path)
        except Exception as exc:QMessageBox.critical(self,'Restore gagal',str(exc));return
        self.refresh_carriers();self.status.setText('Backup dipulihkan · uji ulang semua draft');QMessageBox.information(self,'Restore berhasil','Backup pengaman:\n'+str(saved))
    def archive_revisions(self):
        if QMessageBox.question(self,'Arsipkan Riwayat','Buat backup lengkap lalu mulai riwayat baru dari draft aktif? Revisi lama tetap tersedia di file backup, bukan di daftar aktif.')!=QMessageBox.StandardButton.Yes:return
        try:self.data,saved=lifecycle.archive_history(self.path,self.data)
        except Exception as exc:QMessageBox.critical(self,'Arsip gagal',str(exc));return
        self.refresh_carriers();QMessageBox.information(self,'Arsip berhasil','Arsip riwayat:\n'+str(saved))
    def refresh_history(self,*_):
        entries=self.data.get('history',[]);key=self.current['id'] if self.current else None
        counts={};rows=[]
        for event in entries:
            ident=event['snapshot']['id'];counts[ident]=counts.get(ident,0)+1
            if self.history_all.isChecked() or ident==key:rows.append((counts[ident],event))
        self.history_table.blockSignals(True);self.history_table.setRowCount(0);self.history_table.setRowCount(len(rows))
        labels={'baseline':'Awal','create':'Tambah','duplicate':'Duplikasi','import':'Impor','edit':'Edit','validate':'Validasi','delete':'Hapus','restore_revision':'Restore revisi','restore_backup':'Restore backup'}
        for i,(revision,event) in enumerate(reversed(rows)):
            d=event['snapshot']
            for j,v in enumerate((f'R{revision}',d['name'],labels[event['action']],event['timestamp'].replace('T',' '))):
                item=QTableWidgetItem(v);item.setData(Qt.ItemDataRole.UserRole,event['event_id']);self.history_table.setItem(i,j,item)
        self.history_table.clearSelection();self.history_table.blockSignals(False);self.show_history_detail()
    def selected_event(self):
        indexes=self.history_table.selectionModel().selectedRows()
        if not indexes:return None
        item=self.history_table.item(indexes[0].row(),0)
        return next((e for e in self.data.get('history',[]) if e['event_id']==item.data(Qt.ItemDataRole.UserRole)),None)
    def show_history_detail(self):
        e=self.selected_event();self.history_view.setEnabled(e is not None);self.history_restore.setEnabled(e is not None)
        if not e:self.history_detail.setText('Pilih revisi untuk melihat detail.');return
        d=e['snapshot'];self.history_detail.setText(f"{display_name(d)} · {d['kind']} · {len(d['fields'])} parameter · {d['id']}")
    def view_revision(self):
        e=self.selected_event()
        if not e:return
        dlg=QDialog(self);dlg.setWindowTitle('Snapshot Revisi (Hanya Baca)');dlg.resize(650,480);lay=QVBoxLayout(dlg);editor=QPlainTextEdit(json.dumps(e['snapshot'],ensure_ascii=False,indent=2));editor.setReadOnly(True);lay.addWidget(editor);close=QPushButton('Tutup');close.clicked.connect(dlg.accept);lay.addWidget(close);dlg.exec()
    def restore_selected_revision(self):
        e=self.selected_event()
        if not e:return
        if QMessageBox.question(self,'Restore Revisi','Pulihkan konfigurasi revisi ini sebagai draft aktif? Riwayat sebelumnya dipertahankan; template perlu diuji ulang.')!=QMessageBox.StandardButton.Yes:return
        try:data,key=lifecycle.restore_revision(self.data,e['event_id'])
        except Exception as exc:QMessageBox.warning(self,'Restore revisi gagal',str(exc));return
        self.commit(data,key,'restore_revision')
    def clone(self):
        if not self.current:return
        dlg=MetadataDialog(self,self.current,True)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        try:d=duplicate_template(self.current,dlg.values()['name']);d.update(dlg.values())
        except ValueError as exc:QMessageBox.warning(self,'Draft tidak valid',str(exc));return
        data=copy.deepcopy(self.data);data['drafts'].append(d);return self.commit(data,d['id'],'duplicate')
    def edit_metadata(self):
        if not self.current or self.current['builtin']:return
        dlg=MetadataDialog(self,self.current,False)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        key=self.current['id'];data=copy.deepcopy(self.data);next(d for d in data['drafts'] if d['id']==key).update(dlg.values());self.commit(data,key)
    def delete_draft(self):
        if not self.current or self.current['builtin']:return
        if QMessageBox.question(self,'Hapus Draft','Hapus draft lokal ini? Template bawaan tidak berubah. Shipping line custom hilang dari daftar jika varian terakhir dihapus; dapat dipulihkan melalui Riwayat Versi.')!=QMessageBox.StandardButton.Yes:return
        data=copy.deepcopy(self.data);data['drafts']=[d for d in data['drafts'] if d['id']!=self.current['id']];self.commit(data,action='delete')
    def edit_guided_annotation(self):
        self.edit_annotation(guided=True)
    def edit_annotation(self,*,guided=False):
        if not self.current or self.current['builtin']:return
        from docmatch_app.ui.template_manager.annotation_editor import AnnotationEditor
        dlg=AnnotationEditor(self,self.current,guided=guided)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        key=self.current['id'];data=copy.deepcopy(self.data)
        candidate=next(d for d in data['drafts'] if d['id']==key)
        candidate['annotation_layouts']=dlg.layouts
        if candidate==self.current:return
        from docmatch_app.templates.selective_validation import reusable_references
        try:refs=reusable_references(self.current,candidate,dlg.source)
        except (ValueError,OSError) as exc:
            if QMessageBox.question(self,'Validasi lengkap diperlukan',str(exc)+'\nSimpan draft tanpa aktivasi?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:self.commit(data,key)
            return
        from docmatch_app.ui.template_manager.validation_editor import TemplateValidationEditor
        from docmatch_app.templates.template_activation import set_active
        candidate.pop('validation',None)
        validation=TemplateValidationEditor(self,candidate,fixed_source=dlg.source,initial_expected=refs,selective=True,preserve_reuse='layout' in self.current['validation'])
        if validation.exec()!=QDialog.DialogCode.Accepted:return
        candidate['validation']=validation.record
        from docmatch_app.templates.template_activation import prune_active
        prune_active(data)
        if QMessageBox.question(self,'Aktifkan perubahan anotasi','Bukti validasi baru tersimpan. Aktifkan revisi ini? Template aktif dengan cakupan yang bertabrakan akan diganti. Layout lain tetap aktif.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            try:data=set_active(data,key)
            except ValueError as exc:QMessageBox.warning(self,'Aktivasi gagal',str(exc));return
            self.commit(data,key,'publish')
        else:self.commit(data,key,'validate')
    def edit_guided_visual(self):
        self.edit_visual(guided=True)
    def edit_visual(self,*,guided=False):
        if not self.current or self.current['builtin']:return
        from docmatch_app.ui.template_manager.visual_field_editor import VisualFieldEditor
        dlg=VisualFieldEditor(self,self.current,guided=guided)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        key=self.current['id'];data=copy.deepcopy(self.data)
        next(d for d in data['drafts'] if d['id']==key)['fields']=dlg.fields
        self.commit(data,key)
    def edit_comparison(self):
        if not self.current or self.current['builtin']:return
        from docmatch_app.ui.template_manager.comparison_editor import ComparisonRulesEditor
        dlg=ComparisonRulesEditor(self,self.current)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        key=self.current['id'];data=copy.deepcopy(self.data)
        next(d for d in data['drafts'] if d['id']==key)['comparison_rules']=dlg.rules
        self.commit(data,key)
    def edit_validation(self):
        if not self.current or self.current['builtin']:return
        if self.current.get('validation',{}).get('samples') and QMessageBox.question(self,'Ganti bukti multi-sampel','Validasi sampel tunggal akan mengganti bukti multi-sampel jika disimpan. Lanjutkan?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        from docmatch_app.ui.template_manager.validation_editor import TemplateValidationEditor
        dlg=TemplateValidationEditor(self,self.current)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        key=self.current['id'];data=copy.deepcopy(self.data)
        next(d for d in data['drafts'] if d['id']==key)['validation']=dlg.record
        self.commit(data,key,'validate')
    def edit_multi_validation(self):
        if not self.current or self.current['builtin']:return
        from docmatch_app.ui.template_manager.multi_validation_editor import MultiSampleValidationEditor
        dlg=MultiSampleValidationEditor(self,self.current)
        if dlg.exec()!=QDialog.DialogCode.Accepted:return
        key=self.current['id'];data=copy.deepcopy(self.data)
        next(d for d in data['drafts'] if d['id']==key)['validation']=dlg.record
        self.commit(data,key,'validate')
    def open_aliases(self):
        target=Path.home()/'Documents'/'DocMatch'/'template_aliases.json'
        try:current=read_templates(target)
        except Exception as exc:QMessageBox.critical(self,'Alias tidak valid',str(exc));return
        dlg=QDialog(self);dlg.setWindowTitle('Alias Parameter (Lama)');dlg.resize(650,420);lay=QVBoxLayout(dlg)
        lay.addWidget(label('Metadata alias lama. Belum diterapkan pada engine ekstraksi.','muted'));editor=QPlainTextEdit(json.dumps(current,ensure_ascii=False,indent=2));lay.addWidget(editor,1)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);lay.addWidget(buttons)
        def save():
            try:write_templates(target,json.loads(editor.toPlainText()))
            except Exception as exc:QMessageBox.warning(dlg,'Gagal menyimpan alias',str(exc));return
            dlg.accept()
        buttons.accepted.connect(save);buttons.rejected.connect(dlg.reject);dlg.exec()
