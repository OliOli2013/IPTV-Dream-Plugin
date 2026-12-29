"""Public directory and selected bouquet regression checks; no network."""
from pathlib import Path
import hashlib
import importlib
import json
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if 'IPTVDream' not in sys.modules:
    package = types.ModuleType('IPTVDream')
    package.__path__ = [str(ROOT)]
    sys.modules['IPTVDream'] = package
world = importlib.import_module('IPTVDream.tools.world_tv')
loader_module = importlib.import_module('IPTVDream.core.playlist_loader')
exporter = importlib.import_module('IPTVDream.export_v2')
PL = dict(kind='countries', code='pl', name='Poland', url='https://iptv-org.github.io/iptv/countries/pl.m3u')
DATA = b"""#EXTM3U
#EXTINF:-1 tvg-id="TVPLocal.pl@City" group-title="News",City TV
#EXTVLCOPT:http-user-agent=Public Player
https://example.test/tv.m3u8
#EXTINF:-1,Duplicate URL
https://example.test/tv.m3u8
#EXTINF:-1,Not live
https://example.test/movie/a.mp4
#EXTINF:-1,Not public
http://127.0.0.1/admin
#EXTINF:-1,Not a network stream
file:///tmp/item
"""


class WorldTV(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        with patch.object(loader_module,'CACHE_DIR', work.name), patch.object(loader_module,'DEFAULT_CONFIG', str(self.root / 'config.json')):
            self.loader = loader_module.PlaylistLoader()
        if hasattr(self.loader.session, 'close'):
            self.addCleanup(self.loader.session.close)
        for key, value in [('BOUQUET_DIR', work.name), ('EPG_CHANNEL_FILE',str(self.root/'channels.xml')),
                           ('EPG_SOURCE_FILE',str(self.root/'sources.xml'))]:
            p = patch.object(exporter,key,value)
            p.start()
            self.addCleanup(p.stop)

    def test_country_and_language_shortcuts_and_categories(self):
        rows = [dict(PL, code='at', name='Austria'), PL, dict(PL, kind='languages', code='pol', name='Polish'),
                dict(PL, kind='categories', code='news', name='News'), dict(PL, kind='categories', code='xxx', name='XXX')]
        self.assertEqual(world.choices(rows,'countries','pl')[0], ('Polska',PL))
        self.assertEqual(world.choices(rows,'languages','pl')[0][0], 'Polski')
        self.assertEqual([x[0] for x in world.choices(rows,'categories','pl')], ['Informacje'])
        self.assertEqual(world.choices(rows,'categories','en')[0][0], 'News')

    def test_untrusted_catalogue_does_not_change_download_host(self):
        with patch.object(world.aio_channels,'_get') as get:
            with self.assertRaises(ValueError):
                world.load(dict(PL,url='https://invalid.test/pl.m3u'), self.loader, None)
            get.assert_not_called()

    def test_api_only_validated_and_live(self):
        with patch.object(world.aio_channels,'_get', return_value=DATA):
            channels = world.load(PL,self.loader,None)
        self.assertEqual(len(channels),1)
        self.assertEqual(channels[0]['epg_id'], 'TVPLocal.pl@City')
        self.assertEqual(channels[0]['headers']['User-Agent'],'Public Player')
        self.assertFalse(world._stream_url('http://10.0.0.1/live'))
        self.assertFalse(world._stream_url('http://localhost:9000/private'))
        self.assertFalse(world._stream_url('http://user:pass@tv.test/live'))
        self.assertFalse(world._stream_url('https://tv.test/live|User-Agent=Override'))

    def test_world_bouquet_isolated_and_sidecar_verified(self):
        with patch.object(world.aio_channels,'_get', return_value=DATA):
            channels = world.load(PL,self.loader,None)
        guide = self.root/'channels.xml'
        guide.write_text('leave unchanged')
        existing = self.root/'bouquets.tv'
        before = '#NAME Existing\n#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "userbouquet.sat.tv" ORDER BY bouquet\n'
        existing.write_text(before)
        rows = world.bouquet_rows(channels,'Telewizja światowa • Polska')
        self.assertEqual(channels[0]['group'],'News')
        for _ in range(2):
            self.assertEqual(exporter.export_bouquets(rows, 'AIO World countries pl', world=True), (1,1))
        file = next(self.root.glob('userbouquet.*.tv'))
        self.assertEqual(existing.read_text().count(file.name), 1)
        self.assertTrue(existing.read_text().startswith(before))
        self.assertEqual(guide.read_text(), 'leave unchanged')
        meta = Path(str(file)+'.aio.json')
        info = json.loads(meta.read_text())
        self.assertEqual(info['sha256'], hashlib.sha256(file.read_bytes()).hexdigest())
        self.assertEqual(info['channels'][0]['ref'], exporter.playback_reference(channels[0])[1]+':')
        self.assertEqual(info['channels'][0]['id'], 'TVPLocal.pl@City')
        self.assertNotIn('example.test', meta.read_text())
        self.assertNotIn('Public Player', meta.read_text())
        file.write_text('manually updated')
        with self.assertRaisesRegex(Exception, 'Edited bouquet preserved'):
            exporter.export_bouquets(rows,'AIO World countries pl',world=True)
        self.assertEqual(file.read_text(), 'manually updated')

    def test_failed_index_rolls_back_both_files(self):
        rows = [dict(title='One',url='https://example.test/1.ts',group='AIO',epg_id='One.pl')]
        exporter.export_bouquets(rows, 'AIO World countries pl', world=True)
        original = {f.name:f.read_bytes() for f in self.root.glob('userbouquet.*')}
        with patch.object(exporter,'add_to_bouquets_index',return_value=False):
            with self.assertRaisesRegex(Exception, 'cannot add'):
                exporter.export_bouquets([dict(rows[0],title='Two')],'AIO World countries pl',world=True)
        self.assertEqual({f.name:f.read_bytes() for f in self.root.glob('userbouquet.*')}, original)
