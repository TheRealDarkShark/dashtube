#!/usr/bin/env python3
"""DashTube data builder: finds Geometry Dash videos on YouTube uploaded before
Jan 16, 2017 (the day Update 2.1 came out) and writes ../data.json.

Every stage is resumable. Raw results are appended to tools/cache/*.jsonl, so a
stopped run picks up where it left off.

    python tools/build_data.py search            # day-by-day YouTube search (slow; stops if YouTube blocks it)
    python tools/build_data.py search --extended # more query variants on busy days
    python tools/build_data.py grow              # channels -> details -> discover, repeated until nothing new
    python tools/build_data.py avatars           # channel pictures still missing
    python tools/build_data.py build             # write data.json
    python tools/build_data.py audit             # check data.json; exits 1 if anything is wrong
    python tools/build_data.py all               # every stage above, in order
    python tools/build_data.py extras            # subscribers, likes, comment counts, full descriptions -> ../extra/
    python tools/build_data.py extras --refresh  # the same, fetching everything again
  (single steps: details, channels, discover)

`extras` is not part of `all`. It needs a YouTube Data API key (about 730 quota units), reads data.json
without changing it, and replaces extra/ only when every id has been fetched and the new folder passes its audit.

Uses YouTube's own web API (the one youtube.com calls), throttled. Needs `requests`.
YouTube answers fast searching with an "unusual traffic" block that lasts a while; the search stage
then stops by itself, and everything else (channel listings, video details) keeps working.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import logging
import os
import random
import re
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'tools', 'cache')
DATA = os.path.join(ROOT, 'data.json')

FIRST_DAY = dt.date(2013, 1, 1)
LAST_DAY = dt.date(2017, 1, 15)   # last day listed (Pacific). Update 2.1 came out Jan 16, 2017.
CAP = '2017-01-16'                # Pacific date: this day and later are never listed
GD_OUT = '2013-08-13'             # Geometry Dash 1.0 came out; earlier videos count only from RobTop or titled "Geometry Dash"
MIN_VIEWS = 1000
ROBTOP = 'UCz_yk8mDSAnxJq0ar66L4sw'
API = 'https://www.youtube.com/youtubei/v1/'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'
CATS = ('official', 'levels', 'demons', 'creators', 'community', 'guides', 'more')

# Era starts (Pacific dates), used by the audit to print boundary samples. Same table as index.html.
ERAS = [('1.0', '2013-08-13'), ('1.1', '2013-09-10'), ('1.2', '2013-10-14'), ('1.3', '2013-11-20'),
        ('1.4', '2013-12-26'), ('1.5', '2014-01-30'), ('1.6', '2014-03-25'), ('1.7', '2014-05-21'),
        ('1.8', '2014-08-07'), ('1.9', '2014-11-09'), ('2.0', '2015-08-26')]

# ---------------------------------------------------------------- what counts as Geometry Dash
GD_NAME = re.compile(
    r'\bge?o?m?[eoa]?tr[iyí]a?[\s_.\-]{0,2}d[ae]sh'  # geometry dash, geometrydash, geometri/geomtry/gemetry/geomotry dash, geometry desh
    r'|геометр[иыя]\w*[\s_\-]*д[аэе]ш'              # Russian
    r'|지오메트리\s*대[쉬시]'                        # Korean
    r'|ジオメトリー?\s*ダッシュ'                      # Japanese
    r'|几何冲刺|幾何衝刺'                            # Chinese
    r'|جيومتري\s*داش',                              # Arabic
    re.I)

OFFICIAL_DISTINCT = ['Stereo Madness', 'Polargeist', 'Base After Base', "Can'?t Let Go", 'xStep', 'Clutterfunk',
                     'Theory of Everything 2', 'Theory of Everything', 'Electroman Adventures', 'Clubstep',
                     'Electrodynamix', 'Hexagon Force', 'Blast Processing', 'Geometrical Dominator', 'Deadlocked',
                     'The Seven Seas', 'Viking Arena', 'Airborne Robots', 'Space Pirates', 'Monster Dance Off']
OFFICIAL_GENERIC = ['Back on Track', 'Dry Out', 'Jumper', 'Time Machine', 'Cycles', 'Payload', 'Beast Mode',
                    'Machina', 'Years', 'Frontlines', 'Striker', 'Embers', 'Round 1']
USER_LEVELS = ['Bloodbath', 'Sonic Wave', 'Cataclysm', 'Yatagarasu', 'Ultra Violence', 'Nine Circles', 'The Nightmare',
               'Duelo Maestro', 'Toxic Factory', 'Windy Landscape', 'Fairydust', 'Retray', 'Platinum Adventure',
               'Death Moon', 'Aftercatabath', 'Cadrega City', 'Ice Carbon Diablo', 'Crimson Planet', 'Sakupen Hell',
               'Plasma Pulse', 'Ultra Paracosm', 'Lucid Nightmares', 'Black Blizzard', 'Deadly Clubstep',
               'Theory of Skillness', 'Bausha Vortex', 'Hexagon Dimension', 'Cyber Chaos', 'Magma Bound',
               'The Ultimate Phase', 'Heaven Sky', 'Frozen Days', 'Dorabae', 'Supersonic Zone', 'Dash Spider',
               'Speed Racer', 'Hyper Paracosm', 'Jawbreaker', 'Fantasy Planet', 'Phobos', 'Clutterfunk 2',
               'Clubstep 2', 'Electrodynamix 2', 'Hexagon Force 2', 'Fingerbang', 'Bloodlust', 'Necropolis',
               'Gamma Ray', 'Thinking Space', 'Sunset Sandstorm', 'Allegiance', 'Cosmic Dreamer', 'Forest Temple']
CREATORS = ['Viprin', 'Krazyman50', 'Zobros', 'Serponge', 'Michigun', 'Etzer', 'Sunix', 'TrusTa', 'Funnygame',
            'Manix648', 'Knobbelboy', 'ZenthicAlpha', 'Wulzy', 'Glittershroom', 'Jeyzor', 'Spu7nix', 'Adiale',
            'Ggb0y', 'Woogi1411', 'Noobas', 'Cyclic', 'Riot', 'Andromeda', 'Colon', 'Robtop', 'Rob Top', 'RobTopGames',
            'DorabaeGD', 'Lemons', 'Rustam', 'Jakerz', 'Xender Game', 'Npesta', 'Mbed', 'Sea1997', 'ThePuffin',
            'Juniper', 'Shulkern', 'Panman', 'SrGuillester', 'FlaaFlaa', 'TheRealDarnoc', 'Codex', 'Mulpan', 'Rlol']


def _words(names):
    return r'\b(?:' + '|'.join(re.escape(n).replace("'\\?", "'?") if "'?" in n else re.escape(n) for n in names) + r')\b'


# Names that point at Geometry Dash only when something else already does (several are also words or other games).
DISTINCT = re.compile(_words(OFFICIAL_DISTINCT + USER_LEVELS + CREATORS) +
                      r"|\b(?:insane|extreme|hard|medium|easy) demons?\b|\buser coins\b|\bsecret coins\b"
                      r"|\bmega ?collab|\bgauntlets?\b|\bmap ?packs?\b|\bdemon (?:list|run)", re.I)
GENERIC = re.compile(_words(OFFICIAL_GENERIC) +
                     r"|(?-i:\bGD\b)|\bdemons?\b|\bverif|\b100\s?%|\bcoins?\b|\bcollab|\blayout|\bnerf|\bbuff|\bXL\b"
                     r"|\brated\b|\bfeatured\b|\blevel request|\bmagic level|\bwave\b|\bship\b|\bufo\b|\bdual\b"
                     r"|\bcube\b|\blevel ?\d|\bsneak ?peek", re.I)
# Titles about another game. Videos that only mention GD in tags/description and name one of these are rejected.
OTHER_GAMES = re.compile(
    r'\b(?:minecraft|five nights|fnaf|roblox|gta|grand theft|call of duty|cod\b|black ops|fortnite|undertale|'
    r'terraria|pok[eé]mon|mario|zelda|clash (?:royale|of clans)|agar\.?io|slither\.?io|diep\.?io|piano tiles|'
    r'flappy bird|impossible game|bit\.?trip|cs:?go|counter.?strike|overwatch|osu!?|league of legends|dota|'
    r'world of warcraft|ratchet|doom\b|mortal kombat|smash bros|splatoon|subway surfers|temple run|'
    r'angry birds|plants? ?vs\.?|happy wheels|garry|tf2|team fortress|rocket league|hearthstone|skyrim|fallout|'
    r'sims\b|portal 2|bendy|hello neighbor|super meat boy|crossy road|color switch|'
    r'dashy square|shooty|cuphead|unturned|growtopia|pixel gun|geometry wars|polytopia|soundodger|'
    r'babysitter bloodbath|herobrine|bloons|dub ?dash|maplestory|boomlings|memory mastermind|pixel warfare|'
    r'stick ?(?:man|figure)s? (?:combat|fight)|apks?\b|mega ?pack juegos|monster truck|nun attack|super hexagon|audiosurf|'
    r'dash till puff|badland\]|beat stomper|magmml|rockman|smbx)', re.I)    # "[BADLAND]" = the game, not the GD song/level
NOT_GD = re.compile(r'\bnon[- ]?geometry ?dash|\bnot (?:a |about )?geometry ?dash', re.I)
LEVEL_NAMES = sorted(OFFICIAL_DISTINCT + OFFICIAL_GENERIC + USER_LEVELS, key=len, reverse=True)
# When each main level came out (Pacific dates). A musician's own upload of a song from before the game used it
# is a song release, not a Geometry Dash video, even if its tags mention the game now.
LEVEL_OUT = {'Stereo Madness': '2013-08-13', 'Back on Track': '2013-08-13', 'Polargeist': '2013-08-13', 'Dry Out': '2013-08-13',
             'Base After Base': '2013-08-13', "Can't Let Go": '2013-08-13', 'Jumper': '2013-08-13', 'Time Machine': '2013-09-10',
             'Cycles': '2013-10-14', 'xStep': '2013-11-20', 'Clutterfunk': '2013-12-26', 'Theory of Everything': '2014-01-30',
             'Electroman Adventures': '2014-03-25', 'Clubstep': '2014-03-25', 'Electrodynamix': '2014-05-21',
             'Hexagon Force': '2014-08-07', 'Blast Processing': '2014-11-09', 'Theory of Everything 2': '2014-11-09',
             'Geometrical Dominator': '2015-08-26', 'Deadlocked': '2015-08-26', 'The Seven Seas': '2015-12-19',
             'Viking Arena': '2015-12-19', 'Airborne Robots': '2015-12-19', 'Payload': '2016-12-22', 'Beast Mode': '2016-12-22',
             'Machina': '2016-12-22', 'Years': '2016-12-22', 'Frontlines': '2016-12-22', 'Space Pirates': '2016-12-22',
             'Striker': '2016-12-22', 'Embers': '2016-12-22', 'Round 1': '2016-12-22', 'Monster Dance Off': '2016-12-22'}
LEVEL_OUT_RE = [(re.compile(_words([n]), re.I), d) for n, d in LEVEL_OUT.items()]
MUSICIANS = re.compile(r'^(?:waterflame|dex ?arson|djvi|f-?777|dj-?nate|foreverbound|step|mdk|creo|xtrullor|boom ?kitty|'
                       r'paragonx9|envy|dimrain47|camellia|bossfight|virtual riot|rukkus|lchavasse|partition 36|'
                       r'kevin macleod|eh!?de|aeron|nk|cymatics|meganeko|sharks|f777)(?:\b|$)', re.I)


def song_before_level(r):
    """A musician's own upload that isn't the song of a main level already in the game (a song release, or a song
    the game only used later). Uploads that say "Geometry Dash" in the title never reach this check."""
    return bool(MUSICIANS.search(r.get('ch', '').strip())) and \
        not any(d <= r['pub'][:10] and rx.search(r['t']) for rx, d in LEVEL_OUT_RE)


# Filler tags that say nothing about what a video shows.
JUNK_TAGS = {'youtube editor', 'youtube capture', 'intro', 'introduction', 'preview', 'gameplay', 'video', 'videos',
             'game', 'games', 'mobile', 'android', 'ios', 'pc', 'steam', 'everyplay', 'replay', 'playing'}
AUTO_TITLE = re.compile(r'^webcam video from', re.I)    # titles a webcam or slideshow tool made up


def own_evidence(r):
    """Signs in the video itself, not in its channel's name, that it is about Geometry Dash."""
    t, tags = r['t'], ' '.join(r.get('kw') or [])
    return bool(GD_NAME.search(t) or DISTINCT.search(t) or GENERIC.search(t) or GD_NAME.search(tags)
                or r.get('dgd') or GD_NAME.search(r.get('d', '')))


