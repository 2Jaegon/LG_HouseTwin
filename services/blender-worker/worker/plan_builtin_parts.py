"""Construction display for a plan-built-in envelope (m, Y up, front +Z).

Parts are visual fabrication intent, not certified installation clearance.
One room object owns every part; both the browser and Blender use this list.
"""
import math


def builtin_parts(size, door_count=2):
    w, h, d = map(float, size)
    if not all(math.isfinite(v) and v > .08 for v in (w, h, d)):
        return []
    t = min(.018, w / 8, d / 8)
    trim = min(.02, h / 20)
    toe = min(.08, h / 8)
    count = max(1, min(24, int(door_count or math.ceil(w / .6))))
    gap = min(.003, (w - 2*t) / count / 10)
    parts = []

    def part(key, size, center, material="white"):
        parts.append({"key": key, "size": [round(v, 6) for v in size],
                      "center": [round(v, 6) for v in center], "material": material})

    # Side/top finish remains inside the recognized envelope, including low cabinets.
    part("side_finish_l", (t,h,d), (-w/2+t/2,h/2,0))
    part("side_finish_r", (t,h,d), (w/2-t/2,h/2,0))
    part("top_finish", (w-2*t,trim,d), (0,h-trim/2,0))
    part("back", (w-2*t,h-trim,toe/10), (0,(h-trim)/2,-d/2+toe/20), "niche")
    part("bottom", (w-2*t,t,d-t), (0,toe+t/2,-t/2), "niche")
    part("plinth", (w-2*t,toe,t), (0,toe/2,d/2-2*t))
    inner_w, door_h = w-2*t, h-trim-toe-gap
    for i in range(count):
        leaf_w = inner_w/count-gap
        part(f"door_{i+1}", (leaf_w,door_h,t),
             (-inner_w/2+inner_w/count*(i+.5),toe+door_h/2,d/2-t/2))
    for i in range(1, max(2, math.ceil((h-toe)/.65))):
        y = toe+(h-trim-toe)*i/max(2,math.ceil((h-toe)/.65))
        part(f"shelf_{i}", (w-2*t,t,d-2*t), (0,y,0), "niche")
    return parts
