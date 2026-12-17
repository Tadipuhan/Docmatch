"""Context policy for the existing canvas; no independent editing state."""
TOOLS = ('pan','pick','draw','add','extract','duplicate','delete','zoom_in','zoom_out','fit')

def tool_policy(mode, loaded, field, region):
    extraction = mode == 'Extraction'
    return {key: (key == 'pan' or key in ('zoom_in','zoom_out','fit') or extraction,
                  bool(loaded and (key in ('pan','zoom_in','zoom_out','fit') or extraction and field and (key not in ('duplicate','delete') or region)))) for key in TOOLS}
