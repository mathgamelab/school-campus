"""Exterior backdrop in campus metres. Keep it separate from walkable school geometry."""
import math


def placeholder(site, road):
    """Unsurveyed sites get a neutral ground, road continuations and tree groups only."""
    cx, cy, w, d = site
    rx, ry, rw, rt = road
    left, right = cx-w/2, cx+w/2
    back, front = cy+d/2, cy-d/2
    limit = max(w, d) + 500
    roads = [[rx-rw/2, ry, left-limit, ry, rt],
             [rx+rw/2, ry, right+limit, ry, rt]]
    trees = []
    for side in (-1, 1):
        for i in range(32):
            t = (i+.5)/32
            drift = 13 + 7*math.sin(i*.65) + 12*(i % 3)
            r = 2.3 + 1.2*math.cos(i*1.7)
            x = cx+side*(w/2+drift)
            y = front + (d+50)*t - 25
            if abs(y-ry) > rt/2 + r + 2:
                trees.append([round(x, 2), round(y, 2), round(r, 2)])
            x = left + t*(w+95) - 47.5
            y = back+drift if side == 1 else front-drift-6
            trees.append([round(x, 2), round(y, 2), round(r, 2)])
    return dict(roads=roads, trees=trees, parks=[], buildings=[], provisional=True)


def surroundings(raw, site, road):
    """Whitelist numeric outdoor geometry; never pass arbitrary source records to the app."""
    if raw is None or raw == {}:
        return placeholder(site, road)
    if not isinstance(raw, dict):
        raise ValueError('surroundings에는 학교 주변 자료를 항목별로 넣어 주세요.')
    result = {}
    for key, size, maximum in [('roads', 5, 160), ('buildings', 5, 250),
                                ('parks', 4, 100), ('trees', 3, 400)]:
        rows = raw.get(key, [])
        if not isinstance(rows, list) or len(rows) > maximum:
            raise ValueError(f'주변 {key} 목록은 최대 {maximum}개입니다.')
        result[key] = []
        for row in rows:
            if not isinstance(row, list) or len(row) != size or not all(
                    type(n) in (float, int) and math.isfinite(n) and abs(n) <= 20000 for n in row):
                raise ValueError(f'주변 {key}의 좌표와 크기를 확인하세요.')
            if key == 'roads':
                if math.dist(row[:2], row[2:4]) < .1 or not .5 <= row[4] <= 120:
                    raise ValueError('주변 도로의 길이와 폭을 확인하세요.')
            elif key == 'trees':
                if not .3 <= row[2] <= 12:
                    raise ValueError('가로수의 반경을 확인하세요.')
            elif not all(.5 <= n <= 3000 for n in row[2:4]) or (key == 'buildings' and not 1 <= row[4] <= 500):
                raise ValueError('주변 녹지나 이웃 건물의 크기를 확인하세요.')
            result[key].append(row)
    if not any(result.values()):
        return placeholder(site, road)
    result['provisional'] = raw.get('provisional') is not False
    return result
