"""Publish text-first discovery pages for the Montréal museum selection."""
import hashlib
from html import escape
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

BASE = "https://coolcode.ca/arttimeline/"


def make_slug(record):
    title = unicodedata.normalize('NFKD', record['title']).encode('ascii', 'ignore').decode().lower()
    title = re.sub(r'[^a-z0-9]+', '-', title).strip('-')[:60] or 'artwork'
    return title + '-' + hashlib.sha256(record['key'].encode()).hexdigest()[:8]


def render(title, url, body, prefix):
    return f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · Art Timeline</title><meta name="description" content="{escape(title, quote=True)} in the Musée d’art contemporain de Montréal collection."><link rel="canonical" href="{url}"><link rel="stylesheet" href="{prefix}style.css"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="arttimeline"><header class="top"><a href="https://coolcode.ca/">CoolCode.ca</a><nav><a href="{prefix}">Art Timeline</a><a href="{prefix}canadian-art/">Montréal collection</a></nav></header><main><section class="method"><div><h1>{escape(title)}</h1></div><div>{body}<p>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p></div></section></main></body></html>'''


def build_mac_pages(root, stage):
    data = json.loads((Path(root) / 'web/data/mac.json').read_text(encoding='utf-8'))
    directory = Path(stage) / 'canadian-art'
    directory.mkdir()
    routes, links = [], []
    for record in data['records']:
        slug = make_slug(record)
        folder = directory / slug
        folder.mkdir()
        source = record['source'] if urlsplit(record['source']).scheme == 'https' else data['source']
        fields = [('Artist', record['artist']), ('Date', record['date']), ('Materials', record['medium']), ('Dimensions', record['dimensions']), ('Accession', record['accession'])]
        facts = ''.join(f'<dt>{escape(label)}</dt><dd>{escape(str(value))}</dd>' for label, value in fields if value)
        body = f'''<dl>{facts}</dl><p>{escape(record['credit'])}. Metadata retrieved {escape(record['retrievedAt'][:10])} from the museum's public-domain selection, CC BY 4.0. Check the individual image download terms at the museum.</p><p><a href="{escape(source, quote=True)}">Museum image and rights information</a> · <a href="{escape(data['source'], quote=True)}">Source dataset</a> · <a href="../">Browse the Montréal selection</a> · <a href="https://coolcode.ca/publicartatlas/">Explore public art</a></p>'''
        url = f'{BASE}canadian-art/{slug}/'
        (folder / 'index.html').write_text(render(record['title'], url, body, '../../'), encoding='utf-8')
        routes.append(url)
        links.append(f'<li><a href="./{slug}/">{escape(record["title"])}</a> — {escape(record["artist"])}</li>')
    body = f'''<p>Explore {len(routes)} artworks in the Musée d’art contemporain de Montréal's public-domain metadata selection. The museum supplies image-specific terms.</p><ul>{''.join(links)}</ul><p><a href="{escape(data['source'], quote=True)}">Source dataset and licence</a></p>'''
    (directory / 'index.html').write_text(render('Montréal museum collection', BASE + 'canadian-art/', body, '../'), encoding='utf-8')
    sitemap = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for url in [BASE, BASE + 'canadian-art/'] + routes:
        ET.SubElement(ET.SubElement(sitemap, 'url'), 'loc').text = url
    ET.ElementTree(sitemap).write(Path(stage) / 'sitemap.xml', encoding='utf-8', xml_declaration=True)
