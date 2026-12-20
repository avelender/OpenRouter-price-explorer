#!/usr/bin/env python3
"""data.json (сырой, в долях $/токен) → data.js (числа в $/1M токенов) для страницы."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, 'data.json'), encoding='utf-8') as f:
    raw = json.load(f)


OVER_PRICE_KEYS = ('prompt', 'input_cache_read', 'completion', 'input_cache_write', 'input_cache_write_1h')
EXTRA_TOKEN_KEYS = ('image', 'image_output', 'audio', 'audio_output', 'input_audio_cache', 'internal_reasoning')
EXTRA_FIXED_KEYS = ('request', 'web_search')


def to_m(x):
    if x is None or x == '':
        return None
    try:
        v = float(x) * 1e6
    except Exception:
        return None
    if v == 0:
        return 0
    # Не округляем до 3–5 знаков: цены участвуют в расчётах, а форматирует их страница.
    return round(v, 12)


def to_m_overrides(items):
    out = []
    for o in items or []:
        if not isinstance(o, dict):
            continue
        d = {}
        for k, v in o.items():
            d[k] = to_m(v) if k in OVER_PRICE_KEYS else v
        out.append(d)
    return out


def extra_pricing(raw_ep):
    if not isinstance(raw_ep, dict):
        return {}
    pr = raw_ep.get('pricing') or {}
    out = {}
    for k in EXTRA_FIXED_KEYS:
        v = pr.get(k)
        if v in (None, '', 0, '0'):
            continue
        try:
            f = float(v)
        except Exception:
            continue
        if f:
            out[k] = f
    for k in EXTRA_TOKEN_KEYS:
        v = pr.get(k)
        if v in (None, '', 0, '0'):
            continue
        vm = to_m(v)
        if vm:
            out[k] = vm
    return out


def is_variant(mid):
    return mid.startswith('~') or ':' in mid


models = []
for m in raw['models']:
    if is_variant(m['id']):
        continue
    eps = []
    raw_eps = m.get('raw_eps') or []
    for idx, e in enumerate(m.get('eps') or []):
        if len(e) >= 15:
            tag, prov, p, cr, c, ctx, imp, cw, max_out, max_prompt, ov, up5, up30, up1d, quant = e[:15]
        elif len(e) >= 11:
            tag, prov, p, cr, c, ctx, imp, cw, max_out, max_prompt, ov = e[:11]
            up5 = up30 = up1d = quant = None
        else:
            tag, prov, p, cr, c, ctx, imp = e[:7]
            cw = max_out = max_prompt = quant = None
            ov = []
            up5 = up30 = up1d = None
        p = to_m(p); cr = to_m(cr); c = to_m(c); cw = to_m(cw)
        if p is None or c is None or c == 0:
            continue
        extra = extra_pricing(raw_eps[idx]) if idx < len(raw_eps) else {}
        eps.append([tag, prov, p, cr, c, ctx, imp, cw, max_out, max_prompt, to_m_overrides(ov),
                    up5, up30, up1d, quant, extra])
    cat = m.get('cat') or [None, None, None]
    models.append({
        'id': m['id'], 'name': m.get('name') or m['id'], 'ctx': m.get('ctx'),
        'cat': [to_m(cat[0]), to_m(cat[1]), to_m(cat[2])],
        'mod': m.get('mod') or 'text',
        'eps': eps,
    })

out = 'const MD = ' + json.dumps({'built': raw.get('built'), 'models': models}, ensure_ascii=False) + ';\n'
with open(os.path.join(HERE, 'data.js'), 'w', encoding='utf-8') as f:
    f.write(out)
print('data.js', len(out), 'bytes,', len(models), 'models')
