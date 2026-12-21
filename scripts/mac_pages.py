"""Publish text-first discovery pages for the Montréal museum selection."""
from collections import Counter, defaultdict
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
    return f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · Art Timeline</title><meta name="description" content="{escape(title, quote=True)} in the Musée d’art contemporain de Montréal collection."><link rel="canonical" href="{url}"><link rel="stylesheet" href="{prefix}style.css"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="arttimeline"><header class="top"><a href="https://coolcode.ca/">CoolCode.ca</a><nav><a href="{prefix}">Art Timeline</a><a href="{prefix}canadian-art/">Montréal collection</a></nav></header><main><section class="method collection-record"><div><h1>{escape(title)}</h1></div><div>{body}<p>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p></div></section></main></body></html>'''


def collection_guide(records):
    """Disambiguate catalogue labels without altering source titles or permalinks."""
    names = Counter()
    works = Counter()
    artists, types = defaultdict(list), defaultdict(list)
    labels, neighbours = {}, {}
    for r in records:
        title = ' '.join(r['title'].split()).casefold()
        names[title] += 1
        works[title, r['artist'].casefold()] += 1
        artists[r['artist']].append(r)
        types[r['type']].append(r)

    for r in records:
        title = ' '.join(r['title'].split()).casefold()
        label = r['title']
        if names[title] > 1:
            artist = r['artist']
            if works[title, artist.casefold()] > 1:
                artist += " · " + (r['accession'] or r['id'])
            label = f"{artist} — {label}"
        labels[r['key']] = label, names[title] > 1

    # Prefer other works by the same artist. Use the museum's type for singletons.
    for groups, heading in [(artists, 'More works by '), (types, 'More in the collection · ')]:
        for category, group in groups.items():
            if len(group) < 2 or not category or category == 'Artist unrecorded':
                continue
            group.sort(key=lambda r: (r['start'] is None, r['start'], r['accession'], r['key']))
            for i, r in enumerate(group):
                if r['key'] not in neighbours:
                    peers = group[max(0, i - 1):i] + group[i + 1:i + 2]
                    neighbours[r['key']] = heading + category, peers
    return labels, neighbours


def build_mac_pages(root, stage):
    data = json.loads((Path(root) / 'web/data/mac.json').read_text(encoding='utf-8'))
    directory = Path(stage) / 'canadian-art'
    directory.mkdir()
    routes, links = [], []
    labels, neighbours = collection_guide(data['records'])
    for record in data['records']:
        slug = make_slug(record)
        label, qualified = labels[record['key']]
        folder = directory / slug
        folder.mkdir()
        source = record['source'] if urlsplit(record['source']).scheme == 'https' else data['source']
        fields = [('Artist', record['artist']), ('Date', record['date']), ('Materials', record['medium']), ('Dimensions', record['dimensions']), ('Accession', record['accession'])]
        facts = ''.join(f'<dt>{escape(label)}</dt><dd>{escape(str(value))}</dd>' for label, value in fields if value)
        body = f'''<dl>{facts}</dl><p>{escape(record['credit'])}. Metadata retrieved {escape(record['retrievedAt'][:10])} from the museum's public-domain selection, CC BY 4.0. Check the individual image download terms at the museum.</p><p><a href="{escape(source, quote=True)}">Museum image and rights information</a> · <a href="{escape(data['source'], quote=True)}">Source dataset</a> · <a href="../#{slug}">Browse the Montréal selection</a> · <a href="https://coolcode.ca/publicartatlas/">Explore public art</a></p>'''
        if record['key'] in neighbours:
            heading, peers = neighbours[record['key']]
            items = []
            for peer in peers:
                text, named = labels[peer['key']]
                if not named and peer['artist'] != record['artist']:
                    text += " — " + peer['artist']
                items.append(f'<li><a href="../{make_slug(peer)}/">{escape(text)}</a></li>')
            body += (f'<nav aria-labelledby="related"><h2 id="related">{escape(heading)}</h2>'
                     f'<ul>{"".join(items)}</ul></nav>')
        url = f'{BASE}canadian-art/{slug}/'
        (folder / 'index.html').write_text(render(label, url, body, '../../'), encoding='utf-8')
        routes.append(url)
        credit = '' if qualified else ' — ' + escape(record['artist'])
        links.append(f'<li id="{slug}"><a href="./{slug}/">{escape(label)}</a>{credit}</li>')
    body = f'''<p>Explore {len(routes)} artworks in the Musée d’art contemporain de Montréal's public-domain metadata selection. The museum supplies image-specific terms.</p><ul>{''.join(links)}</ul><p><a href="{escape(data['source'], quote=True)}">Source dataset and licence</a></p>'''
    (directory / 'index.html').write_text(render('Montréal museum collection', BASE + 'canadian-art/', body, '../'), encoding='utf-8')
    sitemap = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for url in [BASE, BASE + 'canadian-art/'] + routes:
        ET.SubElement(ET.SubElement(sitemap, 'url'), 'loc').text = url
    ET.ElementTree(sitemap).write(Path(stage) / 'sitemap.xml', encoding='utf-8', xml_declaration=True)