def topical_tags(r):
    """Tags that say what a video is about: not filler like '..', and not just the channel's own name."""
    own = set(re.findall(r'[^\W\d_]+', r.get('ch', '').lower()))
    out = []
    for k in r.get('kw') or []:
        k2 = k.lower().strip()
        words = re.findall(r'[^\W\d_]+', k2)
        if sum(len(w) for w in words) < 3 or k2 in JUNK_TAGS or set(words) <= own:
            continue
        out.append(k)
    return out
OFFICIAL_RE = re.compile(_words(OFFICIAL_DISTINCT), re.I)
DEMON_NAMES_RE = re.compile(_words(USER_LEVELS + ['Clubstep', 'Theory of Everything 2', 'Deadlocked']), re.I)


def loose_gd(title):
    return bool(GD_NAME.search(title) or DISTINCT.search(title) or GENERIC.search(title))


# ---------------------------------------------------------------- dates (Pacific, as YouTube shows them)
def us_pacific_offset(utc):
    """-7 during US daylight time (second Sunday of March 10:00 UTC to first Sunday of November 09:00 UTC), else -8."""
    y = utc.year
    mar1 = dt.datetime(y, 3, 1)
    start = mar1 + dt.timedelta(days=(6 - mar1.weekday()) % 7 + 7, hours=10)
    nov1 = dt.datetime(y, 11, 1)
    end = nov1 + dt.timedelta(days=(6 - nov1.weekday()) % 7, hours=9)
    return -7 if start <= utc < end else -8


def to_pacific(stamp):
    """ISO time with any offset -> 'YYYY-MM-DDTHH:MM:SS-0X:00' in US Pacific time, or '' if unreadable."""
    try:
        t = dt.datetime.fromisoformat(stamp.replace('Z', '+00:00'))
    except ValueError:
        return ''
    if t.tzinfo is None:
        return ''
    utc = t.astimezone(dt.timezone.utc).replace(tzinfo=None)
    off = us_pacific_offset(utc)
    local = utc + dt.timedelta(hours=off)
    return local.strftime('%Y-%m-%dT%H:%M:%S') + f'-0{-off}:00'


# ---------------------------------------------------------------- network
class Blocked(Exception):
    """YouTube answered a search with its 'unusual traffic' page: stop searching for now."""


class Net:
    def __init__(self, rate=6.0, jitter=False):
        self.interval = 1.0 / rate
        self.jitter = jitter
        self.lock = threading.Lock()
        self.next_t = 0.0
        self.pause_until = 0.0
        self.big_until = 0.0
        self.backoff = 0.0
        self.last_throttle = 0.0
        self.local = threading.local()
        self.key = ''           # YouTube Data API key: when set, details and avatars use the API
        self.version = '2.20241120.01.00'
        self.stats = collections.Counter()

    def session(self):
        s = getattr(self.local, 's', None)
        if s is None:
            s = requests.Session()
            s.headers.update({'User-Agent': UA, 'Accept-Language': 'en-US,en;q=0.9'})
            s.cookies.set('SOCS', 'CAI', domain='.youtube.com')
            self.local.s = s
        return s

    def ctx(self):
        return {'client': {'clientName': 'WEB', 'clientVersion': self.version, 'hl': 'en', 'gl': 'US'}}

    def init_version(self):
        try:
            r = self.session().get('https://www.youtube.com/?hl=en', timeout=30)
            m = re.search(r'"INNERTUBE_CLIENT_VERSION":"([\d.]+)"', r.text)
            if m:
                self.version = m.group(1)
        except requests.RequestException:
            pass
        log(f'client version {self.version}')

    def wait_turn(self):
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next_t, self.pause_until)
            self.next_t = t + self.interval * (random.uniform(0.6, 1.6) if self.jitter else 1.0)
        d = t - time.monotonic()
        if d > 0:
            time.sleep(d)

    def pause(self, secs, why):
        with self.lock:
            until = time.monotonic() + secs
            if until > self.pause_until:
                self.pause_until = until
                log(f'  pausing {secs:.0f}s ({why})')

    def throttle(self, why, small=False):
        with self.lock:
            now = time.monotonic()
            if small:
                pause = 5.0
            else:
                if now < self.big_until:   # requests already in flight when the pause began: don't escalate again
                    return
                if now - self.last_throttle > 600:
                    self.backoff = 0
                self.backoff = min(900.0, max(30.0, self.backoff * 2))
                self.last_throttle = now
                pause = self.backoff
                self.big_until = now + pause
            if now + pause > self.pause_until:
                self.pause_until = now + pause
                log(f'  pausing {pause:.0f}s ({why})')
            self.stats['throttle'] += 1

    def post(self, endpoint, body, tries=8):
        for _ in range(tries):
            self.wait_turn()
            try:
                r = self.session().post(API + endpoint + '?prettyPrint=false', json=body, timeout=30)
            except requests.RequestException as e:
                self.throttle(f'{e.__class__.__name__}', small=True)
                continue
            self.stats['req'] += 1
            if r.status_code == 200:
                try:
                    return r.json()
                except ValueError:
                    self.throttle('bad JSON', small=True)
                    continue
            if r.status_code in (400, 404):
                return None
            if endpoint == 'search' and r.status_code in (403, 429):
                raise Blocked(f'HTTP {r.status_code}')
            self.throttle(f'HTTP {r.status_code}', small=r.status_code >= 500)
        raise RuntimeError(f'gave up on {endpoint}')

    def get(self, url, tries=5):
        for _ in range(tries):
            self.wait_turn()
            try:
                r = self.session().get(url, timeout=30)
            except requests.RequestException as e:
                self.throttle(f'{e.__class__.__name__}', small=True)
                continue
            self.stats['req'] += 1
            if r.status_code == 200:
                return r.text
            if r.status_code in (400, 404):
                return None
            self.throttle(f'HTTP {r.status_code}', small=r.status_code >= 500)
        raise RuntimeError('gave up on GET')


# ---------------------------------------------------------------- YouTube Data API v3 (optional, needs a key)
class QuotaOut(Exception):
    """The API key's daily quota is used up (it resets at midnight Pacific)."""


def api_key():
    """From the YT_API_KEY environment variable, or tools/cache/api_key.txt (git-ignored)."""
    k = os.environ.get('YT_API_KEY', '').strip()
    p = os.path.join(CACHE, 'api_key.txt')
    if not k and os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            k = f.read().strip()
    return k


