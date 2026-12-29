# -*- coding: utf-8 -*-
"""The public directory is separate from the user's playlist and provider settings."""
from functools import lru_cache
import json
import os
import re
from urllib.parse import urlsplit

from . import aio_channels
from .media import search_key

KINDS = ('countries', 'languages', 'categories')
NAMES = {
    'pl': ('Telewizja światowa', 'Kraj', 'Język', 'Kategoria'),
    'en': ('World TV', 'Country', 'Language', 'Category'),
    'de': ('Weltfernsehen', 'Land', 'Sprache', 'Kategorie'),
    'es': ('Televisión mundial', 'País', 'Idioma', 'Categoría'),
    'ar': ('تلفزيون العالم', 'البلد', 'اللغة', 'الفئة'),
    'ru': ('Мировое ТВ', 'Страна', 'Язык', 'Категория'),
}
STATION_ID = re.compile(r'^[A-Za-z0-9_+.-]+\.[A-Za-z]{2}(?:@[A-Za-z0-9_+.-]+)?$')


@lru_cache(maxsize=1)
def _polish():
    try:
        with open(os.path.join(os.path.dirname(__file__), 'world_pl.json'), encoding='utf-8') as src:
            return json.load(src)
    except (ValueError, OSError):
        return {}


def names(language):
    return NAMES.get(language, NAMES['en'])


def choices(catalogue, kind, language):
    """Keep PL/pol accessible without scrolling through the full world list."""
    translations = _polish().get(kind, {}) if language == 'pl' else {}
    first = {'countries': 'pl', 'languages': 'pol'}.get(kind)
    rows = []
    for row in catalogue:
        if row.get('kind') != kind or row.get('code') in ('xxx', 'adult'):
            continue
        label = translations.get(row['code']) or row['name']
        rows.append((label, row))
    return sorted(rows, key=lambda x: (x[1]['code'] != first, search_key(x[0])))


def _stream_url(url):
    # External input may not address a receiver-local path or inject playback options.
    if not url or len(url) > 4096 or re.search(r'[\x00-\x20\\|]', url):
        return False
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or '').lower().rstrip('.')
        if (parsed.scheme not in ('http', 'https') or not host or parsed.username is not None
                or parsed.port == 0 or host.endswith(('.local', '.localhost', '.lan'))
                or '%' in host or parsed.fragment):
            return False
        try:
            import ipaddress
            ip = ipaddress.ip_address(host)
        except ValueError:
            return '.' in host and not re.fullmatch(r'[0-9.]+', host)
        return ip.is_global and not ip.is_multicast and not ip.is_reserved
    except (ValueError, ImportError, UnicodeError):
        return False


def load(row, loader, progress):
    """Download only the selected directory; preserve the real XMLTV ID and headers."""
    kind, code, url = row['kind'], row['code'], row['url']
    if (kind not in KINDS or not re.fullmatch(r'[a-z0-9_-]+', code)
            or code in ('xxx', 'adult')
            or url != 'https://iptv-org.github.io/iptv/%s/%s.m3u' % (kind, code)):
        raise ValueError('Invalid catalogue entry')
    raw = aio_channels._get(url, 6 * 1024 * 1024, 25)
    if not raw.lstrip(b'\xef\xbb\xbf \r\n\t').startswith(b'#EXTM3U') or b'#EXTINF:' not in raw:
        raise ValueError('Invalid M3U')
    parsed = loader.parse_m3u_content(raw, progress_callback=progress, content_filter='live')
    seen = set()
    result = []
    for channel in parsed:
        link = channel.get('url', '')
        if link in seen or not _stream_url(link) or channel.get('is_vod') or channel.get('is_adult'):
            continue
        if any(re.search(r'[\r\n\x00]', v) for v in channel.get('headers', {}).values()):
            continue
        cid = channel.get('epg_id', '')
        if not STATION_ID.fullmatch(cid) or len(cid) > 160:
            channel['tvg-id'] = channel['epg_id'] = ''
        seen.add(link)
        result.append(channel)
    return result


def group_title(name, language):
    return '%s • %s' % (names(language)[0], name)


def bouquet_rows(channels, title):
    """Use copies: marking or exporting channels cannot change Favorites or the active list."""
    return [dict(ch, group=title) for ch in channels]


def identity_record(channel, prefix, title):
    cid = channel.get('epg_id') or channel.get('tvg-id') or ''
    if len(cid) > 160 or not STATION_ID.fullmatch(cid):
        return None
    # Deliberately omit the playback address, headers and logo tokens.
    return {'ref':prefix + ':', 'name':title, 'id':cid}
