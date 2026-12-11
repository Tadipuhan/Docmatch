"""Opt-in draft layout planner. Production defaults are unchanged.
Automatic placement protects source anchors; explicit manual placement may overlap.
Dimensions are preferences: enlarge for title/body, never clip a correction.
"""
from __future__ import annotations
import pymupdf as fitz
from docmatch_app.templates.annotation_settings import default_settings, validate_settings

def plan_layout(page, groups, settings, protected_marks=(), cancel_check=None):
    from docmatch_app.annotations.inline_correction_callouts import (Callout, wrap_lines, TITLE_SIZE, BOLD,
        BOX_PADDING, BODY_BASELINE, _distance_to_rect, _BoxIndex, marker_label)
    W,H=page.rect.width,page.rect.height
    hard=[fitz.Rect(g.get('outline') or g['anchor']) & page.rect for g in groups]
    hard += [fitz.Rect(r) for g in groups for r in g.get('protected_rects',[])]
    hard += [fitz.Rect(r) for r in protected_marks]
    hard_index=_BoxIndex(hard + ([fitz.Rect(0,0,W,H*.075)] if page.number==0 else []))
    text_index=_BoxIndex([fitz.Rect(w[:4]) for w in page.get_text('words')])
    occupied=[]; placed=[]; overflow_y=H+12
    def config(g):
        cfg=dict(validate_settings(settings.get(g["field"],default_settings(g["field"]))))
        if g.get("_instance_position_key"):
            cfg.pop("manual_offset",None)
            offset=cfg.get("instance_offsets",{}).get(g["_instance_position_key"]) if g["_instance_position_key"] != "__unmapped_instance__" else None
            if offset is not None:cfg["manual_offset"]=offset
        return cfg
    ordered=sorted(enumerate(groups),key=lambda pair:('manual_offset' not in config(pair[1]),not config(pair[1])['priority'],hard[pair[0]].y0,hard[pair[0]].x0))
    for i,g in ordered:
        if cancel_check and cancel_check():raise InterruptedError('Preview dibatalkan.')
        a=hard[i]; cfg=config(g)
        font=cfg['font_size']; leading=round(font*1.275,3)
        title=f"{marker_label(g.get('numbers') or [])}  {g['field']}"
        minimum=fitz.get_text_length(title,fontname=BOLD,fontsize=TITLE_SIZE)+2*BOX_PADDING
        width=min(W-12,max(cfg['width'],minimum)); lines=wrap_lines(str(g.get('text','')),width,size=font)
        height=max(cfg['height'],BODY_BASELINE+len(lines)*leading+4)
        side=cfg['side']; sides=['right','left','bottom','top']
        if side!='auto':sides.remove(side);sides.insert(0,side)
        gap=cfg['gap']; candidates=[]
        occ=_BoxIndex(occupied)
        def add(x,y,rank,side_name):
            if x<6 or y<6 or x+width>W-6 or y+height>H-6:return
            r=fitz.Rect(x,y,x+width,y+height)
            if hard_index.intersects(r,pad=1) or occ.intersects(r,pad=3):return
            distance=_distance_to_rect(a,r)
            # Non-corrected text may be covered only as a last resort in the local neighborhood.
            score=rank*(100 if cfg['priority'] else 45)+distance*2+(abs(r.y0-a.y0) if side_name in ('right','left') else abs(r.x0-a.x0))*(2.0 if cfg['priority'] else .4)+(65 if text_index.intersects(r,pad=1) else 0)
            candidates.append((rank,score,r))
        for rank,s in enumerate(sides):
            for extra in (0,4,10,20,35,55,85,125,180):
                for drift in (0,-4,4,-10,10,-20,20,-35,35,-60,60,-90,90,-140,140):
                    if s in ('right','left'):
                        x=a.x1+gap+extra if s=='right' else a.x0-gap-extra-width
                        y=max(6,min(a.y0+drift,H-height-6));add(x,y,rank,s)
                    else:
                        y=a.y1+gap+extra if s=='bottom' else a.y0-gap-extra-height
                        x=max(6,min(a.x0+drift,W-width-6));add(x,y,rank,s)
        offset=cfg.get('manual_offset')
        if offset is not None and width<=W-12 and height<=H-12:
            x=max(6,min(a.x0+offset[0],W-width-6));y=max(6,min(a.y0+offset[1],H-height-6))
            manual=fitz.Rect(x,y,x+width,y+height)
            candidates=[(-1,-1,manual)]
        if candidates:r=min(candidates,key=lambda c:(c[0],c[1]) if side!="auto" else (c[1],c[0]))[2];overflow=False
        else:
            r=fitz.Rect(6,overflow_y,6+width,overflow_y+height);overflow=True;overflow_y=r.y1+8
        group=dict(g,_draft_leader=cfg['leader']);occupied.append(r)
        placed.append(Callout(group,r,lines,a,overflow,font,leading))
    return placed,max([H]+[p.rect.y1+8 for p in placed if p.overflow])


def configured_leader(placement, obstacles, leaders):
    from docmatch_app.annotations.inline_correction_callouts import _endpoints,_leader_path,_leader_geometry_safe
    mode=placement.group['_draft_leader'];a,b=_endpoints(placement.anchor,placement.rect)
    if mode=='marker':return []
    def safe(path):
        return _leader_geometry_safe(path,placement.anchor,placement.rect,obstacles,leaders)
    if mode=='straight' and safe([a,b]):return [a,b]
    if mode=='elbow':
        for m in (fitz.Point(a.x,b.y),fitz.Point(b.x,a.y)):
            if abs(a-m)>.1 and abs(m-b)>.1 and safe([a,m,b]):return [a,m,b]
    return _leader_path(placement,obstacles,leaders)