def api_call(net, endpoint, params):
    for _ in range(5):
        net.wait_turn()
        try:
            r = net.session().get('https://www.googleapis.com/youtube/v3/' + endpoint,
                                  params=dict(params, key=net.key), timeout=30)
        except requests.RequestException as e:
            net.throttle(f'API {e.__class__.__name__}', small=True)
            continue
        net.stats['api'] += 1
        if r.status_code == 200:
            return r.json()
        try:
            err = r.json()['error']
            reason = (err.get('errors') or [{}])[0].get('reason', '') or err.get('status', '')
            msg = err.get('message', '')
        except (ValueError, KeyError, TypeError):
            reason, msg = '', r.text[:200]
        if reason in ('quotaExceeded', 'dailyLimitExceeded', 'rateLimitExceeded') and 'quota' in (reason + msg).lower():
            raise QuotaOut(msg or reason)
        if r.status_code in (400, 401, 403, 404):
            raise RuntimeError(f'API {endpoint}: HTTP {r.status_code} {reason}: {msg[:200]}')
        net.throttle(f'API HTTP {r.status_code}', small=True)
    raise RuntimeError(f'API {endpoint}: gave up')


def iso_dur(s):
    m = re.fullmatch(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?', s or '')
    if not m:
        return 0
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + se


def api_videos(net, ids):
    """One videos.list call (1 quota unit) for up to 50 ids. Same record shape as fetch_player."""
    j = api_call(net, 'videos', {'part': 'snippet,contentDetails,statistics', 'id': ','.join(ids), 'maxResults': 50})
    got = {}
    for it in j.get('items', []):
        sn, cd, stt = it.get('snippet', {}), it.get('contentDetails', {}), it.get('statistics', {})
        desc = sn.get('description') or ''
        got[it['id']] = {'id': it['id'], 'st': 'OK', 'pub': sn.get('publishedAt', ''), 't': sn.get('title', ''),
                         'cid': sn.get('channelId', ''), 'ch': sn.get('channelTitle', ''),
                         'len': iso_dur(cd.get('duration')), 'views': int(stt.get('viewCount') or 0),
                         'kw': sn.get('tags') or [], 'd': desc[:300], 'dgd': bool(GD_NAME.search(desc)),
                         'cat': sn.get('categoryId', ''), 'live': sn.get('liveBroadcastContent', 'none') != 'none',
                         'src': 'api'}
    # not returned = deleted, private or terminated
    return [got.get(v) or {'id': v, 'st': 'GONE', 'src': 'api'} for v in ids]


def run_batches(items, size, fn, workers, label):
    """run_pool over batches of `size`; stops everything cleanly when the API quota runs out."""
    stop = threading.Event()

    def one(batch):
        if stop.is_set():
            return
        try:
            fn(list(batch))
        except QuotaOut as e:
            if not stop.is_set():
                stop.set()
                log(f'  {label}: API quota used up ({e}); stopping. It resets at midnight Pacific; rerun then.')

    batches = [tuple(items[i:i + size]) for i in range(0, len(items), size)]
    run_pool(batches, one, workers, label)
    return not stop.is_set()


class Store:
    def __init__(self, name):
        self.path = os.path.join(CACHE, name + '.jsonl')
        self.lock = threading.Lock()

    def load(self):
        out = []
        if os.path.exists(self.path):
            with open(self.path, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            out.append(json.loads(line))
                        except ValueError:
                            pass  # half-written last line after a crash
        return out

    def add(self, rec):
        line = json.dumps(rec, ensure_ascii=False, separators=(',', ':'))
        with self.lock, open(self.path, 'a', encoding='utf-8') as f:
            f.write(line + '\n')


def log(msg):
    print(time.strftime('%H:%M:%S ') + msg, flush=True)


def run_pool(tasks, fn, workers, label):
    done = 0
    total = len(tasks)
    lock = threading.Lock()
    t0 = time.monotonic()

    def wrap(task):
        nonlocal done
        try:
            if fn(task) == 'skip':   # the stage was stopped: not done, don't report it as progress
                return
        except Exception as e:  # noqa: BLE001 - one bad item must not stop a multi-hour run
            log(f'  {label}: {task!r:.80} failed: {e}')
        with lock:
            done += 1
            if done % 250 == 0 or done == total:
                el = time.monotonic() - t0
                eta = el / done * (total - done)
                log(f'  {label}: {done}/{total}  ({el / 60:.0f} min, ~{eta / 60:.0f} min left)')

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(wrap, tasks))


# ---------------------------------------------------------------- parsing helpers
def walk(o, key):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                yield v
            yield from walk(v, key)
    elif isinstance(o, list):
        for x in o:
            yield from walk(x, key)


def text(t):
    if not t:
        return ''
    if isinstance(t, str):
        return t
    return t.get('simpleText') or t.get('content') or ''.join(r.get('text', '') for r in t.get('runs', []))


def parse_views(s, compact=False):
    """'1,234 views' / '1.2K views' / 'No views'; with compact=True also a bare '1.4M' or '234'."""
    s = (s or '').replace('\u202f', ' ').replace('\xa0', ' ').strip()
    if not s:
        return -1
    if re.match(r'no views', s, re.I):
        return 0
    m = re.fullmatch(r'([\d.,]+)\s*([KMB])?\s*views?', s, re.I) or (compact and re.fullmatch(r'([\d.,]+)\s*([KMB])?', s, re.I))
    if not m:
        return -1
    n = float(m.group(1).replace(',', ''))
    if m.group(2):
        n *= {'K': 1e3, 'M': 1e6, 'B': 1e9}[m.group(2).upper()]
    return int(n)


def parse_age(s):
    """Whole years since upload from '9 years ago' / '9y ago' / 'Streamed 9 years ago'; 0 if under a year, -1 if unknown."""
    m = re.search(r'(\d+)\s*(years?|y|months?|mo|weeks?|w|days?|d|hours?|h|minutes?|min|m|seconds?|s)\s+ago', s or '')
    if not m:
        return -1
    return int(m.group(1)) if m.group(2) in ('year', 'years', 'y') else 0


def parse_len(s):
    parts = (s or '').strip().split(':')
    if len(parts) < 2 or not all(p.isdigit() for p in parts):
        return -1
    n = 0
    for p in parts:
        n = n * 60 + int(p)
    return n


def norm_av(u):
    if not u:
        return ''
    if u.startswith('//'):
        u = 'https:' + u
    if not re.match(r'https://yt3\.(?:ggpht|googleusercontent)\.com/', u):
        return ''
    return re.sub(r'=s\d+[^/]*$', '', u)


def cont_token(j):
    tok = None
    for c in walk(j, 'continuationItemRenderer'):
        t = next(walk(c, 'token'), None)
        if t:
            tok = t
    return tok


def from_video_renderer(v):
    vid = v.get('videoId')
    if not vid:
        return None
    owner = v.get('ownerText') or v.get('longBylineText') or v.get('shortBylineText') or {}
    cid = next((b for b in walk(owner, 'browseId') if str(b).startswith('UC')), '')
    av = next(walk(v.get('channelThumbnailSupportedRenderers', {}), 'url'), '')
    return {'id': vid, 't': text(v.get('title')), 'cid': cid, 'ch': text(owner), 'av': norm_av(av),
            'views': parse_views(text(v.get('viewCountText'))), 'len': parse_len(text(v.get('lengthText'))),
            'age': parse_age(text(v.get('publishedTimeText')))}


def from_lockup(x):
    if x.get('contentType') != 'LOCKUP_CONTENT_TYPE_VIDEO' or not x.get('contentId'):
        return None
    md = x.get('metadata', {}).get('lockupMetadataViewModel', {})
    parts = [text(p.get('text')) for row in walk(md.get('metadata', {}), 'metadataParts') for p in row]
    views = next((parse_views(p) for p in parts if parse_views(p) >= 0), -1)
    if views < 0:   # compact rows (related videos): [channel, '1.4M', '9y ago']
        views = next((parse_views(p, True) for p in parts[1:] if parse_views(p, True) >= 0), -1)
    age = next((parse_age(p) for p in parts if parse_age(p) >= 0), -1)
    ch = next((p for p in parts if parse_views(p, True) < 0 and parse_age(p) < 0), '')
    badges = [text(b.get('text')) for b in walk(x, 'thumbnailBadgeViewModel')]
    ln = next((parse_len(b) for b in badges if parse_len(b) >= 0), -1)
    cid = next((b for b in walk(x, 'browseId') if str(b).startswith('UC')), '')
    av = ''
    for a in walk(x, 'avatarViewModel'):
        av = next(walk(a, 'url'), '')
        break
    return {'id': x['contentId'], 't': text(md.get('title')), 'cid': cid, 'ch': ch, 'av': norm_av(av),
            'views': views, 'len': ln, 'age': age}


def items_in(j):
    out = {}
    for v in walk(j, 'videoRenderer'):
        it = from_video_renderer(v)
        if it:
            out.setdefault(it['id'], it)
    for x in walk(j, 'lockupViewModel'):
        it = from_lockup(x)
        if it:
            out.setdefault(it['id'], it)
    return out


def worth_details(it):
    """Listing says it could be old enough and popular enough."""
    return (it['age'] < 0 or it['age'] >= 9) and (it['views'] < 0 or it['views'] >= MIN_VIEWS)


# ---------------------------------------------------------------- stage: search
BASE = [('geometry dash', ''), ('geometry dash', 'CAI%3D'), ('geometry dash', 'CAM%3D'), ('gd', ''),
        ('geometry dash demon', ''), ('geometry dash level', ''), ('geometry dash 100%', '')]
EXTRA = [  # (query, first day, last day)
    ('geometry dash collab', None, None), ('geometry dash megacollab', '2014-06-01', None),
    ('geometry dash layout', '2015-06-01', None), ('geometry dash verified', None, None),
    ('geometry dash extreme demon', '2015-08-01', None), ('geometry dash insane demon', None, None),
    ('geometry dash animation', None, None), ('geometry dash tutorial', None, None),
    ('geometry dash song', None, None), ('geometry dash rage', None, None), ('geometry dash funny', None, None),
    ('geometry dash all coins', None, None), ('geometry dash custom level', None, None),
    ('geometry dash creator', None, None), ('geometry dash top 10', None, None),
    ('geometry dash gameplay', None, None), ('geometry dash live', None, None),
    ('geometry dash 1.9', '2014-08-01', '2015-12-31'), ('geometry dash 2.0', '2014-11-01', None),
    ('geometry dash 2.1', '2015-09-01', None), ('geometry dash meltdown', '2015-11-15', None),
    ('geometry dash world', '2016-11-15', None), ('geometry dash lite', None, None),
    ('geometry dash steam', '2014-12-01', None), ('geometry dash español', None, None),
    ('geometry dash nivel', None, None), ('geometry dash português', None, None), ('geometry dash fase', None, None),
    ('геометри даш', None, None), ('지오메트리 대쉬', None, None), ('ジオメトリーダッシュ', None, None),
    ('geometry dash indonesia', None, None), ('geometry dash deutsch', None, None),
    ('geometry dash français', None, None), ('geometry dash italiano', None, None), ('geometry dash polski', None, None),
    ('geometry dash türkçe', None, None), ('geometry dash việt', None, None)]


def days():
    d = FIRST_DAY
    while d <= LAST_DAY:
        yield d
        d += dt.timedelta(days=1)


def search_todo(done=None):
    """Base day queries not run yet, shuffled over the whole period (so a stopped run still samples every year)."""
    if done is None:
        done = {r['k'] for r in Store('search').load()}
    tasks = [(q, sp, d) for d in days() for q, sp in BASE if f'{q}|{sp}|{d}' not in done]
    random.Random(7).shuffle(tasks)
    return tasks


def stage_search(net, workers, extended, threshold, max_blocks=8):
    """YouTube blocks search for a while (about ten minutes) from an address that searches too fast
    ('unusual traffic'). This runs slowly, waits out each block, and stops after several; rerun to continue."""
    st = Store('search')
    done = {r['k'] for r in st.load()}
    stop = threading.Event()
    blocks = [0]
    lock = threading.Lock()

    def one(task):
        q, sp, day = task
        body = {'context': net.ctx(), 'query': f'{q} after:{day} before:{day + dt.timedelta(days=1)}'}
        if sp:
            body['params'] = sp
        for _ in range(3):
            if stop.is_set():
                return 'skip'
            items = {}
            try:
                j = net.post('search', body)
                pages = 0
                while j is not None:
                    pages += 1
                    got = items_in(j)
                    new = [i for i in got if i not in items]
                    for i in new:
                        items[i] = got[i]
                    tok = cont_token(j)
                    if not tok or len(new) < 5 or pages >= 3:
                        break
                    j = net.post('search', {'context': net.ctx(), 'continuation': tok})
            except Blocked as e:
                with lock:
                    if net.pause_until > time.monotonic():
                        continue          # already waiting out this block
                    blocks[0] += 1
                    if blocks[0] > max_blocks:
                        stop.set()
                        log(f'  search: blocked {blocks[0]} times; stopping. Rerun later to continue.')
                        return
                    net.pause(600, f'YouTube is blocking searches ({e}), block {blocks[0]}')
                continue
            st.add({'k': f'{q}|{sp}|{day}', 'items': list(items.values())})
            return

    tasks = search_todo(done)
    log(f'search: {len(tasks)} base queries to run ({len(done)} done before)')
    run_pool(tasks, one, workers, 'search')
    if not extended or stop.is_set():
        return
    per_day = collections.defaultdict(set)
    for r in st.load():
        q, sp, d = r['k'].split('|')
        if (q, sp) in BASE:
            per_day[d].update(i['id'] for i in r['items'])
    done = {r['k'] for r in st.load()}
    tasks = []
    for d in days():
        ds = str(d)
        if len(per_day[ds]) < threshold:
            continue
        for q, a, b in EXTRA:
            if (a and ds < a) or (b and ds > b) or f'{q}||{d}' in done:
                continue
            tasks.append((q, '', d))
    random.Random(8).shuffle(tasks)
    busy = sum(1 for d in days() if len(per_day[str(d)]) >= threshold)
    log(f'search --extended: {busy} busy days, {len(tasks)} extra queries to run')
    run_pool(tasks, one, workers, 'search+')


# ---------------------------------------------------------------- stage: details
def fetch_player(net, vid):
    for attempt in range(6):
        j = net.post('player', {'context': net.ctx(), 'videoId': vid, 'contentCheckOk': True, 'racyCheckOk': True})
        if j is None:
            return {'id': vid, 'st': 'HTTP'}
        ps = j.get('playabilityStatus', {})
        status, why = ps.get('status', ''), ps.get('reason', '') or text(ps.get('errorScreen', {}).get('playerErrorMessageRenderer', {}).get('reason'))
        mf = j.get('microformat', {}).get('playerMicroformatRenderer', {})
        vd = j.get('videoDetails', {})
        if not mf.get('publishDate') and 'bot' in why.lower():
            net.throttle('bot check')
            continue
        if not mf.get('publishDate'):
            got = watch_page(net, vid)
            if got:
                mf, vd = got
        if not mf.get('publishDate'):
            return {'id': vid, 'st': status or 'NOMETA', 'why': why[:160]}
        desc = vd.get('shortDescription') or text(mf.get('description')) or ''
        return {'id': vid, 'st': 'OK', 'pub': mf.get('publishDate'),
                't': vd.get('title') or text(mf.get('title')),
                'cid': vd.get('channelId') or mf.get('externalChannelId', ''),
                'ch': vd.get('author') or mf.get('ownerChannelName', ''),
                'len': int(vd.get('lengthSeconds') or mf.get('lengthSeconds') or 0),
                'views': int(vd.get('viewCount') or mf.get('viewCount') or 0),
                'kw': vd.get('keywords') or [], 'd': desc[:300], 'dgd': bool(GD_NAME.search(desc)),
                'cat': mf.get('category', ''), 'live': bool(vd.get('isLiveContent'))}
    raise RuntimeError('bot check kept failing')


def watch_page(net, vid):
    html = net.get(f'https://www.youtube.com/watch?v={vid}&hl=en&gl=US')
    if not html:
        return None
    m = re.search(r'ytInitialPlayerResponse\s*=\s*(\{.+?\})\s*;\s*(?:var\s|</script>)', html, re.S)
    if not m:
        return None
    try:
        pj = json.loads(m.group(1))
    except ValueError:
        return None
    return pj.get('microformat', {}).get('playerMicroformatRenderer', {}), pj.get('videoDetails', {})


def legacy():
    """The original hand-checked list (1,058 videos), copied once from data.json before the first rebuild."""
    path = os.path.join(CACHE, 'legacy_data.json')
    if not os.path.exists(path):
        if not os.path.exists(DATA):
            return {}, {}
        with open(DATA, encoding='utf-8') as f:
            d = json.load(f)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False)
    with open(path, encoding='utf-8') as f:
        d = json.load(f)
    rows = {r[0]: {'id': r[0], 't': r[1], 'cid': d['c'][r[2]][0], 'ch': d['c'][r[2]][1], 'len': r[3], 'views': r[4],
                   'pub': r[5], 'cat': r[6], 'lab': r[7]} for r in d['v']}
    chans = {c[0]: c for c in d['c']}
    return rows, chans


