"""Batch validation workspace: separate ground truth and review for every PDF."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import pymupdf as fitz
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QFileDialog,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QMessageBox,QCheckBox)
from docmatch_app.ui.template_manager.template_workspace import STYLE,label
from docmatch_app.templates.template_validation import file_hash
from docmatch_app.templates.template_multi_validation import MIN_SAMPLES,MAX_SAMPLES,passed_multi_record
from docmatch_app.core.extraction.visual_field_engine import validate_pdf
from docmatch_app.ui.template_manager.validation_editor import TemplateValidationEditor


class FinalizeWorker(QThread):
    succeeded=Signal(object)
    failed=Signal(str)
    def __init__(self,parent,entries,template,reuse):
        super().__init__(parent);self.entries=copy.deepcopy(entries);self.template=copy.deepcopy(template);self.reuse=reuse
    def run(self):
        try:self.succeeded.emit(passed_multi_record(self.entries,self.template,reuse=self.reuse))
        except Exception as exc:self.failed.emit(str(exc))


class MultiSampleValidationEditor(QDialog):
    def __init__(self,parent,template):
        super().__init__(parent);self.setStyleSheet(STYLE);self.setWindowTitle('Multi-Sample Validation — '+template['name']);self.resize(950,600);self.setMinimumSize(760,470)
        self.template=copy.deepcopy(template);self.entries=[];self.record=None;self.worker=None;self.pending=None
        main=QVBoxLayout(self);main.addWidget(label('Validasi beberapa PDF','sectionTitle'))
        main.addWidget(label('Pilih 2–10 PDF berbeda dari profil yang sama. Isi acuan secara independen dan tinjau hasil ekstraksi serta preview anotasi untuk SETIAP PDF. Seluruh sampel harus lulus.','muted'))
        top=QHBoxLayout();self.add=QPushButton('Tambah PDF');self.add.clicked.connect(self.add_pdfs);top.addWidget(self.add);self.review=QPushButton('Validasi / Tinjau Sampel');self.review.setObjectName('primary');self.review.clicked.connect(self.review_sample);top.addWidget(self.review);self.remove=QPushButton('Keluarkan Sampel');self.remove.clicked.connect(self.remove_sample);top.addWidget(self.remove);top.addStretch();main.addLayout(top)
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(['PDF sampel','Status','Error','Perlu review','Peringatan']);self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        for i in range(1,5):self.table.horizontalHeader().setSectionResizeMode(i,QHeaderView.ResizeMode.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection);self.table.setAlternatingRowColors(True);self.table.itemSelectionChanged.connect(self.update_buttons);self.table.cellDoubleClicked.connect(lambda *_:self.review_sample());main.addWidget(self.table,1)
        self.status=label('Belum ada sampel','muted');main.addWidget(self.status)
        self.reuse=QCheckBox('Izinkan reuse native pada PDF baru yang kompatibel dengan SEMUA sampel');main.addWidget(self.reuse)
        main.addWidget(label('Tanpa opsi reuse, hanya PDF yang lulus secara individual dapat digunakan. Type3 / visual tetap mengikuti validasi per PDF. Bukti lama baru diganti jika penyimpanan berhasil.','muted'))
        foot=QHBoxLayout();self.export=QPushButton('Ekspor Laporan Gabungan JSON');self.export.clicked.connect(self.export_report);foot.addWidget(self.export);foot.addStretch();self.cancel=QPushButton('Tutup');self.cancel.clicked.connect(self.reject);foot.addWidget(self.cancel);self.save=QPushButton('Simpan Lulus Multi-Sampel');self.save.setObjectName('primary');self.save.clicked.connect(self.save_pass);foot.addWidget(self.save);main.addLayout(foot);self.refresh()
    def add_pdfs(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Pilih PDF sampel','','PDF (*.pdf)')
        if not paths:return
        problems=[]
        for name in paths:
            p=Path(name)
            try:
                if len(self.entries)>=MAX_SAMPLES:raise ValueError('Maksimal 10 PDF.')
                with fitz.open(p) as doc:validate_pdf(doc)
                digest=file_hash(p)
                if any(e['digest']==digest or e['path'].resolve()==p.resolve() for e in self.entries):raise ValueError('PDF duplikat.')
                self.entries.append(dict(path=p,digest=digest,expected={},report=None,acknowledged=False))
            except Exception as exc:problems.append(p.name+': '+str(exc))
        self.refresh()
        if problems:QMessageBox.warning(self,'PDF tidak ditambahkan','\n'.join(problems))
    def index(self):return self.table.currentRow()
    def review_sample(self):
        i=self.index()
        if self.worker or not 0<=i<len(self.entries):return
        e=self.entries[i]
        try:
            digest=file_hash(e['path'])
            if digest!=e['digest']:
                if any(j!=i and x['digest']==digest for j,x in enumerate(self.entries)):raise ValueError('PDF kini duplikat dengan sampel lain.')
                e.update(digest=digest,expected={},report=None,acknowledged=False)
            with fitz.open(e['path']) as doc:validate_pdf(doc)
        except Exception as exc:
            e.update(report=None,acknowledged=False);self.refresh();QMessageBox.warning(self,'PDF tidak valid',str(exc));return
        dlg=TemplateValidationEditor(self,self.template,fixed_source=e['path'],initial_expected=e['expected'],protected_sources=[x['path'] for x in self.entries])
        accepted=dlg.exec()==QDialog.DialogCode.Accepted
        e.update(expected=dict(dlg.expected),report=copy.deepcopy(dlg.report),acknowledged=bool(accepted and dlg.record))
        self.refresh()
    def remove_sample(self):
        i=self.index()
        if self.worker or not 0<=i<len(self.entries):return
        if QMessageBox.question(self,'Keluarkan sampel','PDF ini tidak akan dihitung dalam kelulusan. Jangan keluarkan sampel gagal hanya untuk memperoleh status lulus. Lanjutkan?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self.entries.pop(i);self.refresh()
    def refresh(self):
        i=self.index();self.table.setRowCount(len(self.entries))
        for row,e in enumerate(self.entries):
            r=e['report'];status='Lulus & ditinjau' if e['acknowledged'] else ('Belum diuji' if not r else 'Perlu konfirmasi' if r['ready'] else 'Belum lulus')
            for col,v in enumerate((e['path'].name,status,r['errors'] if r else '—',r['reviews'] if r else '—',r['warnings'] if r else '—')):
                item=QTableWidgetItem(str(v));item.setToolTip(str(v));self.table.setItem(row,col,item)
        if self.entries:self.table.selectRow(min(max(0,i),len(self.entries)-1))
        self.status.setText(f'{sum(e["acknowledged"] for e in self.entries)} / {len(self.entries)} sampel lulus dan ditinjau. Minimal {MIN_SAMPLES} PDF berbeda.');self.update_buttons()
    def update_buttons(self):
        busy=self.worker is not None;selected=0<=self.index()<len(self.entries)
        self.add.setEnabled(not busy and len(self.entries)<MAX_SAMPLES);self.review.setEnabled(not busy and selected);self.remove.setEnabled(not busy and selected);self.table.setEnabled(not busy);self.reuse.setEnabled(not busy and not self.template['profile'].startswith('waybill_custom_'));self.cancel.setEnabled(not busy);self.export.setEnabled(not busy and bool(self.entries));self.save.setEnabled(not busy and len(self.entries)>=MIN_SAMPLES and all(e['acknowledged'] for e in self.entries))
    def export_report(self):
        if QMessageBox.question(self,'Data laporan','Laporan memuat nama PDF dan value acuan/ekstraksi. Simpan hanya di lokasi yang diizinkan. Laporan bukan bukti yang dapat diimpor.')!=QMessageBox.StandardButton.Yes:return
        name,_=QFileDialog.getSaveFileName(self,'Simpan laporan','Laporan_Multi_Sampel.json','JSON (*.json)')
        if not name:return
        try:
            target=Path(name)
            for e in self.entries:
                p=e['path']
                if target.resolve()==p.resolve() or (target.exists() and p.exists() and target.samefile(p)):raise ValueError('PDF asli tidak boleh ditimpa.')
            payload={'template_id':self.template['id'],'samples':[dict(name=e['path'].name,acknowledged=e['acknowledged'],report=e['report']) for e in self.entries]}
            target.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
        except Exception as exc:QMessageBox.warning(self,'Gagal menyimpan',str(exc))
    def save_pass(self):
        if self.worker:return
        if self.template.get('validation') and QMessageBox.question(self,'Ganti bukti validasi','Bukti validasi lama akan diganti dengan seluruh sampel dalam daftar ini. Lanjutkan?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        self.pending=None;self.worker=FinalizeWorker(self,self.entries,self.template,self.reuse.isChecked());self.worker.succeeded.connect(self.result);self.worker.failed.connect(self.failure);self.worker.finished.connect(self.finished);self.status.setText('Memeriksa ulang hash PDF dan kompatibilitas seluruh sampel...');self.update_buttons();self.worker.start()
    def result(self,record):self.pending=record
    def failure(self,message):QMessageBox.warning(self,'Belum dapat menyimpan',message+'\n\nJika reuse tidak memenuhi syarat, nonaktifkan opsi reuse untuk menyimpan hanya PDF yang lulus. Jika PDF berubah, validasi ulang sampel terkait.')
    def finished(self):
        worker=self.worker;self.worker=None;worker.deleteLater()
        if self.pending is not None:self.record=self.pending;self.accept()
        else:self.refresh()
    def reject(self):
        if not self.worker:super().reject()
    def closeEvent(self,event):
        if self.worker:event.ignore();return
        super().closeEvent(event)
    def done(self,result):
        if not self.worker:super().done(result)
