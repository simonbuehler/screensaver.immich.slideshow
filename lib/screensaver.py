# *  This Program is free software; you can redistribute it and/or modify
# *  it under the terms of the GNU General Public License as published by
# *  the Free Software Foundation; either version 2, or (at your option)
# *  any later version.
# *
# *  This Program is distributed in the hope that it will be useful,
# *  but WITHOUT ANY WARRANTY; without even the implied warranty of
# *  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# *  GNU General Public License for more details.
# *
# *  You should have received a copy of the GNU General Public License
# *  along with Kodi; see the file COPYING.  If not, write to
# *  the Free Software Foundation, 675 Mass Ave, Cambridge, MA 02139, USA.
# *  http://www.gnu.org/copyleft/gpl.html

## Screensaver that displays a slideshow of pictures grouped by the date the pictures were created.

#  This Program uses the immich api to retrieve images from immich.
#  Pictures are selected from immich that were all taken on the same date.
#  A group of pictures from that date are displayed.
#  Another date is chosen, and another group of pictures are displayed, etc.

### Additional features:

#     1. Some information from each picture can be displayed by the screensaver.
#        - Image tags if they occur in the immich database or in the image file itself
#          - Album Name
#          - Headline
#          - Caption
#          - Sublocation, City, State/Province, Country
#        - The image date and time
#     2. The current time can be displayed on each slide.
#     3. If pictures are taken in "burst mode" with a camera, then you may have
#        dozens of pictures, with multiple occuring in the same second, that look
#        almost identical. This makes for a very boring slideshow if each slide is
#        shown for a few seconds. When there are many pictures taken very close
#        together in time, you can selkect to have the slideshow speed up so that
#        there is much less time between "burst mode" images.
#     4. If music is playing when the slideshow is running, information about the
#        currently playing music can be displayed.
#     5. Slides can be displayed dimmed.
#     6. For panoramic slides, there is the option to pan across the slide from end
#        to end, rather than showing the entire slide.
#     7. There is the option to turn on "Ken Burns" mode for slides
#     8. There is the option to only display images that are marked as a favorite in
#        immich (by the user that the API key belongs to). If no images are marked
#        as favorites, the option is ignored.
#     9. There is the option to only show slides from selected albums.
#    10. There is the option to use preview for image types that are not compatible 
#        with Kodi. This uses Immich's previews (jpegs) to display the images.
#    11. There is the option to randomly choose from a list of unique picture dates,
#        rather than choosing a random picture to get a date for the image group.
#        This allows each date to be chosen with the same probability, rather than
#        dates with more pictures being chosen more frequently. Requires you to set
#        up direct access to the immich database.

import xbmc
import xbmcgui
import xbmcaddon
import xbmcvfs

import os
import sys
import random
import re
import time
import json
import threading
import requests
from datetime import datetime, timedelta
from pathlib import Path
from iptcinfo3 import IPTCInfo
from PIL import Image, ImageFilter, ImageOps
# Turn off all the warnings from IPTCInfo
import logging
logging.getLogger("iptcinfo").setLevel(logging.ERROR)
sys.path.insert(0, os.path.join(sys.path[0], 'modules'))
import imagesize

sys.path.insert(0, os.path.join(xbmcaddon.Addon().getAddonInfo('path'), 'lib'))
from services import ImmichAPI
from services import DatabaseAPI
from services import log, notify

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
ADDON_NAME = ADDON.getAddonInfo('name')
ADDON_USERDATA_FOLDER = Path(xbmcvfs.translatePath(f"special://profile/addon_data/{ADDON_ID}"))
IMMICH_TEMP_FILE_EXTENSION = '.immich-tmp'
def _temp_folder():
    # Downloaded pictures live in RAM when possible: one original every few seconds would wear the SSD.
    # Kodi has no RAM path of its own (special://temp is on disk), /dev/shm is the Linux one.
    ram = Path('/dev/shm') / ADDON_ID
    try:
        ram.mkdir(parents=True, exist_ok=True)
        test = ram / '.write-test'
        test.write_bytes(b'')
        test.unlink()
        return ram
    except OSError:
        return ADDON_USERDATA_FOLDER

TEMP_FOLDER = _temp_folder()
ALBUMS_FILE = ADDON_USERDATA_FOLDER / "selected_albums.json"

# Formats that can be displayed in a slideshow
PICTURE_FORMATS = ('bmp', 'jpeg', 'jpg', 'gif', 'png', 'tiff', 'mng', 'ico', 'pcx', 'tga', 'heic', 'heif')
MAX_CONSECUTIVE_EMPTY_DATES = 25
EXCEPTION_TYPE_NOT_HANDLED = 30940

# Local changes (2026-12-08): date and country names in Kodi's language, blurred background,
# gentle random motion, old picture fades out exactly when the new one fades in.
# Also: every day has the same chance within its year and big years are damped, "years ago today",
# names of recognised people, tiny pictures and film strip scans are skipped.
DAYS_FILE = ADDON_USERDATA_FOLDER / "days.json"
DAYS_MAX_AGE = 7 * 86400    # rebuild the list of days once a week
MEMORY_SHARE = 0.2          # share of the groups that are "years ago today"
SLIDE_SHARE = 0.1           # share of the other groups from years with estimated dates (setting exactyear)
MIN_SHORT_SIDE = 450
MAX_RATIO = 5
MAX_NAMES = 6
MIN_GAP = 45                # seconds between two shown pictures of a day, if there are enough others
# Memory of what was shown, kept across starts of the show (2026-12-09)
SHOWN_FILE = ADDON_USERDATA_FOLDER / "shown.json"
SHOWN_DAYS_S = 7 * 86400    # a picked day is avoided this long while its year has other days
SHOWN_IMAGES = 200000       # these pictures are avoided while a day still has others (in effect all)
MEMORY_GAP = 3 * 3600       # a "years ago today" day comes back after this many seconds at the earliest
SHOWN_SAVE_EVERY = 600      # seconds; limits writes to the disk
MAX_EXHAUSTED_DAYS = 10     # days in a row with only known pictures, then known ones are fine again
# Descriptions written by the camera, not by a person
CAMERA_TEXT = re.compile(r'(?i)^(olympus digital camera|dcim\\.*|creator: gd-jpeg.*|intel\(r\) jpeg.*|[\W_]*)$')
FADE_MS = 1500          # same value as the fades in the skin xml
LATE_KEY_S = 1.0        # Right this soon after a change by time was meant for the picture before
PRELOAD_S = 0.4         # time for Kodi to load a picture into the hidden control before it fades in
# Strings of Kodi itself: weekdays Monday..Sunday, months January..December, and their short forms
KODI_WEEKDAYS, KODI_MONTHS = 11, 21
KODI_WEEKDAYS_SHORT, KODI_MONTHS_SHORT = 41, 51
ONE_YEAR_AGO = 30500
YEARS_AGO = 30501
TIME_LABEL = 30502
MORE_NAMES = 30503
# Immich gives English country names; these are used when Kodi runs in German
COUNTRIES_DE = {
    'Germany': 'Deutschland', 'France': 'Frankreich', 'Mexico': 'Mexiko', 'Austria': 'Österreich',
    'Italy': 'Italien', 'Switzerland': 'Schweiz', 'Spain': 'Spanien', 'The Netherlands': 'Niederlande',
    'Netherlands': 'Niederlande', 'Poland': 'Polen', 'Croatia': 'Kroatien', 'Sweden': 'Schweden',
    'Czechia': 'Tschechien', 'Norway': 'Norwegen', 'Belgium': 'Belgien', 'Denmark': 'Dänemark',
    'Greece': 'Griechenland', 'Turkey': 'Türkei', 'Hungary': 'Ungarn', 'Slovenia': 'Slowenien',
    'United Kingdom': 'Großbritannien', 'Ireland': 'Irland', 'Luxembourg': 'Luxemburg',
    'Iceland': 'Island', 'Finland': 'Finnland', 'Morocco': 'Marokko', 'Egypt': 'Ägypten',
    'United States of America': 'USA', 'United States': 'USA',
}