def candidates():
    """Video ids worth a details lookup: search hits, channel-crawl hits and the original list."""
    want = {}
    for r in Store('search').load() + Store('found').load():
        for it in r['items']:
            if worth_details(it):
                want.setdefault(it['id'], it)
    for r in Store('channels').load():
        if r.get('st') != 'OK':
            continue
        items = r['items']
        heavy = bool(items) and sum(loose_gd(i['t']) for i in items) / len(items) >= 0.3
        for it in items:
            if worth_details(it) and (heavy or loose_gd(it['t'])):
                it = dict(it, cid=it.get('cid') or r['cid'])
                want.setdefault(it['id'], it)
    for vid, row in legacy()[0].items():
        want.setdefault(vid, row)
    return want


def stage_details(net, workers):
    st = Store('details')
    recs = st.load()
    if net.key:   # the API also answers for age-restricted videos the web player wanted a sign-in for
        have = {r['id'] for r in recs if r.get('st') in ('OK', 'GONE')}
    else:
        have = {r['id'] for r in recs}
    want = candidates()
    tasks = [v for v in want if v not in have]
    if net.key:
        log(f'details (API): {len(want)} candidates, {len(tasks)} to look up, about {len(tasks) // 50 + 1} quota units')

        def batch(ids):
            for rec in api_videos(net, ids):
                st.add(rec)
        run_batches(tasks, 50, batch, workers, 'details')
        return
    log(f'details: {len(want)} candidates, {len(tasks)} to look up')
    run_pool(tasks, lambda vid: st.add(fetch_player(net, vid)), workers, 'details')


