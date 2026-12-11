"""Qt tri-state selection for the confirmed template, not draft names."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QTreeWidget, QTreeWidgetItem, QDialogButtonBox


def choose_regions(parent, template, fields, previous=None):
    dialog=QDialog(parent); dialog.setWindowTitle('Parameter Bandingkan — Region Template'); dialog.resize(580,520)
    layout=QVBoxLayout(dialog)
    label=QLabel('Pilih area template yang diperiksa. Area ambigu memerlukan tinjauan dan tidak dianotasi.'); label.setWordWrap(True); layout.addWidget(label)
    tree=QTreeWidget(); tree.setHeaderLabels(['Parameter / Region']); layout.addWidget(tree)
    rows={}
    for field in template['fields']:
        name=field['name']; regions=field['regions']
        if name not in fields or len(regions)<2: continue
        root=QTreeWidgetItem(tree,[name]); root.setFlags(root.flags()|Qt.ItemFlag.ItemIsAutoTristate|Qt.ItemFlag.ItemIsUserCheckable)
        rows[name]=[]
        for i,region in enumerate(regions,1):
            child=QTreeWidgetItem(root,[f'Area {i} — Halaman {region[0]+1}'])
            child.setCheckState(0,Qt.CheckState.Checked if i in (previous or {}).get(name,range(1,len(regions)+1)) else Qt.CheckState.Unchecked)
            rows[name].append(child)
        root.setExpanded(True)
    if not rows:return {}
    buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); layout.addWidget(buttons)
    buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject)
    if dialog.exec()!=QDialog.DialogCode.Accepted:return None
    return {name:{i for i,item in enumerate(children,1) if item.checkState(0)==Qt.CheckState.Checked} for name,children in rows.items()}
