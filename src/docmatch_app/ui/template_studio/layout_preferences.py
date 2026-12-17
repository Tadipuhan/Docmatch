"""Versioned UI-only preferences; no document or draft data."""
import json

DEFAULTS = {'schema': 1, 'sidebar': 190, 'inspector': 320,
            'sections': [160,280,120,75], 'visible': [True]*4,
            'panel': True, 'tab': 0}

def decode(raw):
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        data = {}
    if not isinstance(data, dict) or data.get('schema') != 1:
        data = {}
    def integer(value, default, low, high):
        return max(low,min(high,value)) if type(value) is int else default
    sizes = data.get('sections')
    visible = data.get('visible')
    return {'schema':1,
        'sidebar':integer(data.get('sidebar'),190,160,360),
        'inspector':integer(data.get('inspector'),320,240,1200),
        'sections':[integer(v,d,30,4000) for v,d in zip(sizes,DEFAULTS['sections'])] if isinstance(sizes,list) and len(sizes)==4 else DEFAULTS['sections'][:],
        'visible':visible[:] if isinstance(visible,list) and len(visible)==4 and all(type(v) is bool for v in visible) else [True]*4,
        'panel':data.get('panel') if type(data.get('panel')) is bool else True,
        'tab':integer(data.get('tab'),0,0,2)}