# ---------------------------------------------------------------- stage: channels
def crawl_channel(net, cid):
    j = net.post('browse', {'context': net.ctx(), 'browseId': cid, 'params': 'EgZ2aWRlb3PyBgQKAjoA'})
    if j is None:
        return {'cid': cid, 'st': 'ERR'}
    cm = j.get('metadata', {}).get('channelMetadataRenderer', {})
    av = norm_av(((cm.get('avatar') or {}).get('thumbnails') or [{}])[0].get('url', ''))
    tok = None
    for li in walk(j, 'listItemViewModel'):     # older layout: sort menu
        if text(li.get('title')) == 'Oldest':
            tok = next(walk(li, 'token'), None)
    for ch in walk(j, 'chipViewModel'):         # 2026 layout: Latest / Popular / Oldest chips
        if text(ch.get('text')) == 'Oldest':
            tok = next(walk(ch, 'token'), None) or tok
    oldest = bool(tok)
    if tok:
        j = net.post('browse', {'context': net.ctx(), 'continuation': tok})
    items, pages, stop, gave_up = [], 0, False, False
    while j is not None and pages < 80:
        pages += 1
        for x in walk(j, 'lockupViewModel'):
            it = from_lockup(x)
            if not it:
                continue
            if oldest and 0 <= it['age'] < 9:
                stop = True
                break
            it['cid'] = cid
            items.append(it)
        if pages >= 5 and not GD_NAME.search(cm.get('title', '')):
            strong = sum(1 for i in items if GD_NAME.search(i['t']) or DISTINCT.search(i['t']))
            if not any(loose_gd(i['t']) for i in items) or (pages >= 10 and strong < 0.03 * len(items)):
                gave_up = True   # 150 videos and none looks like GD, or 300+ and GD is under 3%: search covers the rest
                break
        tok = cont_token(j)
        if stop or not tok:
            break
        j = net.post('browse', {'context': net.ctx(), 'continuation': tok})
    keep = [i for i in items if i['age'] < 0 or i['age'] >= 9]
    return {'cid': cid, 'st': 'OK', 'title': cm.get('title', ''), 'av': av, 'oldest': oldest,
            'pages': pages, 'gave_up': gave_up, 'items': keep}


def is_gd_channel(rec):
    """A crawled channel whose pre-2017 uploads are clearly Geometry Dash (used to look for more channels)."""
    if rec.get('st') != 'OK':
        return False
    items = rec['items']
    n = sum(1 for i in items if GD_NAME.search(i['t']))
    return bool(GD_NAME.search(rec.get('title', ''))) and n >= 1 or n >= 3 or (n >= 1 and n / max(1, len(items)) >= 0.3)


def stage_channels(net, workers, min_strong):
    st = Store('channels')
    have = {r['cid'] for r in st.load()}
    strong = collections.Counter()
    named = set()
    for r in Store('details').load():
        if r.get('st') != 'OK' or not r.get('cid'):
            continue
        pub = to_pacific(r['pub'])
        if GD_NAME.search(r.get('ch', '')):
            named.add(r['cid'])
        if pub and pub[:10] < CAP and r['views'] >= MIN_VIEWS and GD_NAME.search(r['t']):
            strong[r['cid']] += 1
    found = set()
    for r in Store('found').load():
        found.update(r['cids'])
    pick = {c for c, n in strong.items() if n >= min_strong} | named | set(legacy()[1]) | found
    tasks = sorted(c for c in pick if c and c.startswith('UC') and c not in have)
    log(f'channels: {len(pick)} channels to cover, {len(tasks)} still to list')
    run_pool(tasks, lambda cid: st.add(crawl_channel(net, cid)), workers, 'channels')
    return len(tasks)


# ---------------------------------------------------------------- stage: discover (more channels, without search)
def related_items(net, vid):
    j = net.post('next', {'context': net.ctx(), 'videoId': vid})
    sec = (j or {}).get('contents', {}).get('twoColumnWatchNextResults', {}).get('secondaryResults', {})
    return list(items_in(sec).values())


def stage_discover(net, workers, per_channel):
    """For every Geometry Dash channel found so far: read its featured-channels list, and the related videos of
    its most-viewed old GD videos. Channels of old GD videos found that way are queued for `channels`."""
    found = Store('found')
    seen = {r['from'] for r in found.load()}
    gd = [r for r in Store('channels').load() if is_gd_channel(r)]
    tasks = []
    for r in gd:
        if 'f:' + r['cid'] not in seen:
            tasks.append(('f', r['cid']))
        top = sorted((i for i in r['items'] if GD_NAME.search(i['t'])), key=lambda i: -i['views'])[:per_channel]
        tasks += [('r', i['id']) for i in top if 'r:' + i['id'] not in seen]
    log(f'discover: {len(gd)} Geometry Dash channels; {len(tasks)} featured lists and related-video lists to read')

    def one(task):
        kind, key = task
        if kind == 'f':
            j = net.post('browse', {'context': net.ctx(), 'browseId': key, 'params': 'EghjaGFubmVscw%3D%3D'})
            cids = set(x.get('channelId') for x in walk(j or {}, 'gridChannelRenderer'))
            cids |= set(x.get('channelId') for x in walk(j or {}, 'channelRenderer'))
            cids |= {x.get('contentId') for x in walk(j or {}, 'lockupViewModel') if 'CHANNEL' in str(x.get('contentType', ''))}
            found.add({'from': 'f:' + key, 'cids': sorted(c for c in cids if c and c != key), 'items': []})
        else:
            its = [i for i in related_items(net, key) if (i['age'] < 0 or i['age'] >= 9) and GD_NAME.search(i['t'])]
            found.add({'from': 'r:' + key, 'cids': sorted({i['cid'] for i in its if i['cid']}), 'items': its})

    run_pool(tasks, one, workers, 'discover')
    return len(tasks)


# ---------------------------------------------------------------- stage: avatars
def stage_avatars(net, workers):
    st = Store('chmeta')
    have = {r['cid'] for r in st.load()}
    av = known_avatars()
    accepted, _ = accept_all()
    need = sorted({r['cid'] for r in accepted.values()} - set(av) - have)
    log(f'avatars: {len(need)} channels still without a picture')

    if net.key:
        def batch(cids):
            j = api_call(net, 'channels', {'part': 'snippet', 'id': ','.join(cids), 'maxResults': 50})
            got = {it['id']: it.get('snippet', {}) for it in j.get('items', [])}
            for cid in cids:
                sn = got.get(cid, {})
                th = sn.get('thumbnails') or {}
                url = next((th[k]['url'] for k in ('high', 'medium', 'default') if k in th), '')
                st.add({'cid': cid, 'title': sn.get('title', ''), 'av': norm_av(url), 'src': 'api'})
        run_batches(need, 50, batch, workers, 'avatars')
        return

    def one(cid):
        j = net.post('browse', {'context': net.ctx(), 'browseId': cid})
        cm = (j or {}).get('metadata', {}).get('channelMetadataRenderer', {})
        st.add({'cid': cid, 'title': cm.get('title', ''),
                'av': norm_av(((cm.get('avatar') or {}).get('thumbnails') or [{}])[0].get('url', ''))})

    run_pool(need, one, workers, 'avatars')


def known_avatars():
    av = {}
    for r in Store('search').load():
        for it in r['items']:
            if it.get('cid') and it.get('av'):
                av.setdefault(it['cid'], it['av'])
    for r in Store('channels').load() + Store('chmeta').load():
        if r.get('av'):
            av[r['cid']] = r['av']
    return av


# ---------------------------------------------------------------- deciding and labelling
def accept_all():
    """Returns ({id: row}, {id: reason}) for every video that belongs in the archive."""
    old, _ = legacy()
    det = {r['id']: r for r in Store('details').load() if r.get('st') == 'OK'}
    rows = {}
    for vid, r in det.items():
        pub = to_pacific(r['pub'])
        if not pub or pub[:10] >= CAP or r['len'] <= 0:
            continue
        rows[vid] = dict(r, pub=pub)
    # Channels that are mostly Geometry Dash. Measured on the channel's full list of old uploads where it was
    # listed (the looked-up videos alone are mostly GD by construction, so they would flatter any channel).
    listed = {}
    for c in Store('channels').load():
        if c.get('st') == 'OK' and c.get('items'):
            n = len(c['items'])
            s = sum(1 for i in c['items'] if GD_NAME.search(i['t']))
            listed[c['cid']] = (s, n, bool(GD_NAME.search(c.get('title', ''))))
    per = collections.defaultdict(lambda: [0, 0])
    for r in rows.values():
        per[r['cid']][1] += 1
        if GD_NAME.search(r['t']) or GD_NAME.search(r['ch']):
            per[r['cid']][0] += 1
    focus = set()
    for c, (s, n) in per.items():
        if c in listed:
            ls, ln, named = listed[c]
            if named or (ls >= 3 and ls / ln >= 0.35):
                focus.add(c)
        elif s >= 3 and s / n >= 0.5:
            focus.add(c)
    # For channels named after the game: how many of their videos show it is Geometry Dash by themselves.
    own_share = collections.defaultdict(lambda: [0, 0])
    for r in rows.values():
        if GD_NAME.search(r['ch']):
            own_share[r['cid']][0] += own_evidence(r)
            own_share[r['cid']][1] += 1
    out, why = {}, {}
    for vid, r in rows.items():
        t = r['t']
        tags = ' '.join(r.get('kw') or [])
        reason = None
        if r['cid'] == ROBTOP:
            reason = None if OTHER_GAMES.search(t) else 'robtop'   # not his other games (Boomlings, ...)
        elif GD_NAME.search(t):
            reason = 'title'
        elif GD_NAME.search(r['ch']):
            # The channel's name alone is not enough: some "Geometry Dash ..." channels also post other games,
            # music rips or family videos. A video with nothing of its own about the game needs a channel that is
            # mostly GD, and no tags about something else.
            o, n = own_share[r['cid']]
            if DISTINCT.search(t) or GENERIC.search(t):
                reason = 'channel'
            elif OTHER_GAMES.search(t) or OTHER_GAMES.search(tags) or AUTO_TITLE.search(t):
                reason = None
            elif own_evidence(r) or (n >= 2 and o / n >= 0.5 and not topical_tags(r)):
                reason = 'channel'
        elif OTHER_GAMES.search(t) or r['pub'][:10] < GD_OUT:
            reason = None   # about another game, or uploaded before Geometry Dash existed (e.g. a song later used in it)
        elif NOT_GD.search(r.get('d', '')):
            reason = None   # "my first non-geometry dash video"
        elif GD_NAME.search(tags) or r.get('dgd'):
            d150 = r.get('d', '')[:150]
            if GD_NAME.search(d150) and not OTHER_GAMES.search(d150):
                reason = 'desc'
            elif DISTINCT.search(t):
                reason = 'tags+name'
            elif GENERIC.search(t):
                reason = 'tags+term'
        elif r['cid'] in focus and DISTINCT.search(t) and not OTHER_GAMES.search(tags):
            reason = 'channel+name'
        # Before the game came out: only RobTop's own previews, and "Geometry Dash" titles from its launch month
        # (not songs uploaded before the game used them, or a channel's old videos from before it renamed itself).
        if r['pub'][:10] < GD_OUT and not (reason == 'robtop' or (reason == 'title' and r['pub'][:10] >= '2013-08-01')):
            reason = None
        if reason not in (None, 'title', 'robtop') and song_before_level(r):
            reason = None
        if vid in old:
            reason = reason or 'legacy'
        elif r['views'] < MIN_VIEWS:
            reason = None
        if reason:
            out[vid] = r
            why[vid] = reason
    for vid, r in old.items():       # original list: keep even if YouTube did not answer this time
        if vid not in out and r['pub'][:10] < CAP:
            out[vid] = dict(r, kw=[], d='')
            why[vid] = 'legacy'
    return out, why


