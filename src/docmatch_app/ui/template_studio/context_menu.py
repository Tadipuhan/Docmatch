"""Pure context policy; no draft mutations or Qt dependency."""
def menu_groups(mode, loaded, field, hit, on_page, template, undo, redo):
    groups=[]
    if not loaded:
        groups.append([('open',True)])
    elif mode=='Extraction' and on_page and field:
        groups.append([('pick',hit),('draw',hit),('add',True),('move',hit),('resize',hit),('duplicate',hit)])
        groups.append([('extract',True),('delete',hit)])
    elif mode=='Annotation' and on_page and field:
        groups.append([(k,True) for k in ('annotation','offset','reset_annotation','render')])
    elif mode=='Layout' and on_page:
        groups.append([('new_layout',True),('duplicate_layout',template),('add_field',template),('detect',True),('delete_field',hit)])
    if loaded:
        groups.append([(k,True) for k in ('pan','zoom_in','zoom_out','fit')])
    groups.append([('undo',undo),('redo',redo),('properties',True),('shortcuts',True)])
    return groups
