"""Shared in-memory draft; no catalog or source writes."""
from pathlib import Path
import copy
import pymupdf as fitz
from docmatch_app.core.extraction.visual_field_engine import validate_pdf

from .workspace_history import WorkspaceHistory, tracked

TOOLS = ('Extraction', 'Annotation', 'Layout')

def exact_template_candidate(result, templates):
    if result.status != 'recognized' or not result.variant:
        return None
    matches = [t for t in templates if t.get('id') == result.variant and t.get('profile') == result.profile]
    return matches[0] if len(matches) == 1 else None

class WorkspaceState:
    def __init__(self, template=None):
        self.template = copy.deepcopy(template)
        self.baseline = copy.deepcopy(template)
        self.selected = 0
        self.document = None
        self.path = None
        self.page = 0
        self.tool = TOOLS[0]
        self.zoom = 1.0
        self.history = WorkspaceHistory()

    def switch_template(self, template):
        self.template = copy.deepcopy(template)
        self.baseline = copy.deepcopy(template)
        self.selected = 0
        self.history.clear("Ganti template — batas riwayat")

    def open_pdf(self, path):
        candidate = fitz.open(str(path))
        try:
            validate_pdf(candidate)
        except Exception:
            candidate.close()
            raise
        self.close()
        self.document = candidate
        self.path = Path(path)
        self.page = 0

    def select_tool(self, tool):
        if tool not in TOOLS:
            raise ValueError('Tool tidak dikenal')
        self.tool = tool

    def move_page(self, delta):
        if self.document is not None:
            self.page = max(0, min(len(self.document)-1, self.page+delta))

    def close(self):
        if self.document is not None:
            self.document.close()
        self.document = None
        self.path = None
        self.page = 0

    @property
    def dirty(self):
        return self.template != self.baseline

    def select_field(self, index):
        if not 0 <= index < len((self.template or {}).get('fields', [])):
            raise ValueError('Parameter tidak dikenal')
        self.selected = index

    @tracked('Extraction: ganti region')
    def replace_region(self, region):
        from docmatch_app.core.extraction.visual_field_engine import page_rect
        if self.document is None or region[0] != self.page:
            raise ValueError('Halaman tidak sesuai')
        page = self.document[self.page]
        page_rect(region, page.rect.width, page.rect.height)
        field = self.current_field()
        regions = field.get('regions', [])
        matches = [i for i,r in enumerate(regions) if r[0] == self.page]
        if len(matches) > 1:
            raise ValueError('Multi-region: gunakan editor lama')
        if matches:
            regions[matches[0]] = list(region)
        else:
            regions.append(list(region))
        field['regions'] = regions

    @tracked('Reset draft')
    def reset_draft(self):
        self.template = copy.deepcopy(self.baseline)
        self.selected = 0

    @tracked('Extraction: edit region')
    def edit_regions(self, action, index=None, region=None):
        from docmatch_app.core.extraction.visual_field_engine import page_rect, normalize_rect
        if self.document is None: raise ValueError('Buka PDF terlebih dahulu')
        field = self.current_field()
        regions = copy.deepcopy(field.get('regions', []))
        if action in ('add', 'replace'):
            if region is None or not 0 <= region[0] < len(self.document): raise ValueError('Halaman tidak tersedia')
            page = self.document[region[0]]
            rect = page_rect(region, page.rect.width, page.rect.height)
            region = normalize_rect(region[0], rect, page.rect.width, page.rect.height)
        if action != 'add' and (index is None or not 0 <= index < len(regions)): raise ValueError('Pilih region')
        if action == 'add': regions.append(region)
        elif action == 'replace': regions[index] = region
        elif action == 'remove': del regions[index]
        elif action in ('up','down'):
            j = index + (-1 if action == 'up' else 1)
            if 0 <= j < len(regions): regions[index], regions[j] = regions[j], regions[index]
        else: raise ValueError('Aksi tidak dikenal')
        field['regions'] = regions

    def compare_extraction(self, regional_ocr=False):
        from docmatch_app.core.extraction.visual_field_engine import test_field
        from docmatch_app.core.extraction.extraction_cache import ExtractionCache
        if self.document is None: raise ValueError('Buka PDF terlebih dahulu')
        cache = ExtractionCache()
        results = []
        for template in (self.baseline, self.template):
            name = self.template['fields'][self.selected]['name']
            field = next((f for f in (template or {}).get('fields',[]) if f['name']==name), {'name':name,'regions':[]})
            template = template or {}
            results.append(test_field(self.document, template.get('profile',''), field.get('regions',[]), cache, regional_ocr=regional_ocr, parameter=field['name']))
        return results

    def annotation_config(self):
        from docmatch_app.templates.annotation_settings import default_settings
        name=self.current_field()['name']
        return copy.deepcopy({**default_settings(name), **self.template.get('annotation_layouts',{}).get(name,{})})

    @tracked('Annotation: edit posisi')
    def edit_annotation(self, changes):
        from docmatch_app.templates.annotation_settings import validate_settings
        name=self.current_field()['name']
        cfg=self.annotation_config(); cfg.update(copy.deepcopy(changes))
        validate_settings(cfg)
        self.template.setdefault('annotation_layouts',{})[name]=cfg

    @tracked('Annotation: reset')
    def reset_annotation(self):
        name=self.current_field()['name']
        layouts=self.template.get('annotation_layouts',{})
        original=(self.baseline or {}).get('annotation_layouts',{})
        if name in original: self.template.setdefault('annotation_layouts',{})[name]=copy.deepcopy(original[name])
        else: layouts.pop(name,None)
        if not layouts and 'annotation_layouts' not in (self.baseline or {}): self.template.pop('annotation_layouts',None)

    def render_annotation(self, output):
        from docmatch_app.services.annotation_preview import render_preview
        if self.document is None: raise ValueError('Buka PDF terlebih dahulu')
        name=self.current_field()['name']
        return render_preview(self.path,self.template,self.template.get('annotation_layouts',{}),name,False,'',output,use_regions=True,annotation_mode=self.annotation_config().get('annotation_mode','single'))

    def current_field(self):
        fields=(self.template or {}).get('fields',[])
        if not 0 <= self.selected < len(fields): raise ValueError('Pilih parameter terlebih dahulu')
        return fields[self.selected]

    @tracked('Layout: buat draft')
    def create_layout(self, name, kind, issuer, duplicate=False):
        import uuid
        from docmatch_app.carriers.custom.custom_shipping import clean_name, profile_id
        from docmatch_app.templates.template_catalog import PROFILE_IDS
        name=name.strip(); issuer=issuer.strip()
        if not name or len(name)>120 or not issuer or len(issuer)>80 or kind not in ('BL / SWB','SI','PL','Bill of Lading','Sea Waybill','Rider / Attached List','Lainnya'): raise ValueError('Identitas layout tidak valid')
        old=self.template or {}
        if duplicate and not old: raise ValueError('Tidak ada template untuk disalin')
        t=copy.deepcopy(old) if duplicate else {'fields':[]}
        if duplicate and (kind!=old.get('kind') or issuer!=old.get('shipping_line',old.get('profile'))): raise ValueError('Duplikasi harus mempertahankan jenis dan profil sumber')
        t.update(id='draft-'+uuid.uuid4().hex,name=name,kind=kind,builtin=False,notes=old.get('notes','') if duplicate else '')
        if not duplicate:
            if issuer in PROFILE_IDS: t['profile']=issuer
            else:
                issuer=clean_name(issuer); t.update(profile=profile_id(issuer),shipping_line=issuer)
        t.pop('validation',None)
        self.template=t; self.selected=0

    @tracked('Layout: edit parameter')
    def edit_parameter(self, action, name=None):
        if not self.template: raise ValueError('Buat layout terlebih dahulu')
        fields=self.template['fields']
        if action=='add':
            name=(name or '').strip()
            if not name or len(name)>150 or len(fields)>=200 or any(f['name'].casefold()==name.casefold() for f in fields): raise ValueError('Nama parameter kosong, duplikat atau melebihi batas')
            fields.append({'name':name,'regions':[]}); self.selected=len(fields)-1
        elif action=='remove':
            name=self.current_field()['name']; del fields[self.selected]
            for key in ('annotation_layouts','comparison_rules'): self.template.get(key,{}).pop(name,None)
            self.selected=max(0,min(self.selected,len(fields)-1))
        else: raise ValueError('Aksi tidak dikenal')
        self.template.pop('validation',None)

    def detect_layout(self):
        from docmatch_app.templates.template_detection import detect_pdf
        if self.path is None: raise ValueError('Buka PDF terlebih dahulu')
        return detect_pdf(self.path)

    def snapshot(self):
        return copy.deepcopy(self.template), self.selected

    def restore_snapshot(self,snapshot):
        self.template, selected = copy.deepcopy(snapshot)
        self.selected=max(0,min(selected,len((self.template or {}).get('fields',[]))-1))

    def undo(self):
        snapshot=self.history.undo()
        if snapshot is not None: self.restore_snapshot(snapshot)
        return snapshot is not None

    def redo(self):
        snapshot=self.history.redo()
        if snapshot is not None: self.restore_snapshot(snapshot)
        return snapshot is not None

    def publish_checkpoint(self,candidate):
        self.baseline=copy.deepcopy(candidate)
        self.template.pop('validation',None)
        self.history.clear('Publish draft — batas riwayat')