def categorize(t, cid):
    s = t.lower()
    if cid == ROBTOP:
        return 'official'
    if re.search(r'tutorial|how to|\bguide\b|\btop\s?\d+|\bvs\.?\b|comparison|speed ?run|\bsecrets?\b|\btips\b'
                 r'|\btricks?\b|ranking|tier list|\blist\b|explained|\bfacts\b|theory\b(?! of everything)', s):
        return 'guides'
    if re.search(r'animat|reaction|\breacts?\b|\brage\b|funny|\bmusic\b|\bsong\b|remix|glitch|parody|\bmemes?\b'
                 r'|troll|fan ?made|piano|\bcover\b|\bsfm\b|lyrics?|\bskit\b|comedy|\bprank|\bbloopers?\b', s):
        return 'community'
    if (OFFICIAL_RE.search(t) and re.search(r'100\s?%|coins?|level \d+|complete|all levels|official', s)) \
            or re.search(r'\ball (?:main |official )?levels\b|\bmain levels?\b|\bofficial levels?\b', s) \
            or (re.search(r'\b(?:lvl|level)\s?(?:[1-9]|1\d|2[01])\b(?!\s*(?:\d|%))', s) and not re.search(r'\bif\b|\bwas\b|request', s)):
        return 'levels'
    if re.search(r'\bdemons?\b|verif|extreme|insane|\bxl\b|\bnerf|\bbuff|impossible|hardest', s) or DEMON_NAMES_RE.search(t):
        return 'demons'
    if re.search(r'collab|layout|preview|showcase|\bmy (?:new )?level|\bby\s+\w|creator|\bdeco|\bnew level|\bremake'
                 r'|\brated\b|\bfeatured\b|\bid\s*[:#]?\s*\d{5,}', s):
        return 'creators'
    if OFFICIAL_RE.search(t):
        return 'levels'
    return 'more'


QUOTED = [r'"([^"]{2,40})"', r'“([^”]{2,40})”', r'«([^»]{2,40})»', r"''([^']{2,40})''", r'„([^“”]{2,40})[“”]',
          r'「([^」]{2,40})」', r"(?<![\w'])'([^']{2,40})'(?![\w'])"]
LABEL_STRIP = ' -–—|:~!.,"\'“”«»„¡¿*#()[]{}'


def make_label(t):
    for p in QUOTED:
        m = re.search(p, t)
        if m and not GD_NAME.search(m.group(1)) and re.search(r'\w', m.group(1)):
            return trim(m.group(1))
    for name in LEVEL_NAMES:
        if len(name) > 6 and re.search(_words([name]), t, re.I):
            return name.replace("'?", "'")
    s = re.sub(r'[\[(\{][^\])\}]*[\])\}]', ' ', t)
    s = re.sub(r'#\S+', ' ', s)
    s = re.sub(r'\b100\s?%|\ball coins\b|\b\d coins\b', ' ', s, flags=re.I)
    segs = []
    for seg in re.split(r'\s[-–—|:~]+\s|\|', s):
        clean = GD_NAME.sub(' ', seg)
        clean = re.sub(r'(["\'“”«»])\s*\1|“\s*”|«\s*»', ' ', clean)     # quotes left empty by removing the game name
        clean = re.sub(r'\s+', ' ', clean).strip(LABEL_STRIP)
        if len(re.findall(r'\w', clean)) >= 2:
            segs.append((clean, bool(GD_NAME.search(seg))))
    # "Geometry Dash Animation - Dual Portal": the part after a short "game name + word" segment
    if len(segs) > 1 and segs[0][1] and len(segs[0][0].split()) <= 2:
        return trim(segs[1][0])
    return trim(segs[0][0]) if segs else 'Geometry Dash'


def trim(s, n=28):
    s = re.sub(r'\s+', ' ', s).strip(LABEL_STRIP)
    if len(s) > n:
        cut = s[:n].rsplit(' ', 1)[0]
        s = cut if len(cut) >= 8 else s[:n]
    for _ in range(3):   # no dangling "by", "&", "and", "ft." at the end
        s2 = re.sub(r'\s+(?:by|and|&|ft\.?|feat\.?|the|of|in|vs\.?|x|-|–|\+)$', '', s, flags=re.I).strip(LABEL_STRIP)
        if s2 == s:
            break
        s = s2
    return s or 'Geometry Dash'


# ---------------------------------------------------------------- stage: build
def stage_build():
    rows, why = accept_all()
    old, old_ch = legacy()
    av = known_avatars()
    names = {}
    for r in sorted(rows.values(), key=lambda r: r['pub']):
        if r.get('ch'):
            names[r['cid']] = r['ch']
    for cid, c in old_ch.items():
        names.setdefault(cid, c[1])
    for r in Store('channels').load() + Store('chmeta').load():
        if r.get('title') and r['cid'] in names and not names[r['cid']]:
            names[r['cid']] = r['title']
    order = sorted(rows.values(), key=lambda r: (-r['views'], r['id']))
    cidx, chans, v = {}, [], []
    for r in order:
        if r['cid'] not in cidx:
            cidx[r['cid']] = len(chans)
            chans.append([r['cid'], names.get(r['cid']) or r['cid'], av.get(r['cid'], '')])
        o = old.get(r['id'])
        cat = o['cat'] if o else categorize(r['t'], r['cid'])
        lab = o['lab'] if o else make_label(r['t'])
        v.append([r['id'], r['t'], cidx[r['cid']], int(r['len']), int(r['views']), r['pub'], cat, lab])
    out = {'c': chans, 'v': v}
    with open(DATA, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(CACHE, 'reasons.json'), 'w', encoding='utf-8') as f:
        json.dump(why, f, ensure_ascii=False, indent=0)
    tiers = collections.Counter(why[r[0]] for r in v)
    log(f'build: wrote {len(v)} videos from {len(chans)} channels '
        f'({os.path.getsize(DATA) / 1e6:.1f} MB); {sum(1 for c in chans if c[2])} channels have a picture')
    log('  reasons: ' + ', '.join(f'{k} {n}' for k, n in tiers.most_common()))


