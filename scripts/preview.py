#!/usr/bin/env python3
"""Build a portable standalone HTML preview (all datasets embedded, no network required)."""
import argparse
import json
from pathlib import Path

from export_web_data import ASSETS, data_for_web, manifest
from foundation import ROOT


def preview(output):
    index, decades, documents = data_for_web()
    documents['data/manifest.json'] = manifest(index, decades, documents)
    payload = json.dumps({'index': index, 'decades': decades, 'models': documents}, ensure_ascii=False).replace('<', '\\u003c')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    html = html.replace('<script src="unit.js">', f'<script>window.ATLAS_DATA={payload};</script><script src="unit.js">')
    for asset in ASSETS:
        if asset.endswith(('.js', '.css')):
            text = (ROOT / asset).read_text(encoding='utf-8')
            if asset.endswith('.js'):
                html = html.replace(f'<script src="{asset}"></script>', f'<script>{text}</script>')
            else:
                html = html.replace(f'<link rel="stylesheet" href="{asset}">', f'<style>{text}</style>')
    output.write_text(html, encoding='utf-8')
    print('PREVIEW:', output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, nargs='?', default=ROOT/'preview.html')
    preview(parser.parse_args().output)