def format_date(fmt, t):
    # strftime would use the C locale; take the names from Kodi so they follow its language
    values = {
        'A': xbmc.getLocalizedString(KODI_WEEKDAYS + t.tm_wday),
        'a': xbmc.getLocalizedString(KODI_WEEKDAYS_SHORT + t.tm_wday),
        'B': xbmc.getLocalizedString(KODI_MONTHS + t.tm_mon - 1),
        'b': xbmc.getLocalizedString(KODI_MONTHS_SHORT + t.tm_mon - 1),
        'd': str(t.tm_mday), 'e': str(t.tm_mday), 'm': f'{t.tm_mon:02d}',
        'Y': str(t.tm_year), 'y': f'{t.tm_year % 100:02d}',
        'H': f'{t.tm_hour:02d}', 'I': f'{(t.tm_hour % 12) or 12:02d}', 'M': f'{t.tm_min:02d}',
        'S': f'{t.tm_sec:02d}', 'p': 'AM' if t.tm_hour < 12 else 'PM', '%': '%',
    }

    def value(m):
        text = values.get(m.group(2), m.group(0))
        # Kodi writes %-d (%#d on Windows) for numbers without a leading zero
        return re.sub(r'^0(?=\d)', '', text) if m.group(1) else text
    return re.sub(r'%([-#]?)(.)', value, fmt)


