"""Select exact region identity; selected corner handles take priority."""
def hit_region(point, targets, active, tolerance):
    if active is not None:
        r = active[0]
        if any(abs(point.x-x)<=tolerance and abs(point.y-y)<=tolerance
               for x in (r.x0,r.x1) for y in (r.y0,r.y1)):
            return active
    hits = [t for t in targets if t[0].contains(point)]
    return min(hits, key=lambda t:(t[0].get_area(),t[1],t[2])) if hits else None
