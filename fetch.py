#!/usr/bin/env python3
"""Собирает цены OpenRouter: модели + все их эндпоинты.

Использование: python3 fetch.py
Выход: data.json в этой же папке — [{id,name,ctx,cat:[p,cr,c],mod,eps:[[tag,provider,p,cr,c,ctx,implicit,cw,max_completion,max_prompt,overrides,u5,u30,u1d,quant],...],raw,raw_eps}, ...]
Вход через прокси из окружения (HTTPS_PROXY/HTTP_PROXY), если он задан.
"""
import json, os, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = 'https://openrouter.ai/api/v1'
UA = 'Mozilla/5.0 (X11; Linux aarch64) model-cost-table/1.0'


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def main():
    t0 = time.time()
    models = get(f'{BASE}/models')['data']

    # Варианты с суффиксом `:...` (`:free`, `:batch`, `:tee`) и алиасы `~...`
    # используют тот же canonical-эндпоинт, что и базовая модель. Их цены
    # в каталоге отличаются от цен базовой модели, поэтому показывать их
    # со списком эндпоинтов базовой модели нельзя — исключаем.
    def is_variant(mid):
        return mid.startswith('~') or ':' in mid

    models = [m for m in models if not is_variant(m['id'])]
    print('models', len(models))

    def one(m):
        path = (m.get('links') or {}).get('details')
        if not path:
            return m['id'], [], []
        try:
            d = get('https://openrouter.ai' + path)
        except Exception as e:
            print('ERR', m['id'], e)
            return m['id'], None, None
        endpoints = d.get('data', {}).get('endpoints', [])
        eps = []
        for e in endpoints:
            pr = e.get('pricing') or {}
            eps.append([
                e.get('tag') or e.get('provider_name'),
                e.get('provider_name'),
                pr.get('prompt'), pr.get('input_cache_read'), pr.get('completion'),
                e.get('context_length'),
                1 if e.get('supports_implicit_caching') else 0,
                pr.get('input_cache_write'),
                e.get('max_completion_tokens'),
                e.get('max_prompt_tokens'),
                pr.get('overrides') or [],
                e.get('uptime_last_5m'),
                e.get('uptime_last_30m'),
                e.get('uptime_last_1d'),
                None if e.get('quantization') in (None, '', 'unknown') else e.get('quantization'),
            ])
        return m['id'], eps, endpoints

    out = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(one, m) for m in models]
        done = 0
        for f in as_completed(futs):
            mid, eps, raw_eps = f.result()
            out[mid] = (eps, raw_eps)
            done += 1
            if done % 50 == 0:
                print(f'  {done}/{len(models)} ({time.time()-t0:.0f}s)')
    missing = [k for k, v in out.items() if v[0] is None]
    print('endpoint fetch errors:', missing)

    rows = []
    for m in models:
        pr = m.get('pricing') or {}
        arch = m.get('architecture') or {}
        pair = out.get(m['id']) or ([], [])
        eps, raw_eps = pair if isinstance(pair, tuple) else (pair, [])
        rows.append({
            'id': m['id'],
            'name': m.get('name'),
            'ctx': m.get('context_length'),
            'cat': [pr.get('prompt'), pr.get('input_cache_read'), pr.get('completion')],
            'mod': arch.get('modality') or 'text->text',
            'eps': eps or [],
            'raw': m,
            'raw_eps': raw_eps or [],
        })
    with open(os.path.join(HERE, 'data.json'), 'w', encoding='utf-8') as f:
        json.dump({'built': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), 'models': rows}, f, ensure_ascii=False)
    print('wrote data.json', os.path.getsize(os.path.join(HERE, 'data.json')), 'bytes in', round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