class Screensaver(xbmcgui.WindowXMLDialog):
    # Set to True by service.py: started by the add-on itself, keys control the show
    frame = False
    closed = False
    command = None
    paused = False
    paused_since = 0
    pos = -1
    pin_ok = False
    prefetch = None
    prefetch_result = None
    screen_size = (1920, 1080)
    switched_at = 0
    setting_otherkeys = True
    setting_pausemax = 15
    setting_deletepin = ''

    def __init__(self, *args, **kwargs):
        pass

    def onInit(self):
        try:
            self.closed = False
            # Init the monitor class to catch onscreensaverdeactivated calls
            self.Monitor = MyMonitor(action = self._exit)
            self._get_addon_settings()
            self._set_ui_controls()
            if self.frame:
                keymap_on(xbmcgui.getCurrentWindowDialogId())
            self._initialize_immich()
            self._validate_settings()
            self._init_days()
            if (self.setting_dbdates):
                # Asked to get unique date lists from the database, so try to get them
                try:
                    self.databaseAPI = DatabaseAPI(
                        self.setting_dbname,
                        self.setting_dbuser,
                        self.setting_dbpassword,
                        self.setting_dbhost,
                        self.setting_dbport,
                        ScreensaverAbortException,
                        lambda: self.Monitor.abortRequested()
                    )
                    self._get_db_dates()
                except Exception as e:
                    log(f"Database access failed: {e}")
                    log("Falling back to api access for dates")
                    self.setting_dbdates = False
                    self.databaseAPI.close()
            # Done with all of the initializations
            self._start_show()
        except ScreensaverAbortException:
            # ScreensaverAbortException thrown when the user presses a key
            return
        except Exception as e:
            # Notify for other problems that cause the screensavee to fail
            log(f"Exception type not handled: {str(e)}")
            notify(ADDON.getLocalizedString(EXCEPTION_TYPE_NOT_HANDLED), str(e))
        finally:
            # Close the Database on exit
            if (self.setting_dbdates):
                self.databaseAPI.close()
            # Close the api sessions on exit
            self.immichapi.close() 
             # Delete any temporary image files that have been retrieved
            self._delete_temporary_files(exiting=True)
            self._save_shown(force=True)
            # Close everything
            if self.frame:
                keymap_off()
                self._exit()
            else:
                xbmc.executebuiltin("Dialog.Close(all)")

    def _get_addon_settings(self):
        # Read addon settings
        self.setting_URL = ADDON.getSetting('URL')
        self.setting_APIKey = ADDON.getSetting('APIKey')
        self.setting_time = ADDON.getSettingInt('time')
        self.setting_limit = ADDON.getSettingInt('limit')
        self.setting_date = ADDON.getSettingBool('date')
        self.setting_tags = ADDON.getSettingBool('tags')
        self.setting_music = ADDON.getSettingBool('music')
        self.setting_clock = ADDON.getSettingBool('clock')
        self.setting_burst = ADDON.getSettingBool('burst')
        self.setting_panorama = ADDON.getSettingBool('panorama')
        self.setting_kenburns = ADDON.getSettingBool('kenburns')
        # convert float to hex value usable by the skin
        self.setting_dim = hex(int('%.0f' % (float(ADDON.getSettingInt('level')) * 2.55)))[2:] + 'ffffff'
        self.setting_dbdates = ADDON.getSettingBool('dbdates')
        self.setting_dbhost = ADDON.getSetting('dbhost')
        self.setting_dbport = ADDON.getSettingInt('dbport')
        self.setting_dbname = ADDON.getSetting('dbname')
        self.setting_dbuser = ADDON.getSetting('dbuser')
        self.setting_dbpassword = ADDON.getSetting('dbpassword')
        self.setting_favsOnly = ADDON.getSettingBool('favsOnly')
        self.setting_albums = ADDON.getSettingBool('albums')
        self.setting_albumname  = ADDON.getSettingBool('albumname')
        self.setting_usePreview = ADDON.getSettingBool('usePreview')
        self.setting_history = max(2, ADDON.getSettingInt('framehistory'))
        self.setting_cachemb = max(10, ADDON.getSettingInt('framecachemb'))
        self.setting_pausemax = ADDON.getSettingInt('framepausemax') or 24 * 60
        self.setting_otherkeys = ADDON.getSettingBool('frameotherkeys')
        self.setting_deletepin = ADDON.getSetting('framedeletepin').strip()
        # Pictures before this year are scanned slides with an estimated date; 0 means all dates are exact
        self.setting_exactyear = ADDON.getSettingInt('exactyear')
        # Date and time as set in Kodi's regional settings, time without seconds
        self.date_format = xbmc.getRegion('datelong') or '%A, %d %B %Y'
        self.time_format = re.sub(r'[:.]%S', '', xbmc.getRegion('time') or '%H:%M')
        self.countries = COUNTRIES_DE if xbmc.getLanguage(xbmc.ISO_639_1) == 'de' else {}
        self.empty_date_count = 0
        self.offset_adjustment = 0
        
    def _set_ui_controls(self):
        # Get the screensaver window id
        self.winid = xbmcgui.Window(xbmcgui.getCurrentWindowDialogId())
        # Get image and background controls from the xml
        self.image_controls = (self.getControl(1), self.getControl(2))
        # Real output size (the skin always counts in 1920x1080, also on a 4K screen)
        try:
            self.screen_size = (int(xbmc.getInfoLabel('System.ScreenWidth')), int(xbmc.getInfoLabel('System.ScreenHeight')))
        except ValueError:
            self.screen_size = (1920, 1080)
        self.background_controls = (self.getControl(3), self.getControl(4))
        # set the properties based on user settings
        self._set_prop('Dim', self.setting_dim)
        if self.setting_music:
            self._set_prop('Music', 'show')
        if self.setting_clock:
            self._set_prop('Clock', 'show')
        # Set the skin name so we can have different looks for different skins
        self._set_prop('SkinName',xbmc.getSkinDir())

    def _initialize_immich(self):
        self.immichapi = ImmichAPI(
            self.setting_APIKey,
            self.setting_URL,
            ScreensaverAbortException,
            lambda: self.closed or self.Monitor.abortRequested()
        )

    def _validate_settings(self):
        # If use albums is specified, make sure some albums were selected
        if (self.setting_albums):
            self.albumlist = self.load_selected_albums()
            if self.albumlist:
                self.albumindices = list(range(len(self.albumlist)))
                random.shuffle(self.albumindices)
                self.albumindex = 0
            else:
                # No albums were found
                log("'Use Albums' is set but there are no albums selected. Setting value to False")
                self.setting_albums = False
        # If use favorites is specified, make sure some favorites exist
        if self.setting_favsOnly:
            args = {"size": 1, "isFavorite": True}
            response = self.immichapi.search_random(args)
            if len(response) == 0:
                # No favorites were found
                log("'Only Display Favorites' is set but there are no favorite images. Setting value to False")
                self.setting_favsOnly = False
    
    def load_selected_albums(self):
        if not ALBUMS_FILE.exists():
            return []
        try:
            data = json.loads(ALBUMS_FILE.read_text(encoding="utf-8"))
            return data.get("albums")
        except Exception:
            return []

    def _get_db_dates(self):
        if self.setting_albums:
            # get a list of all the distinct dates for each album
            self.db_album_dates = self._get_db_album_dates(self.albumlist)
        else:
            # get a list of all the distinct dates of the images
            self.distinct_dates = self._get_db_distinct_dates()
            # At the start of the show, use the first random date
            self.distinct_date_index = 0

    def _get_db_album_dates(self, albumlist):
        # for each album query for a list of unique dates in that album
        result = {}
        for album in albumlist:
            albumId = album["id"]
            query = f"""
                SELECT DISTINCT DATE(a."fileCreatedAt")
                FROM album_asset aa
                JOIN asset a ON a."id" = aa."assetId"
                WHERE aa."albumId" = '{albumId}';
            """
            rows = self.databaseAPI.exec_query(query)
            dates = [d for (d,) in rows]
            random.shuffle(dates)
            result[albumId] = {"date_index":0, "date_list": dates}
        return result

    def _get_db_distinct_dates(self):
        # Get a list of all the distinct dates of the images
        if self.setting_favsOnly:
            # Only get dates that contain favorites so we don't pick lots of days with no pictures to display
            query = ' SELECT DISTINCT DATE("fileCreatedAt") FROM asset WHERE "isFavorite" = TRUE; '
            distinct_dates = list(self.databaseAPI.exec_query(query))
            if len(distinct_dates) == 0:
                # There were NO dates found that had favorites, so don't limit pictures to favorites only
                self.setting_favsOnly = False
                log("'Only Display Favorites' is set but there are no favorite images. Setting value to False")
        if not self.setting_favsOnly:
            query = ' SELECT DISTINCT DATE("fileCreatedAt") FROM asset; '
            distinct_dates = list(self.databaseAPI.exec_query(query))
        # Randomize the order that the date groups will be shown
        random.shuffle(distinct_dates)
        return distinct_dates

    def _init_days(self):
        # self.days: {'YYYY': ['YYYY-MM-DD', ...]}, read from the weekly list
        self.days = {}
        self.memories = []
        self.memories_for = None
        self._load_shown()
        if self.setting_albums or self.setting_favsOnly or self.setting_dbdates:
            return
        self._load_days()
        try:
            age = time.time() - DAYS_FILE.stat().st_mtime
        except OSError:
            age = DAYS_MAX_AGE + 1
        if not self.days or age > DAYS_MAX_AGE:
            threading.Thread(target=self._build_days, daemon=True).start()

    def _load_days(self):
        try:
            days = {}
            for day in json.loads(DAYS_FILE.read_text(encoding='utf-8')):
                days.setdefault(day[:4], []).append(day)
            self.days = days
        except Exception:
            pass

    def _build_days(self):
        # Runs in the background; until it is done the old list or the original random choice is used
        try:
            started = time.time()
            base = self.setting_URL.rstrip('/') + '/api/timeline/'
            found = set()
            with requests.Session() as session:
                session.headers.update({'x-api-key': self.setting_APIKey, 'Accept': 'application/json'})
                def get(path, **params):
                    resp = session.get(base + path, params={'visibility': 'timeline', **params}, timeout=(2, 20))
                    resp.raise_for_status()
                    return resp.json()
                for bucket in get('buckets'):
                    if self.closed or self.Monitor.abortRequested():
                        return
                    data = get('bucket', timeBucket=bucket['timeBucket'])
                    for created, offset, is_image in zip(data['fileCreatedAt'], data['localOffsetHours'], data['isImage']):
                        if is_image:
                            local = datetime.fromisoformat(created[:19]) + timedelta(hours=offset)
                            found.add(local.strftime('%Y-%m-%d'))
            if not found:
                return
            temp = DAYS_FILE.with_suffix('.new')
            temp.write_text(json.dumps(sorted(found)), encoding='utf-8')
            temp.replace(DAYS_FILE)
            self._load_days()
            log(f"List of days built: {len(found)} days in {time.time() - started:.0f} s", level=xbmc.LOGINFO)
        except Exception as e:
            log(f"List of days failed: {type(e).__name__}")

    def _pick_day(self):
        today = datetime.now()
        now = time.time()
        # All earlier years with pictures from today's calendar day
        if self.memories_for != today.date():
            self.memories_for = today.date()
            self.memories = [day for year, days in self.days.items() for day in days
                             if self.setting_exactyear <= int(year) < today.year and day[5:] == today.strftime('%m-%d')]
            # Start with a memory when one is due
            memory_now = True
        else:
            memory_now = random.random() < MEMORY_SHARE
        if memory_now:
            # Only memories that were not shown for a while, the longest waiting first
            due = [day for day in self.memories if now - self.shown_memories.get(day, 0) > MEMORY_GAP]
            if due:
                oldest = min(self.shown_memories.get(day, 0) for day in due)
                day = random.choice([d for d in due if self.shown_memories.get(d, 0) == oldest])
                with self.shown_lock:
                    self.shown_memories[day] = now
                return day
        # Square root: years with many days come more often, but do not push out the others
        days = self.days
        years = list(days)
        if self.setting_exactyear:
            # Slides have few guessed days with many pictures each: they get a fixed share instead
            slides = [y for y in years if int(y) < self.setting_exactyear]
            photos = [y for y in years if int(y) >= self.setting_exactyear]
            if slides and photos:
                years = slides if random.random() < SLIDE_SHARE else photos
        year = random.choices(years, [len(days[y]) ** 0.5 for y in years])[0]
        free = [d for d in days[year] if now - self.shown_days.get(d, 0) > SHOWN_DAYS_S]
        if free:
            day = random.choice(free)
        else:
            # Every day of this year came lately: the one that waited longest
            day = min(days[year], key=lambda d: self.shown_days.get(d, 0))
        with self.shown_lock:
            self.shown_days[day] = now
        return day

    def _load_shown(self):
        # {'days': {day: time}, 'memories': {day: time}, 'images': {id: time}}
        try:
            data = json.loads(SHOWN_FILE.read_text(encoding='utf-8'))
        except Exception:
            data = {}
        self.shown_days = dict(data.get('days') or {})
        self.shown_memories = dict(data.get('memories') or {})
        self.shown_images = dict(data.get('images') or {})
        self.shown_saved = time.monotonic()
        self.exhausted_days = 0
        self.shown_lock = threading.Lock()

    def _save_shown(self, force=False):
        if not hasattr(self, 'shown_images') or (not force and time.monotonic() - self.shown_saved < SHOWN_SAVE_EVERY):
            return
        self.shown_saved = time.monotonic()
        newest = lambda d, n: dict(sorted(d.items(), key=lambda kv: kv[1])[-n:])
        with self.shown_lock:
            self.shown_days = {d: t for d, t in self.shown_days.items() if time.time() - t < SHOWN_DAYS_S}
            self.shown_images = newest(self.shown_images, SHOWN_IMAGES)
            self.shown_memories = {d: t for d, t in self.shown_memories.items() if time.time() - t < 2 * 86400}
        try:
            temp = SHOWN_FILE.with_suffix('.new')
            temp.write_text(json.dumps({'days': self.shown_days, 'memories': self.shown_memories,
                                        'images': self.shown_images}, separators=(',', ':')), encoding='utf-8')
            temp.replace(SHOWN_FILE)
        except Exception as e:
            log(f"Saving shown pictures failed: {e}")

    def _new_images(self):
        # Endless stream of downloaded pictures: (image, fastmode, first_in_group, last_in_group)
        while not self._aborted():
            # Get a bunch of images from the same date
            for image_group in self._get_image_groupings():
                # an image_group is all pictures taken within 2 seconds of each other
                fastmode = True if (len(image_group) > 2 and self.setting_burst) else False
                for image in image_group:
                    if self._aborted():
                        raise ScreensaverAbortException
                    image['local_path'] = self._get_local_filename_for_image(image)
                    if not self.immichapi.download_file(image['id'], image['local_path'], image['originalMimeType'], self.setting_usePreview):
                        # download failed, go to next image
                        continue
                    first_in_group = image is image_group[0]
                    last_in_group = image is image_group[-1]
                    # logic to skip transitions when in fastmode
                    if not fastmode or first_in_group or last_in_group:
                        self._prepare(image)
                    yield image, fastmode, first_in_group, last_in_group

    def _prepare(self, image):
        # Blurred background and the texts of a picture
        image['background'] = self._make_background(image['local_path'])
        image.update(self._get_image_info(image))
        self._make_display(image)

    def _make_display(self, image):
        # Originals: turned upright and scaled to the screen here, so Kodi only loads a small file
        # (Kodi scales them to the screen anyway, but slowly and while the fade is already running)
        if self.setting_usePreview:
            return
        original = image['local_path']
        try:
            target = original.replace(IMMICH_TEMP_FILE_EXTENSION, '-show' + IMMICH_TEMP_FILE_EXTENSION)
            with Image.open(original) as img:
                img.draft('RGB', self.screen_size)
                img = ImageOps.exif_transpose(img).convert('RGB')
                img.thumbnail(self.screen_size, getattr(Image, 'Resampling', Image).LANCZOS)
                img.save(target, 'JPEG', quality=95, subsampling=0)
            image['local_path'] = target
            image['upright'] = True
            os.unlink(original)
        except Exception as e:
            log(f"Scaling the original failed: {e}")

    def _next_new(self, stream):
        # The next new picture is downloaded and prepared while the current one is on screen
        if self.prefetch is None:
            self._start_prefetch(stream)
        while self.prefetch.is_alive():
            self._sleep(0.05)
        result, self.prefetch = self.prefetch_result, None
        if isinstance(result, BaseException):
            raise result
        self._start_prefetch(stream)
        return result

    def _start_prefetch(self, stream):
        def run():
            try:
                self.prefetch_result = next(stream)
            except BaseException as e:
                self.prefetch_result = e
        self.prefetch = threading.Thread(target=run, daemon=True)
        self.prefetch.start()

    def _start_show(self):
        # start with first image control
        control_index = 0
        # Pictures already shown, so Left can go back; self.pos is the one on screen
        self.history = []
        self.pos = -1
        self.changed_by_time = False
        stream = self._new_images()
        while not self._aborted():
            if self.pos + 1 < len(self.history):
                # Going forward again through pictures that were already shown
                self.pos += 1
                image, fastmode, first_in_group, last_in_group = self.history[self.pos]
            else:
                entry = self._next_new(stream)
                self.history.append(entry)
                self._trim_history()
                self.pos = len(self.history) - 1
                image, fastmode, first_in_group, last_in_group = entry
            if not os.path.exists(image['local_path']):
                # A lost file must not end the show
                log(f"Picture file is gone, skipped: {image['id']}")
                del self.history[self.pos]
                self.pos -= 1
                continue
            if image.get('shown'):
                # Shown again: like a normal picture, without the burst speed
                fastmode = False
                if 'background' not in image:
                    self._prepare(image)
            if not image.get('shown'):
                with self.shown_lock:
                    self.shown_images[image['id']] = int(time.time())
                self._save_shown()
            image['shown'] = True
            if 'background' in image:
                # Add background image and texts to the gui
                self.background_controls[control_index].setImage(image['background'], False)
                self._set_info_fields(image, control_index)
            # Compute the motion before anything changes on screen
            timetowait, animation = self.get_animimation(image, fastmode, first_in_group, last_in_group, control_index)

            # Show the slide with animations. The control is fully faded out here (see _wait), so the new
            # picture can load in it unseen; big originals would otherwise pop up in the middle of the fade
            self.image_controls[control_index].setImage(image['local_path'], False)
            if not fastmode:
                self._sleep(PRELOAD_S)
            # Background, text and both pictures all react to these properties at the same moment
            self._set_prop('Background', str(control_index))
            self._set_prop('Info', str(control_index))
            self._set_prop('Picture', str(control_index))
            self.image_controls[control_index].setAnimations(animation)
            # About to show images, so turn off splash screen
            self._set_prop('Splash', 'hide')
            self.switched_at = time.monotonic()

            # display the image for the specified amount of time, or until Left or Right
            result = self._wait(timetowait / 1000)
            if result == 'prev':
                self.pos -= 2
            self.changed_by_time = result is None
            self._delete_temporary_files()
            # swap to next image control
            control_index = 0 if control_index == 1 else 1

    def _trim_history(self):
        # At most this many pictures and megabytes stay on disk for going back
        def size(image):
            total = 0
            for path in (image['local_path'], image.get('background')):
                try:
                    total += os.path.getsize(path) if path else 0
                except OSError:
                    pass
            return total
        sizes = [size(image) for image, *_ in self.history]
        while len(self.history) > 2 and (len(self.history) > self.setting_history
                                         or sum(sizes) > self.setting_cachemb * 1024 * 1024):
            del self.history[0]
            del sizes[0]

    def _sleep(self, seconds):
        if self.Monitor.waitForAbort(seconds) or self.closed:
            raise ScreensaverAbortException

    def _aborted(self):
        return self.closed or self.Monitor.abortRequested()

    def _wait(self, seconds):
        # Short steps: a key press closes the window but does not end waitForAbort, and Kodi
        # cannot start the screensaver again while this script is still running.
        # Returns 'next' or 'prev' when a key asks for another picture, None when the time is over.
        left = seconds
        last = time.monotonic()
        while True:
            if self.Monitor.waitForAbort(0.1) or self.closed:
                raise ScreensaverAbortException
            if self.frame and xbmc.getCondVisibility('Player.HasVideo + !Player.Paused'):
                # A video was started or continued
                self._exit()
                raise ScreensaverAbortException
            now = time.monotonic()
            passed, last = now - last, now
            command, self.command = self.command, None
            if command == 'delete':
                command = self._delete_current()
            if command == 'next' and self.changed_by_time and now - self.switched_at < LATE_KEY_S:
                # The picture changed by itself just before the key: do not skip the new one as well
                command = None
            if command in ('next', 'prev'):
                if now - self.switched_at < FADE_MS / 1000:
                    # The other control is still fading out and gets the next picture: wait for the end
                    self.command = self.command or command
                else:
                    return command
            if self.paused:
                if now - self.paused_since > self.setting_pausemax * 60:
                    self._set_paused(False)
                continue
            left -= passed
            if left <= 0:
                return None

    # Picture frame: keys
    def onAction(self, action):
        if not self.frame:
            # As screensaver Kodi itself ends the show on the first key
            return
        aid = action.getId()
        if aid in KEYS_IGNORED:
            return
        if aid in KEYS_PLAYER and xbmc.getCondVisibility('Player.HasVideo'):
            # Kodi also hands this key to the paused video behind: give way to it
            self._exit()
        elif aid in KEYS_NEXT:
            self.command = 'next'
        elif aid in KEYS_PREV:
            if self.pos > 0:
                self.command = 'prev'
        elif aid in KEYS_PAUSE:
            self._set_paused(not self.paused)
        elif aid in KEYS_DELETE:
            self.command = 'delete'
        elif aid in KEYS_CLOSE or self.setting_otherkeys:
            self._exit()
        # Every key starts the time until the pause ends itself again
        self.paused_since = time.monotonic()

    def _set_paused(self, paused):
        self.paused = paused
        self.paused_since = time.monotonic()
        if paused:
            self._set_prop('Paused', 'show')
        else:
            self._clear_prop('Paused')

    def _delete_current(self):
        # Moves the picture on screen to the immich trash; the code is asked once per show
        if self.pos < 0:
            return None
        image = self.history[self.pos][0]
        dialog = xbmcgui.Dialog()
        if not self.setting_deletepin:
            dialog.notification(ADDON_NAME, ADDON.getLocalizedString(30470), xbmcgui.NOTIFICATION_WARNING, 4000)
            return None
        if not self.pin_ok:
            code = dialog.numeric(0, ADDON.getLocalizedString(30471), bHiddenInput=True)
            if not code:
                return None
            if code != self.setting_deletepin:
                dialog.notification(ADDON_NAME, ADDON.getLocalizedString(30472), xbmcgui.NOTIFICATION_WARNING, 3000)
                return None
            self.pin_ok = True
        if not dialog.yesno(ADDON.getLocalizedString(30473), ADDON.getLocalizedString(30474)):
            return None
        status = self.immichapi.trash_asset(image['id'])
        if status in (200, 204):
            log(f"Moved to trash: {image['id']} {image['originalFileName']}", level=xbmc.LOGINFO)
            dialog.notification(ADDON_NAME, ADDON.getLocalizedString(30475), xbmcgui.NOTIFICATION_INFO, 2000)
            # Gone from the history too; the next picture follows at once
            del self.history[self.pos]
            self.pos -= 1
            return 'next'
        log(f"Move to trash failed: {status}", level=xbmc.LOGERROR)
        message = ADDON.getLocalizedString(30476) if status == 403 else f"{ADDON.getLocalizedString(30477)} ({status})"
        dialog.notification(ADDON_NAME, message, xbmcgui.NOTIFICATION_ERROR, 5000)
        return None

    def _get_image_groupings(self, update=False):    
        all_images_for_date = self._fetch_images_for_date()
        if len(all_images_for_date) == 0:
            # No displayable pictures found for this date
            self.empty_date_count +=1
            if self.empty_date_count > MAX_CONSECUTIVE_EMPTY_DATES:
                log(f"Made {MAX_CONSECUTIVE_EMPTY_DATES} date attempts with no images. Aborting")
                raise ScreensaverAbortException
            return []
        self.empty_date_count = 0
        # Leave out pictures that were shown lately; a day with only those is skipped
        fresh = [image for image in all_images_for_date if image['id'] not in self.shown_images]
        if not fresh:
            self.exhausted_days += 1
            if self.exhausted_days <= MAX_EXHAUSTED_DAYS:
                return []
            # Everything was shown already: the half that was shown longest ago
            fresh = sorted(all_images_for_date, key=lambda image: self.shown_images[image['id']])
            fresh = fresh[:max(1, (len(fresh) + 1) // 2)]
        self.exhausted_days = 0
        all_images_for_date = fresh
        if self.setting_limit and not self.setting_burst:
            return [[image] for image in self._spread_images(all_images_for_date)]
        image_groupings = self._group_images(all_images_for_date)
        # Return the requested number of pictures
        if self.setting_limit == 0 or (len(image_groupings) <= self.setting_limit):
            # Fewer picture for this date than max allowed, so display them all
            return image_groupings
        else:
            # More pictures on this date than the max allowed
            # Set a random offset into the list of pictures so we don't always start wtih the earliest picture on the date.
            offset = random.randrange(len(image_groupings) - self.setting_limit)
            if self.offset_adjustment != 0:
                offset = self.offset_adjustment
            return image_groupings[offset:offset+self.setting_limit]

    def _spread_images(self, images):
        # Random pictures spread over the whole day, in time order, avoiding near-identical neighbours
        limit = self.setting_limit
        images = sorted(images, key=lambda x: (x['localDateTime'], x['originalFileName']))
        times = [datetime.fromisoformat(image['localDateTime'][:19]).timestamp() for image in images]
        order = random.sample(range(len(images)), len(images))
        if int(images[0]['localDateTime'][:4]) < self.setting_exactyear:
            # The time of old slides is estimated and says nothing about similarity
            return [images[i] for i in sorted(order[:limit])]
        chosen = []
        gap = max(MIN_GAP, (times[-1] - times[0]) / (limit * 1.5))
        while True:
            for i in order:
                if len(chosen) < limit and all(abs(times[i] - times[c]) >= gap for c in chosen):
                    chosen.append(i)
            if len(chosen) >= limit or gap <= MIN_GAP:
                break
            gap = max(MIN_GAP, gap / 2)
        # Many pictures within a short time: still show about a third of them
        wanted = min(limit, (len(images) + 2) // 3)
        chosen += [i for i in order if i not in chosen][:max(0, wanted - len(chosen))]
        return [images[i] for i in sorted(chosen)]

    def _fetch_images_for_date(self):
        args = {}
        if self.setting_favsOnly:
            args["isFavorite"] = True
        if self.setting_albums:
            self.current_album = self.albumlist[self.albumindices[self.albumindex]]
            self.albumindex += 1
            if self.albumindex == len(self.albumindices):
                random.shuffle(self.albumindices)
                self.albumindex = 0
            args["albumIds"] = [self.current_album["id"]]
        date = self._get_random_date()
        # immich compares UTC here: ask for a wider range and keep what was taken on that local day
        date = str(date)
        day = datetime.fromisoformat(date)
        args["takenAfter"] = (day - timedelta(hours=14)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        args["takenBefore"] = (day + timedelta(hours=38)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        args["withExif"] = True
        args["withPeople"] = True
        args["type"] = "IMAGE"
        now = datetime.now()
        years = now.year - day.year
        memory = None
        if years > 0 and day.year >= self.setting_exactyear and (day.month, day.day) == (now.month, now.day):
            memory = ADDON.getLocalizedString(ONE_YEAR_AGO) if years == 1 else ADDON.getLocalizedString(YEARS_AGO).format(years)
        all_images_for_date = []
        for page in self.immichapi.search_metadata(args):
            for item in page:
                if item['localDateTime'][:10] != date or item.get('visibility', 'timeline') != 'timeline':
                    continue
                short, long = sorted((item.get('width') or 0, item.get('height') or 0))
                if short and (short < MIN_SHORT_SIDE or long / short > MAX_RATIO):
                    continue
                if item["originalMimeType"].lower().endswith(PICTURE_FORMATS):
                    exifinfo = item['exifInfo']
                    image = {
                        'localDateTime': item['localDateTime'],
                        'id': item['id'],
                        'originalFileName': item['originalFileName'],
                        'originalMimeType': item['originalMimeType'],
                        'Orientation': exifinfo['orientation']
                    }
                    if self.setting_tags:
                        image['Country'] = exifinfo['country']
                        image['State'] = exifinfo['state']
                        image['City'] = exifinfo['city']
                        image['Headline'] = self._clean_description(exifinfo['description'])
                        image['Caption'] = self._people_names(item)
                    if memory:
                        image['AlbumName'] = memory
                    all_images_for_date.append(image)
        return all_images_for_date

    def _clean_description(self, text):
        # Slides carry their old label as "(Original: ...)" at the end
        text = re.sub(r'\s*\(Original: .*\)\s*$', '', ' '.join((text or '').split()))
        return '' if CAMERA_TEXT.match(text) else text

    def _people_names(self, item):
        names = []
        for person in item.get('people') or []:
            name = (person.get('name') or '').strip()
            if name and not person.get('isHidden') and name not in names:
                names.append(name)
        more = len(names) - MAX_NAMES
        if more > 0:
            names = names[:MAX_NAMES] + [ADDON.getLocalizedString(MORE_NAMES).format(more)]
        return ', '.join(names)

    def _get_random_date(self):
        if self.days:
            return self._pick_day()
        if (self.setting_dbdates):
            # Get some random date that at least one of the pictures was taken (each date is the single element of a list)
            if (self.setting_albums):
                # Find a date in the current album
                album_dates = self.db_album_dates[self.current_album["id"]]
                # Use the next date in the list of distinct dates for the selected album
                chosen_date = album_dates["date_list"][album_dates["date_index"]]
                # Next time choose a new date
                album_dates["date_index"] += 1
                if album_dates["date_index"] == len(album_dates["date_list"]):
                    # All of the dates have been used for the album, so start over with a shuffled list of all of the dates
                    album_dates["date_index"] = 0
                    random.shuffle(album_dates["date_list"])
            else:
                # Use the next date in the list of distinct dates
                chosen_date = self.distinct_dates[self.distinct_date_index][0]
                # Next time choose a new date
                self.distinct_date_index += 1
                if self.distinct_date_index == len(self.distinct_dates):
                    # All of the dates have been used, so start over with a shuffled list of all of the dates
                    random.shuffle(self.distinct_dates)
                    self.distinct_date_index = 0
        else:
            # Not using distinct dates from the database, so just get date from one random picture
            args={"size": 1}
            if self.setting_favsOnly:
                args.update({"isFavorite": True})
            if self.setting_albums:
                args.update({"albumIds":  [self.current_album["id"]]})
            response = self.immichapi.search_random(args)
            chosen_date = response[0]['localDateTime'][:10]
        # chosen_date = "2022-06-21"
        # chosen_date = "2017-08-03"; self.offset_adjustment = 15 # burst
        # chosen_date = "2001-06-02"
        # chosen_date = "2017-06-08"
        # chosen_date = "2013-08-01"; self.offset_adjustment = 71 # burst
        # chosen_date = "2021-05-07" # sublocation
        # chosen_date = "2021-04-11" # headline
        # chosen_date = "2010-10-03" # landscape and portrait mixed
        # chosen_date = "2025-12-17"; self.offset_adjustment = 43 # horizontal panorama
        # chosen_date = "2025-12-16"; self.offset_adjustment = 113 # vertical panorama
        # chosen_date = "2026-04-08"; self.offset_adjustment = 3 # cascais lighthouse
        # chosen_date = "2023-12-13" # heic
        # chosen_date = "2026-05-15" # heif
        # log(f"chosen date: {chosen_date}")
        return chosen_date

    def _group_images(self, all_images_for_date):
        # Sort by time, break ties with filename - pictures taken same second are ordered correctly
        all_images_for_date.sort(key=lambda x: (x["localDateTime"], x["originalFileName"]))
        group_index = 0
        # Put the first picture in the first group
        image_groupings=[[all_images_for_date[0]]]
        # Get date and time with milliseconds, but without time zone
        prev_image_date_object = datetime.fromisoformat(all_images_for_date[0]['localDateTime'].rstrip("Z"))
        # Go through the rest of the images
        image_index = 1
        while image_index < len(all_images_for_date):
            # Get date and time with milliseconds, but without time zone
            this_image_date_object = datetime.fromisoformat(all_images_for_date[image_index]['localDateTime'].rstrip("Z"))
            # Calculate difference between when this picture was taken and when the last picture was taken
            datediff = this_image_date_object - prev_image_date_object
            if datediff.total_seconds() <= 2:
                # image within two seconds of previous image go in same group
                image_groupings[group_index].append(all_images_for_date[image_index])
                if not self.setting_burst:
                    # Only store the first and last images if not showing them in burst mode
                    if len(image_groupings[group_index]) > 2:
                        image_groupings[group_index].pop(1)
            else:
                group_index += 1
                image_groupings.append([all_images_for_date[image_index]])
            prev_image_date_object = this_image_date_object
            image_index+=1
        return image_groupings
    
    def _get_local_filename_for_image(self, image):
        # We store the downloaded images in the addon's userdata folder
        return str(TEMP_FOLDER / (image['id'] + IMMICH_TEMP_FILE_EXTENSION))

    def _get_image_info(self, image):
        info = {}
        iptc_info = {}
        # Get extra info for this image
        if self.setting_date:
            imgdatetime = image['localDateTime'][:18]
            taken = time.strptime(imgdatetime, '%Y-%m-%dT%H:%M:%S')
            info['Date'] = format_date(self.date_format, taken)
            info['Time'] = ADDON.getLocalizedString(TIME_LABEL).format(format_date(self.time_format, taken))
            if taken.tm_year < self.setting_exactyear and taken.tm_mday == 15:
                # Estimated date of an old slide: only the month is known
                info['Date'] = None
                info['Time'] = format_date('%B %Y', taken)
        if self.setting_albums and self.setting_albumname:
            info['AlbumName'] = self.current_album['albumName']
        if self.setting_tags:
            # Get more info from the actual file.
            iptc_info = self._get_iptcinfo(self._get_local_filename_for_image(image))
        image_info = {**info, **iptc_info}
        return image_info

    def _get_iptcinfo(self, filename):
        fields = {
            "Headline": "headline",
            "Caption": "caption/abstract",
            "Sublocation": "sub-location",
            "City": "city",
            "State": "province/state",
            "Country": "country/primary location name",
        }
        iptcinfo = {}
        try:
            iptc = IPTCInfo(filename)
            for key, tag in fields.items():
                if not iptc[tag]:
                    continue
                raw = bytes(iptc[tag])
                try:
                    iptcinfo[key] = raw.decode("utf-8")
                except UnicodeDecodeError:
                    iptcinfo[key] = raw.decode("latin-1", errors="replace")
            return iptcinfo
        except Exception:
            return iptcinfo

    def _set_info_fields(self, image, order):
        # Show "city, country"; the state only when there is no city
        if image.get('Country'):
            image['Country'] = self.countries.get(image['Country'], image['Country'])
        if image.get('City'):
            image['State'] = None
        # Assign whatever info was found into the correct labels
        for prop in ('AlbumName', 'Headline', 'Caption', 'Sublocation', 'City', 'State', 'Country', 'Date', 'Time'):
            if image.get(prop):
                self._set_prop(prop+str(order),image[prop])
            else: 
                self._clear_prop(prop+str(order))

    def _make_background(self, filename):
        # Strongly blurred, screen-filling copy of the picture (the skin xml dims it)
        try:
            target = filename.replace(IMMICH_TEMP_FILE_EXTENSION, '-bg' + IMMICH_TEMP_FILE_EXTENSION)
            with Image.open(filename) as img:
                img.draft('RGB', (480, 480))
                img = ImageOps.exif_transpose(img).convert('RGB')
                img = ImageOps.fit(img, (480, 270)).filter(ImageFilter.GaussianBlur(28))
                img.save(target, 'JPEG', quality=92)
            return target
        except Exception as e:
            log(f"Background blur failed: {e}")
            return filename

    def get_animimation(self, image, fastmode, first_in_group, last_in_group, control_index):
        if fastmode and not (first_in_group or last_in_group):
            return 30, []
        slideshow_ms = self.setting_time * 1000
        other = 1 - control_index
        # The fade out starts when the next picture is shown, however long its download takes
        fade_in = ['conditional', f'effect=fade start=0 end=100 time={FADE_MS} reversible=false condition=true']
        fade_out = ['conditional', f'effect=fade start=100 end=0 time={FADE_MS} reversible=false '
                                   f'condition=String.IsEqual(Window.Property(Screensaver.Picture),{other})']
        if fastmode:
            return (slideshow_ms / 2 if first_in_group else slideshow_ms), [fade_in, fade_out]

        screen_w = self.winid.getWidth()
        screen_h = self.winid.getHeight()
        img_w, img_h = imagesize.get(image['local_path'])
        # immich previews are already upright, originals may still need the EXIF rotation
        if not self.setting_usePreview and not image.get('upright') and image['Orientation'] in ('5', '6', '7', '8'):
            img_w, img_h = img_h, img_w
        if img_w <= 0 or img_h <= 0:
            return slideshow_ms, [fade_in, fade_out]
        fit = min(screen_w / img_w, screen_h / img_h)
        shown_w, shown_h = img_w * fit, img_h * fit

        duration_ms = slideshow_ms
        start = end = (0, 0)
        zoom_start = zoom_end = 100
        PANORAMA_RATIO = 1.85
        if self.setting_panorama and img_w / img_h >= PANORAMA_RATIO:
            # Fill the height and travel from one end to the other
            zoom_start = zoom_end = screen_h / shown_h * 100
            full_w = shown_w * zoom_start / 100
            duration_ms = int(slideshow_ms * min(full_w / screen_w, 3))
            x = (full_w - screen_w) / 2 * random.choice((-1, 1))
            start, end = (x, 0), (-x, 0)
        elif self.setting_kenburns:
            zoom = random.uniform(110, 117)
            # How far the enlarged picture can move before its edge passes the normal position
            x = shown_w * (zoom / 100 - 1) / 2 * random.choice((-1, 1))
            y = shown_h * (zoom / 100 - 1) / 2 * random.choice((-1, 1))
            effects = [e for e in ('in', 'out', 'horizontal', 'vertical', 'diagonal', 'in-move', 'out-move')
                       if e != getattr(self, 'last_effect', None)]
            effect = self.last_effect = random.choice(effects)
            if effect in ('in', 'in-move'):
                zoom_end = zoom
                end = (x, y) if effect == 'in-move' else end
            elif effect in ('out', 'out-move'):
                zoom_start = zoom
                start = (x, y) if effect == 'out-move' else start
            else:
                zoom_start = zoom_end = zoom
                x = 0 if effect == 'vertical' else x
                y = 0 if effect == 'horizontal' else y
                start, end = (x, y), (-x, -y)

        # Keep moving until the fade out is over, including some time for the next download
        move_ms = int(duration_ms + FADE_MS + 500)
        return duration_ms, [
            fade_in,
            ['conditional', f'effect=slide time={move_ms} start={start[0]:.1f},{start[1]:.1f} end={end[0]:.1f},{end[1]:.1f} reversible=false condition=true'],
            ['conditional', f'effect=zoom time={move_ms} start={zoom_start:.2f} end={zoom_end:.2f} center=auto reversible=false condition=true'],
            fade_out,
        ]

    # Utility functions
    def _delete_temporary_files(self, exiting=False):
        # Keeps the files of the pictures that Left can still go back to
        keep = set()
        if not exiting:
            for image, *_ in getattr(self, 'history', []):
                keep.add(image['local_path'])
                keep.add(image.get('background'))
            # The next picture may wait for minutes during a pause or while going back
            if isinstance(self.prefetch_result, tuple):
                keep.add(self.prefetch_result[0]['local_path'])
                keep.add(self.prefetch_result[0].get('background'))
        try:
            for file in TEMP_FOLDER.glob(f"*{IMMICH_TEMP_FILE_EXTENSION}"):
                # Young files belong to the picture that is being prepared in the background
                if str(file) not in keep and (exiting or file.stat().st_mtime < time.time() - 120):
                    file.unlink(missing_ok=True)
        except:
            pass

    def _set_prop(self, name, value):
        self.winid.setProperty('Screensaver.%s' % name, value)

    def _clear_prop(self, name):
        self.winid.clearProperty('Screensaver.%s' % name)

    def _exit(self):
        # exit when onScreensaverDeactivated gets called, or on a key in the picture frame
        if not self.closed:
            self.closed = True
            self.close()

# Picture frame keys (Kodi action ids)
KEYS_IGNORED = {0, 88, 89, 90, 91, 93, 94, 107, 203, 999}   # volume, mute, mouse move, reload keymaps, noop
KEYS_NEXT = {2, 14, 77}                  # Right, SkipNext, FastForward
KEYS_PREV = {1, 15, 78}                  # Left, SkipPrevious, Rewind
KEYS_PAUSE = {7, 12, 79, 229}            # OK, Pause, Play, PlayPause
KEYS_DELETE = {4, 80, 117}               # Down, Delete, ContextMenu (menu key)
KEYS_CLOSE = {10, 13, 92}                # PreviousMenu, Stop, Back
# Kodi also gives these to the player, even while this window is open
KEYS_PLAYER = {12, 13, 14, 15, 77, 78, 79, 229}

# Keys that Kodi would also give to the player (a paused video or music behind the frame).
# While the frame is open, a keymap for its own window id turns them into keys the player ignores.
KEYMAP_FILE = Path(xbmcvfs.translatePath('special://profile/keymaps/zz-immich-bilderrahmen.xml'))
KEYMAP_KEYS = {
    'remote': {'play': 'Select', 'pause': 'Select', 'stop': 'Back', 'skipplus': 'Right',
               'skipminus': 'Left', 'forward': 'Right', 'reverse': 'Left'},
    'keyboard': {'play_pause': 'Select', 'stop': 'Back',
                 'next_track': 'Right', 'prev_track': 'Left', 'space': 'Select'},
}

def keymap_on(window_id):
    if not 13000 <= window_id < 13100:
        log(f"Picture frame keymap skipped, unexpected window id {window_id}")
        return
    sections = ''.join(f'<{dev}>' + ''.join(f'<{k}>{a}</{k}>' for k, a in keys.items()) + f'</{dev}>'
                       for dev, keys in KEYMAP_KEYS.items())
    try:
        KEYMAP_FILE.parent.mkdir(parents=True, exist_ok=True)
        KEYMAP_FILE.write_text(f'<keymap><window{window_id}>{sections}</window{window_id}></keymap>\n', encoding='utf-8')
        xbmc.executebuiltin('Action(reloadkeymaps)')
    except Exception as e:
        log(f"Picture frame keymap failed: {e}")

def keymap_off():
    if KEYMAP_FILE.exists():
        KEYMAP_FILE.unlink(missing_ok=True)
        xbmc.executebuiltin('Action(reloadkeymaps)')

class ScreensaverAbortException(Exception):
    # Used to end the screensaver when a key is pressed
    pass

# Notify when screensaver is to stop
class MyMonitor(xbmc.Monitor):
    def __init__(self, *args, **kwargs):
        self.action = kwargs['action']

    def onScreensaverDeactivated(self):
        self.action()

    def onDPMSActivated(self):
        self.action()
