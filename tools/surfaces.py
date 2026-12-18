"""Permitted, public surface presets for a school. Colours are six-digit sRGB."""
import re

WALL = dict(brick='b96445', concrete='bcb9b1', paint='e7e1d4', metal='97a7ac')
GROUND = dict(turf='6ca26d', granite='c6a579', sand='e1c598', rubber='bc674c', court='508b87')


def surfaces(raw, count):
    """Expand only approved values. Never carry user notes, paths or textures into SITE."""
    def select(item, choices, default):
        if isinstance(item, str):
            item = {'type': item}
        if not isinstance(item, dict):
            raise ValueError('재질 이름이나 재질과 색을 담은 객체를 지정하세요.')
        kind = item.get('type', default)
        if not isinstance(kind, str) or kind not in choices:
            raise ValueError('재질은 다음 중에서 고르세요. ' + ', '.join(choices))
        color = item.get('color', choices[kind])
        if not isinstance(color, str) or not re.fullmatch('[a-fA-F0-9]{6}', color):
            raise ValueError('재질 색은 # 없이 6자리 RGB 값으로 적으세요.')
        return {'type': kind, 'color': color.lower()}

    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError('materials 형식을 확인하세요.')
    walls = raw.get('walls', [])
    if not isinstance(walls, list) or len(walls) > count:
        raise ValueError('walls는 건물 순서에 맞춰 건물 수 이내로 지정하세요.')
    return dict(walls=[select(walls[i] if i < len(walls) else {}, WALL, 'brick') for i in range(count)],
                field=select(raw.get('field', {}), GROUND, 'turf'),
                track=select(raw.get('track', {}), GROUND, 'rubber'))
