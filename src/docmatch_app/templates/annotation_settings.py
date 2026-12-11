"""Validated per-field layout settings for draft templates (PDF points)."""
from __future__ import annotations
import math
ADDRESS_FIELDS={'Shipper','Consignee','Notify Party'}

def default_settings(field):
    return dict(side='right' if field in ADDRESS_FIELDS else 'auto', gap=3.0,
                width=130.0, height=0.0, font_size=6.0, leader='adaptive',
                priority=field in ADDRESS_FIELDS)

def validate_settings(value):
    if not isinstance(value,dict) or not (set(default_settings(''))<=set(value)<=set(default_settings(''))|{'manual_offset','instance_offsets','annotation_mode'}):
        raise ValueError('Struktur pengaturan anotasi tidak valid.')
    if value.get('annotation_mode','single') not in ('single','grouped','individual'):raise ValueError('Mode anotasi tidak dikenal.')
    if value['side'] not in ('auto','right','left','top','bottom') or value['leader'] not in ('adaptive','straight','elbow','marker'):
        raise ValueError('Posisi atau mode garis tidak dikenal.')
    for key,lo,hi in [('gap',2,40),('width',65,260),('height',0,350),('font_size',5,10)]:
        v=value[key]
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi or (key=='height' and 0<v<26):
            raise ValueError('Nilai anotasi tidak valid: '+key)
    if type(value['priority']) is not bool:raise ValueError('Prioritas harus boolean.')
    if 'manual_offset' in value:
        offset=value['manual_offset']
        if not isinstance(offset,list) or len(offset)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>2000 for x in offset):raise ValueError('Offset manual tidak valid.')
    offsets=value.get("instance_offsets", {})
    if not isinstance(offsets,dict) or len(offsets)>1000:raise ValueError("Offset instance tidak valid.")
    for key, offset in offsets.items():
        if not isinstance(key,str) or len(key)>512 or not isinstance(offset,list) or len(offset)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>2000 for x in offset):raise ValueError("Offset instance tidak valid.")
    return value

def validate_layouts(layouts, fields):
    if not isinstance(layouts,dict) or not set(layouts)<=set(fields):raise ValueError('Field anotasi tidak dikenal.')
    for v in layouts.values():validate_settings(v)
    return layouts