# ---------------------------------------------------------------- stage: audit
def stage_audit(net, sample):
    with open(DATA, encoding='utf-8') as f:
        d = json.load(f)
    why = {}
    p = os.path.join(CACHE, 'reasons.json')
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            why = json.load(f)
    bad = []
    ids = set()
    for r in d['v']:
        vid, t, ci, ln, views, pub, cat, lab = r
        if vid in ids:
            bad.append(f'duplicate id {vid}')
        ids.add(vid)
        if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d-0[78]:00', pub):
            bad.append(f'{vid}: odd date {pub}')
        elif pub[:10] >= CAP:
            bad.append(f'{vid}: uploaded {pub}, on or after the cutoff')
        elif to_pacific(pub) != pub:
            bad.append(f'{vid}: offset does not match US Pacific daylight rules: {pub}')
        if not (0 <= ci < len(d['c'])):
            bad.append(f'{vid}: bad channel index')
        if why.get(vid) != 'legacy' and views < MIN_VIEWS:
            bad.append(f'{vid}: only {views} views')
        if ln <= 0:
            bad.append(f'{vid}: length {ln}')
        if cat not in CATS:
            bad.append(f'{vid}: category {cat}')
        if not why.get(vid):
            bad.append(f'{vid}: no recorded reason it is Geometry Dash')
    for c in d['c']:
        if c[2] and not re.match(r'https://yt3\.(?:ggpht|googleusercontent)\.com/', c[2]):
            bad.append(f'channel {c[0]}: odd picture URL')
    era = lambda pub: next((e for e, s in reversed(ERAS) if pub[:10] >= s), 'pre')
    log(f'audit: {len(d["v"])} videos, {len(d["c"])} channels, {len(bad)} problems')
    log('  per update: ' + ', '.join(f'{k} {n}' for k, n in sorted(collections.Counter(era(r[5]) for r in d['v']).items())))
    log('  per year: ' + ', '.join(f'{k} {n}' for k, n in sorted(collections.Counter(r[5][:4] for r in d['v']).items())))
    log('  per shelf: ' + ', '.join(f'{k} {n}' for k, n in collections.Counter(r[6] for r in d['v']).most_common()))
    log('  per reason: ' + ', '.join(f'{k} {n}' for k, n in collections.Counter(why.get(r[0], '?') for r in d['v']).most_common()))
    rnd = random.Random(16)
    weak = [r for r in d['v'] if why.get(r[0]) in ('tags+name', 'tags+term', 'desc', 'channel+name', 'legacy')
            and not GD_NAME.search(r[1])]
    print('\n--- sample of videos without "Geometry Dash" in the title (check these are really GD) ---')
    for r in rnd.sample(weak, min(sample, len(weak))):
        print(f'  [{why.get(r[0])}] {r[1]}  —  {d["c"][r[2]][1]}  ({r[5][:10]}, https://youtu.be/{r[0]})')
    print('\n--- boundary check: newest videos and first/last day of each update ---')
    newest = sorted(d['v'], key=lambda r: r[5], reverse=True)[:5]
    for r in newest:
        print(f'  newest  {r[5]}  {r[1][:70]}')
    for e, s in ERAS:
        day0 = s
        prev = (dt.date.fromisoformat(s) - dt.timedelta(days=1)).isoformat()
        a = [r for r in d['v'] if r[5][:10] == prev][:1]
        b = [r for r in d['v'] if r[5][:10] == day0][:1]
        for r in a:
            print(f'  {era(r[5]):>4} (day before {e})  {r[5]}  {r[1][:60]}')
        for r in b:
            print(f'  {era(r[5]):>4} (first day)     {r[5]}  {r[1][:60]}')
    if net and sample:
        print('\n--- re-reading 30 random videos from YouTube ---')
        changed = 0
        picks = rnd.sample(d['v'], min(30, len(d['v'])))
        if net.key:
            fresh = {g['id']: g for g in api_videos(net, [r[0] for r in picks])}
        for r in picks:
            got = fresh[r[0]] if net.key else fetch_player(net, r[0])
            if got.get('st') == 'OK' and to_pacific(got['pub']) != r[5]:
                changed += 1
                bad.append(f'{r[0]}: date now reads {got["pub"]}, data.json has {r[5]}')
        print(f'  {changed} of 30 differ')
    if bad:
        print('\nPROBLEMS:')
        for b in bad[:200]:
            print('  ' + b)
        return 1
    print('\naudit passed')
    return 0


# ---------------------------------------------------------------- stage: extras (extra/subs.json, extra/d/00..ff.json)
def shard_of(vid):
    """'00'..'ff': the low byte of FNV-1a over the code points, the same as hs() in index.html."""
    h = 2166136261
    for c in vid:
        h = ((h ^ ord(c)) * 16777619) & 0xffffffff
    return f'{h & 255:02x}'


def scrub(e, key):
    """An error as text that is safe to print: request errors can quote the URL, which carries the key."""
    s = str(e)
    if key:
        s = s.replace(key, '***')
    return re.sub(r'key=[^&\s\'")]+', 'key=***', s)


def clean_text(s):
    """Text that can always be written as UTF-8 (a lone surrogate becomes U+FFFD)."""
    return (s or '').encode('utf-16', 'surrogatepass').decode('utf-16', 'replace')


def count_of(v):
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return None


def video_extras(net, ids):
    """One videos.list call (1 quota unit) for up to 50 ids."""
    j = api_call(net, 'videos', {'part': 'snippet,statistics', 'id': ','.join(ids), 'maxResults': 50})
    got = {}
    for it in j.get('items', []):
        stt = it.get('statistics', {})
        got[it['id']] = {'id': it['id'], 'likes': count_of(stt.get('likeCount')),
                         'comments': count_of(stt.get('commentCount')),
                         'desc': clean_text(it.get('snippet', {}).get('description'))}
    return [got.get(v) or {'id': v, 'gone': True} for v in ids]


def channel_extras(net, cids):
    """One channels.list call (1 quota unit) for up to 50 channel ids."""
    j = api_call(net, 'channels', {'part': 'statistics', 'id': ','.join(cids), 'maxResults': 50})
    got = {it['id']: it.get('statistics', {}) for it in j.get('items', [])}
    out = []
    for cid in cids:
        stt = got.get(cid, {})
        hidden = stt.get('hiddenSubscriberCount') is not False
        out.append({'cid': cid, 'subs': None if hidden else count_of(stt.get('subscriberCount'))})
    return out


def drop_partial_line(path):
    """Cut off a last line left half-written by a crash, so the next record doesn't get glued onto it."""
    if not os.path.exists(path):
        return
    with open(path, 'rb+') as f:
        data = f.read()
        if data and not data.endswith(b'\n'):
            f.truncate(data.rfind(b'\n') + 1)


def fetch_extras(net, name, field, ids, fn, workers, refresh):
    """Fetch the ids not yet in the cache (all of them with `refresh`). Returns ({id: record}, ids still not fetched)."""
    st = Store(name)
    drop_partial_line(st.path)
    have = set() if refresh else {r[field] for r in st.load()}
    todo = [i for i in ids if i not in have]
    log(f'{name}: {len(ids)} ids, {len(todo)} to fetch, about {(len(todo) + 49) // 50} quota units')
    fetched = set()
    failures = [0]   # in a row
    lock = threading.Lock()

    def batch(part):
        if failures[0] >= 5:
            return
        try:
            for rec in fn(net, part):
                st.add(rec)
                fetched.add(rec[field])
            failures[0] = 0
        except QuotaOut as e:
            raise QuotaOut(scrub(e, net.key)) from None
        except Exception as e:  # noqa: BLE001 - report it without the key; the ids are fetched on the next run
            with lock:
                failures[0] += 1
                log(f'  {name}: a call for {len(part)} ids failed: {type(e).__name__}: {scrub(e, net.key)[:300]}')
                if failures[0] == 5:
                    log(f'  {name}: 5 failures in a row; not trying the rest')

    run_batches(todo, 50, batch, workers, name)
    return {r[field]: r for r in st.load()}, [i for i in todo if i not in fetched]


def retry(fn, *args, tries=8, wait=0.25):
    """Windows refuses to rename or delete a folder while something still has a file in it open: try a few times."""
    for n in range(tries):
        try:
            return fn(*args)
        except OSError:
            if n == tries - 1:
                raise
            time.sleep(wait * (n + 1))


