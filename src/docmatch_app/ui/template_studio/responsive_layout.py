"""Logical-pixel sizing policies. Qt handles device pixel scaling."""
def toolbar_mode(available, view, actions, spacing=6):
    if available >= view + actions + spacing:
        return 'wide'
    if available >= max(view, actions):
        return 'stacked'
    return 'scroll'


def window_bounds(width, height):
    # Leave room for native window decorations.
    w, h = max(1, width-24), max(1, height-48)
    return min(960,w), min(580,h), min(1280,w), min(680,h)


def inspector_width(available, preferred, canvas_min=260, inspector_min=300):
    return max(inspector_min, min(preferred, available-canvas_min-5))
