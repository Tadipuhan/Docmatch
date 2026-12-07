"""Light inspection-style draft comparison rule editor."""
from __future__ import annotations
import copy
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QPushButton,
    QComboBox,QCheckBox,QDoubleSpinBox,QPlainTextEdit,QLineEdit,QWidget,QSplitter,
    QScrollArea,QMessageBox)
from PySide6.QtCore import Qt
from docmatch_app.templates.comparison_settings import (default_rule,allowed_modes,strict_field,validate_rules,
                                 compare_values,resolve_alias)
from docmatch_app.ui.template_manager.template_workspace import STYLE,label,pane

MODE_LABELS={'text':'Teks / kecocokan persis','weight':'Berat (kg)','volume':'Volume (m³)','count':'Jumlah (bilangan bulat)'}
STATUS={'match':'SESUAI','within_tolerance':'DALAM TOLERANSI','different':'BERBEDA','missing':'VALUE KOSONG','invalid':'FORMAT TIDAK VALID','not_compared':'TIDAK DIBANDINGKAN'}

class ComparisonRulesEditor(QDialog):
    def __init__(self,parent,template):
        super().__init__(parent)
        if template.get('builtin'):raise ValueError('Duplikasi template bawaan terlebih dahulu.')
        self.fields=[f['name'] for f in template['fields']];self.rules=copy.deepcopy(template.get('comparison_rules',{}));validate_rules(self.rules,self.fields)
        self.current_field=None;self.loading=False
        self.setWindowTitle('DocMatch — Comparison Rules Editor');self.resize(1080,730);self.setMinimumSize(740,520);self.setStyleSheet(STYLE)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint,True)
        root=QVBoxLayout(self);title=label('Comparison Rules Editor');title.setStyleSheet('font-size:18px;font-weight:700;color:#850D1C');root.addWidget(title)
        root.addWidget(label(template['name']+' · Draft lokal · Uji aturan, simpan draft, lalu validasi sebelum digunakan di Pemeriksaan.','muted'))
        toolbar=QHBoxLayout();toolbar.addWidget(label('Parameter'));self.field=QComboBox();self.field.addItems(self.fields);toolbar.addWidget(self.field,1);self.reset=QPushButton('Reset aturan field');toolbar.addWidget(self.reset);root.addLayout(toolbar)
        split=QSplitter(Qt.Orientation.Horizontal);split.setChildrenCollapsible(False);root.addWidget(split,1)
        left,ll=pane('Aturan pembandingan');scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QScrollArea.Shape.NoFrame);body=QWidget();form=QFormLayout(body);form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow);scroll.setWidget(body);ll.addWidget(scroll,1);split.addWidget(left)
        self.mode=QComboBox();form.addRow('Mode',self.mode)
        self.case=QCheckBox('Abaikan kapitalisasi');self.space=QCheckBox('Rapikan spasi dan baris');self.punctuation=QCheckBox('Tanda baca menjadi pemisah');form.addRow(self.case);form.addRow(self.space);form.addRow(self.punctuation)
        self.ref_fmt=QComboBox();self.exam_fmt=QComboBox()
        for combo in (self.ref_fmt,self.exam_fmt):
            combo.addItem('1,234.56 (desimal titik)','dot');combo.addItem('1.234,56 (desimal koma)','comma')
        form.addRow('Format angka rujukan',self.ref_fmt);form.addRow('Format angka diperiksa',self.exam_fmt)
        self.tolerance=QDoubleSpinBox();self.tolerance.setDecimals(6);self.tolerance.setRange(0,100000);self.tolerance.setSingleStep(.01);form.addRow('Toleransi absolut',self.tolerance)
        self.required=QCheckBox('Value wajib tersedia');form.addRow(self.required)
        self.validator=QComboBox()
        for key,text in [('none','Tidak ada pemeriksaan format tambahan'),('identifier','Identifier tunggal (huruf/angka, - /)'),('hs_code','HS Code (format angka)')]:self.validator.addItem(text,key)
        form.addRow('Validasi format',self.validator)
        self.aliases=QPlainTextEdit();self.aliases.setPlaceholderText('Satu alias label per baris, misalnya SHIPPER/EXPORTER');self.aliases.setMaximumHeight(100);form.addRow('Alias label',self.aliases)
        form.addRow(label('Alias hanya memetakan nama label ke parameter, bukan menyamakan value. Toleransi gabungan Weight & Measurement belum didukung.','muted'))
        right,rl=pane('Uji pembandingan value');split.addWidget(right);split.setSizes([470,590])
        rl.addWidget(label('Value rujukan (SI / PL)'));self.reference=QPlainTextEdit();self.reference.setPlaceholderText('Masukkan value rujukan');rl.addWidget(self.reference,1)
        rl.addWidget(label('Value diperiksa (SWB / BL)'));self.examined=QPlainTextEdit();self.examined.setPlaceholderText('Masukkan value diperiksa');rl.addWidget(self.examined,1)
        run=QPushButton('Uji Pembandingan');run.setObjectName('primary');rl.addWidget(run)
        self.result=QPlainTextEdit();self.result.setReadOnly(True);self.result.setPlaceholderText('Status, value setelah normalisasi, dan selisih akan muncul di sini.');rl.addWidget(self.result,2)
        alias_row=QHBoxLayout();self.alias_test=QLineEdit();self.alias_test.setPlaceholderText('Uji nama label / alias');alias_btn=QPushButton('Uji alias');alias_row.addWidget(self.alias_test,1);alias_row.addWidget(alias_btn);rl.addLayout(alias_row);self.alias_result=label('','muted');rl.addWidget(self.alias_result)
        footer=QHBoxLayout();footer.addWidget(label('100% Offline · Aturan draft per parameter','muted'),1);cancel=QPushButton('Batal');save=QPushButton('Simpan Aturan Draft');save.setObjectName('primary');footer.addWidget(cancel);footer.addWidget(save);root.addLayout(footer)
        self.field.currentTextChanged.connect(self.switch_field);self.mode.currentIndexChanged.connect(self.mode_changed);self.reset.clicked.connect(self.reset_field);run.clicked.connect(self.run_test);alias_btn.clicked.connect(self.run_alias);cancel.clicked.connect(self.reject);save.clicked.connect(self.save)
        if self.fields:self.load(self.fields[0])
        else:save.setEnabled(False);run.setEnabled(False);alias_btn.setEnabled(False);self.reset.setEnabled(False)
        for widget,signal in [(self.mode,'currentIndexChanged'),(self.case,'toggled'),(self.space,'toggled'),(self.punctuation,'toggled'),(self.ref_fmt,'currentIndexChanged'),(self.exam_fmt,'currentIndexChanged'),(self.tolerance,'valueChanged'),(self.required,'toggled'),(self.validator,'currentIndexChanged'),(self.aliases,'textChanged'),(self.reference,'textChanged'),(self.examined,'textChanged')]:
            getattr(widget,signal).connect(self.invalidate_result)
    def invalidate_result(self,*_):
        self.result.clear();self.alias_result.clear()
    def mode_changed(self,*_):
        mode=self.mode.currentData();text=mode=='text';numeric=mode in ('weight','volume','count');tolerant=mode in ('weight','volume')
        for widget in (self.case,self.space,self.validator):widget.setEnabled(text)
        self.punctuation.setEnabled(text and not strict_field(self.current_field or ''))
        self.ref_fmt.setEnabled(numeric);self.exam_fmt.setEnabled(numeric);self.tolerance.setEnabled(tolerant);self.tolerance.setSuffix(' kg' if mode=='weight' else ' m³' if mode=='volume' else '')
    def load(self,field):
        self.loading=True;self.current_field=field;r=self.rules.get(field,default_rule(field))
        self.mode.clear()
        for mode in allowed_modes(field):self.mode.addItem(MODE_LABELS[mode],mode)
        self.mode.setCurrentIndex(self.mode.findData(r['mode']));self.case.setChecked(r['ignore_case']);self.space.setChecked(r['collapse_whitespace']);self.punctuation.setChecked(r['ignore_punctuation']);self.ref_fmt.setCurrentIndex(self.ref_fmt.findData(r['reference_format']));self.exam_fmt.setCurrentIndex(self.exam_fmt.findData(r['examined_format']));self.tolerance.setValue(r['tolerance']);self.required.setChecked(r['required']);self.validator.setCurrentIndex(self.validator.findData(r['validator']));self.aliases.setPlainText('\n'.join(r['aliases']));self.mode_changed();self.loading=False;self.invalidate_result()
    def collect(self):
        mode=self.mode.currentData();text=mode=='text'
        return dict(mode=mode,ignore_case=text and self.case.isChecked(),collapse_whitespace=text and self.space.isChecked(),ignore_punctuation=text and not strict_field(self.current_field) and self.punctuation.isChecked(),reference_format=self.ref_fmt.currentData(),examined_format=self.exam_fmt.currentData(),tolerance=self.tolerance.value() if mode in ('weight','volume') else 0.0,required=self.required.isChecked(),validator=self.validator.currentData() if text else 'none',aliases=[a.strip() for a in self.aliases.toPlainText().splitlines() if a.strip()])
    def candidate(self):
        data=copy.deepcopy(self.rules);data[self.current_field]=self.collect();validate_rules(data,self.fields);return data
    def switch_field(self,field):
        if self.loading or not field or field==self.current_field:return
        try:self.rules=self.candidate()
        except ValueError as exc:
            self.field.blockSignals(True);self.field.setCurrentText(self.current_field);self.field.blockSignals(False);QMessageBox.warning(self,'Aturan belum valid',str(exc));return
        self.reference.clear();self.examined.clear();self.load(field)
    def reset_field(self):
        if not self.current_field:return
        self.rules.pop(self.current_field,None);self.load(self.current_field)
    def run_test(self):
        try:
            rules=self.candidate();r=compare_values(self.current_field,rules[self.current_field],self.reference.toPlainText(),self.examined.toPlainText())
        except ValueError as exc:self.result.setPlainText('ATURAN TIDAK VALID\n'+str(exc));return
        lines=[STATUS[r['status']],r['message'],'','Rujukan setelah normalisasi:',r['reference'] or '—','','Diperiksa setelah normalisasi:',r['examined'] or '—']
        if r['difference'] is not None:lines.extend(['','Selisih absolut: '+r['difference']+' '+r['unit']])
        self.result.setPlainText('\n'.join(lines))
    def run_alias(self):
        try:field=resolve_alias(self.alias_test.text(),self.candidate(),self.fields);self.alias_result.setText('Parameter: '+field if field else 'Alias tidak ditemukan.')
        except ValueError as exc:self.alias_result.setText(str(exc))
    def save(self):
        try:self.rules=self.candidate()
        except ValueError as exc:QMessageBox.warning(self,'Aturan tidak valid',str(exc));return
        self.accept()