def write_extras(root, subs, shards):
    os.makedirs(os.path.join(root, 'd'))
    files = [('subs.json', subs)] + [(os.path.join('d', s + '.json'), v) for s, v in shards.items()]
    for name, obj in files:
        with open(os.path.join(root, name), 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def audit_extras(root, vids, cids, key):
    """Re-read the folder from disk. Returns a list of problems (empty when it is good)."""
    bad = []
    want_files = {'subs.json'} | {f'd/{i:02x}.json' for i in range(256)}
    have_files = {os.path.relpath(os.path.join(p, n), root).replace(os.sep, '/')
                  for p, _, names in os.walk(root) for n in names}
    bad += [f'missing file {n}' for n in sorted(want_files - have_files)]
    bad += [f'unexpected file {n}' for n in sorted(have_files - want_files)]

    def unique(pairs):
        d = dict(pairs)
        if len(d) != len(pairs):
            raise ValueError('a key appears twice')
        return d

    def count_ok(x):
        return x is None or (type(x) is int and x >= 0)

    seen = collections.Counter()
    for name in sorted(have_files):
        with open(os.path.join(root, name), 'rb') as f:
            raw = f.read()
        if key and key.encode('utf-8') in raw:
            bad.append(f'{name}: contains the API key')
        if name not in want_files:
            continue
        try:
            obj = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
            if not isinstance(obj, dict):
                raise ValueError('not an object')
        except ValueError as e:
            bad.append(f'{name}: {e}')
            continue
        if name == 'subs.json':
            if set(obj) != set(cids):
                bad.append(f'subs.json: {len(set(cids) - set(obj))} channels missing, {len(set(obj) - set(cids))} extra')
            bad += [f'subs.json: odd count for {c}' for c, n in obj.items() if not count_ok(n)]
            continue
        for vid, row in obj.items():
            seen[vid] += 1
            if name != f'd/{shard_of(vid)}.json':
                bad.append(f'{vid}: in the wrong shard {name}')
            if not (isinstance(row, list) and len(row) == 3 and count_ok(row[0]) and count_ok(row[1])
                    and isinstance(row[2], str)):
                bad.append(f'{vid}: odd row')
    wrong = [v for v in vids if seen[v] != 1]
    if wrong:
        bad.append(f'{len(wrong)} videos not present exactly once, e.g. {wrong[:3]}')
    if set(seen) - set(vids):
        bad.append(f'{len(set(seen) - set(vids))} videos that are not in data.json')
    return bad


def swap_extras(new, live, old):
    """extra -> extra.old, extra.new -> extra, delete extra.old. A failed swap puts the old folder back."""
    had = os.path.isdir(live)
    if had:
        retry(os.rename, live, old)
    try:
        retry(os.rename, new, live)
    except BaseException:
        if had:
            retry(os.rename, old, live)
        raise
    if had:
        try:
            retry(shutil.rmtree, old)
        except OSError as e:
            log(f'extras: the new extra/ is in place, but extra.old/ could not be deleted: {e}')


def stage_extras(net, workers, refresh=False):
    """Returns 0 when extra/ was replaced, 1 when it was left as it was."""
    if not net.key:
        log('extras: needs a YouTube Data API key. Set YT_API_KEY, or pass --key once (and leave out --no-api).')
        return 1
    logging.getLogger('urllib3').setLevel(logging.CRITICAL)   # its warnings quote the request URL, key included
    try:
        return _extras(net, workers, refresh)
    except Exception as e:  # noqa: BLE001 - no traceback: it could show the request URL
        log(f'extras: failed: {type(e).__name__}: {scrub(e, net.key)}')
        return 1


def _extras(net, workers, refresh):
    with open(DATA, encoding='utf-8') as f:
        d = json.load(f)
    vids = [r[0] for r in d['v']]
    cids = [c[0] for c in d['c']]
    vrec, vleft = fetch_extras(net, 'extras_videos', 'id', vids, video_extras, workers, refresh)
    crec, cleft = [{}, cids] if vleft else fetch_extras(net, 'extras_channels', 'cid', cids, channel_extras,
                                                        workers, refresh)
    if vleft or cleft:
        chans = 'channels not started' if vleft else f'{len(cleft)} of {len(cids)} channels not fetched'
        log(f'extras: incomplete: {len(vleft)} of {len(vids)} videos not fetched, {chans}.')
        log('extras: extra/ was left as it was. What was fetched is kept in tools/cache; run the same command again'
            + (' without --refresh to fetch only what is missing from the cache.' if refresh else '.'))
        return 1

    cached = {r['id']: r['d'] for r in Store('details').load() if r.get('d')}
    subs = {c: crec[c]['subs'] for c in cids}
    shards = {f'{i:02x}': {} for i in range(256)}
    gone = 0
    for vid in vids:
        r = vrec[vid]
        if r.get('gone'):
            gone += 1
            row = [None, None, clean_text(cached.get(vid))]
        else:
            row = [r['likes'], r['comments'], r['desc']]
        shards[shard_of(vid)][vid] = row

    live = os.path.join(ROOT, 'extra')
    new, old = live + '.new', live + '.old'
    if os.path.isdir(old):
        if os.path.isdir(live):
            retry(shutil.rmtree, old)
        else:   # a swap was cut short: the old folder is still the good one
            retry(os.rename, old, live)
    if os.path.isdir(new):
        retry(shutil.rmtree, new)
    write_extras(new, subs, shards)
    bad = audit_extras(new, vids, cids, net.key)
    if bad:
        log(f'extras: audit FAILED, extra/ was left as it was ({len(bad)} problems):')
        for b in bad[:20]:
            log('  ' + scrub(b, net.key))
        return 1
    swap_extras(new, live, old)

    rows = [row for s in shards.values() for row in s.values()]
    sizes = {f'd/{s}.json': os.path.getsize(os.path.join(live, 'd', s + '.json')) for s in shards}
    total = sum(sizes.values()) + os.path.getsize(os.path.join(live, 'subs.json'))
    big = max(sizes, key=sizes.get)
    log(f'extras: wrote extra/ (audit passed): {len(vids)} videos in 256 files, {len(cids)} channels')
    log(f'  null likes {sum(r[0] is None for r in rows)}, null comment counts {sum(r[1] is None for r in rows)}, '
        f'empty descriptions {sum(not r[2] for r in rows)}, null subscriber counts {sum(n is None for n in subs.values())}')
    log(f'  videos YouTube no longer returns: {gone}')
    log(f'  total {total / 1e6:.1f} MB; largest shard {big} {sizes[big] / 1e3:.0f} KB')
    return 0


# ---------------------------------------------------------------- safe save, and `finish`
SAVE_LOCK = threading.Lock()


def safe_save(net):
    """Look up new finds (API), fetch missing pictures, then rebuild data.json -- but only replace it when the audit of
    the new file passes. The new file is written next to it and swapped in with one rename, so a crash or power cut
    at any moment leaves either the old or the new data.json, never a half-written one."""
    global DATA
    import contextlib
    import io
    with SAVE_LOCK:
        if net.key:
            stage_details(net, 2)
            stage_avatars(net, 2)
        real, tmp = DATA, DATA + '.new'
        DATA = tmp
        try:
            stage_build()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = stage_audit(None, 0)
        finally:
            DATA = real
        if rc == 0:
            os.replace(tmp, real)
            log('save: data.json updated (audit passed)')
        else:
            log('save: audit FAILED, data.json left as it was:\n' + out.getvalue()[-3000:])
        return rc == 0


def search_blocked(net):
    """One small search request: is YouTube still blocking searches from this address?"""
    try:
        net.post('search', {'context': net.ctx(), 'query': 'geometry dash after:2015-03-03 before:2015-03-04'}, tries=2)
        return False
    except (Blocked, RuntimeError):   # blocked, or the network is down: try again later
        return True


def stage_finish(net, search_rate, save_every=1200, rest=3600, max_rest=3 * 3600):
    """Run until done, unattended: search (waiting out blocks), saving data.json every `save_every` seconds;
    then a last grow round, pictures, and a final save. Safe to stop and rerun at any time.
    While YouTube blocks searching it stays quiet: one test request, then a rest of `rest` seconds that doubles
    after every failed try (up to `max_rest`). A block that lets a single request through is not treated as over:
    the search stops at its first refusal instead of retrying every ten minutes."""
    stop = threading.Event()

    def saver():
        while not stop.wait(save_every):
            try:
                safe_save(net)
            except Exception as e:  # noqa: BLE001 - a failed save must not end the run
                log(f'save failed: {e}')

    th = threading.Thread(target=saver, daemon=True)
    th.start()
    wait = rest
    try:
        while True:
            left = len(search_todo())
            if not left:
                break
            snet = Net(search_rate, jitter=True)
            snet.version = net.version
            if not search_blocked(snet):
                log(f'finish: search open; running {left} queries')
                stage_search(snet, 1, False, 30, max_blocks=0)
                now = len(search_todo())
                if not now:
                    break
                if now < left - 20:       # real progress before the next refusal: try again soon
                    wait = rest
                    log(f'finish: search stopped after {left - now} queries; {now} left; next try in {wait // 60} min')
                    time.sleep(wait)
                    continue
            log(f'finish: search still blocked; {left} queries left; next try in {wait // 60} min')
            time.sleep(wait)
            wait = min(max_rest, wait * 2)
        log('finish: search complete')
    finally:
        stop.set()
    safe_save(net)
    for rnd in range(1, 3):
        log(f'finish: last grow round {rnd}')
        n = stage_channels(net, 2, 2)
        stage_details(net, 2)
        n += stage_discover(net, 2, 1)
        if not n:
            break
    stage_channels(net, 2, 2)
    ok = safe_save(net)
    log('finish: all done' + ('' if ok else ' (but the last audit failed; see above)'))


# ---------------------------------------------------------------- main
def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage', choices=['search', 'details', 'channels', 'discover', 'grow', 'avatars', 'build', 'audit', 'all',
                                      'save', 'finish', 'extras'])
    ap.add_argument('--refresh', action='store_true', help='extras: fetch every video and channel again')
    ap.add_argument('--extended', action='store_true', help='search: also run extra queries on busy days')
    ap.add_argument('--busy', type=int, default=30, help='search: unique videos from base queries that make a day busy')
    ap.add_argument('--search-rate', type=float, default=0.8, help='search: requests per second (YouTube blocks fast searching)')
    ap.add_argument('--min-strong', type=int, default=2, help='channels: GD-titled videos needed to list a channel')
    ap.add_argument('--related', type=int, default=1, help='discover: related-video lists read per GD channel')
    ap.add_argument('--rounds', type=int, default=4, help='grow: channels -> details -> discover rounds at most')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--rate', type=float, default=4.0, help='requests per second for everything but search')
    ap.add_argument('--sample', type=int, default=80, help='audit: titles to print for a manual check')
    ap.add_argument('--key', help='YouTube Data API v3 key; saved to tools/cache/api_key.txt (git-ignored) for later runs')
    ap.add_argument('--no-api', action='store_true', help='ignore a saved API key')
    a = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    if a.key:
        with open(os.path.join(CACHE, 'api_key.txt'), 'w', encoding='utf-8') as f:
            f.write(a.key.strip())
    net = Net(a.rate)
    net.key = '' if a.no_api else api_key()
    if a.stage == 'extras':   # Data API only: nothing below (youtube.com, innertube) is needed
        sys.exit(stage_extras(net, a.workers, a.refresh))
    if net.key:
        log('using the YouTube Data API for video details and channel pictures')
    if a.stage not in ('build',) and not (a.stage == 'audit' and not a.sample):
        net.init_version()
    if a.stage in ('search', 'all'):
        snet = Net(a.search_rate, jitter=True)
        snet.version = net.version
        stage_search(snet, 1, a.extended or a.stage == 'all', a.busy)
        net.stats.update(snet.stats)
    if a.stage == 'details':
        stage_details(net, a.workers)
    if a.stage == 'channels':
        stage_channels(net, a.workers, a.min_strong)
    if a.stage == 'discover':
        stage_discover(net, a.workers, a.related)
    if a.stage in ('grow', 'all'):
        stage_details(net, a.workers)
        for rnd in range(1, a.rounds + 1):
            log(f'grow: round {rnd}')
            new_ch = stage_channels(net, a.workers, a.min_strong)
            stage_details(net, a.workers)
            new_lists = stage_discover(net, a.workers, a.related)
            if not new_ch and not new_lists:
                break
        stage_channels(net, a.workers, a.min_strong)
        stage_details(net, a.workers)
    if a.stage in ('avatars', 'all'):
        stage_avatars(net, a.workers)
    if a.stage in ('build', 'all'):
        stage_build()
    if a.stage == 'save':
        sys.exit(0 if safe_save(net) else 1)
    if a.stage == 'finish':
        stage_finish(net, min(a.search_rate, 0.6))
    if a.stage in ('audit', 'all'):
        sys.exit(stage_audit(net, a.sample))
    log(f'done; {net.stats["req"]} requests, {net.stats["throttle"]} pauses')


if __name__ == '__main__':
    main()
