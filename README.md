# Immich Slideshow for Kodi

**English** · [Deutsch](README.de.md)

A Kodi add-on that shows your [Immich](https://immich.app) pictures, one day at a time.
It runs as a normal screensaver, or as a **picture frame** that starts by itself and
listens to the remote: next, back, pause, and delete to the Immich trash.

Based on [smfontes/screensaver.immich.slideshow](https://github.com/smfontes/screensaver.immich.slideshow).

## Features

### Which pictures
- **Days, not single pictures**: a random day is chosen and a group of its pictures is
  shown in time order, so you see a whole event, not 1 random photo.
- **Fair choice of days**: every day has the same chance within its year, and years with
  very many pictures are damped, so a busy phone year does not take over.
- **Years ago today first**: pictures from today's date in earlier years come up first and
  then now and then, each day at most every 3 hours, with a "3 years ago today" label.
- **Fewer repeats**: shown days and pictures are remembered across starts (days for 7 days,
  every picture). A day whose pictures were all shown is skipped. Once everything was shown,
  the pictures shown longest ago come first.
- **Spread over the day**: pictures of a day are picked spread over its hours, and
  pictures taken within a minute of each other are thinned out.
- **Filters**: only favorites, only selected albums, tiny pictures and film strip scans left out.
- **Scanned slides**: an optional year before which dates are taken as estimates (see below).

### Picture frame
- Starts by itself after 1 to 60 minutes without a key press, also over a paused video.
- Remote control while it runs: next, previous, pause, delete, end (see the table below).
- **Delete with a code**: moves the picture to the Immich trash, where it can be restored
  for 30 days. The code is asked once per run.
- Keys are caught by a keymap of its own, so Play, Stop and Skip never reach a paused
  video in the background.
- A pause ends by itself after a set time, so a forgotten pause does not stop the frame.

### Display
- Date and time taken, in the language and format of Kodi's regional settings.
- Headline, caption, place, city and country from Immich and the picture file.
- Names of the people Immich recognised in the picture.
- Clock, music info while audio plays, dim level, album name.
- Blurred background instead of black bars, smooth crossfades.
- Ken Burns effect, panning across panoramas, faster burst pictures.

### Quality and speed
- Originals are scaled to the real screen size (also 4K) with high quality (Lanczos,
  JPEG quality 95) in the background, before they fade in. No flicker and no half-loaded
  pictures, even with large originals.
- Downloads are kept in RAM (`/dev/shm`) when possible. Only settings and the lists of
  shown days and pictures are written to disk.

### Languages
- English and German, chosen by Kodi's language setting.

## Install

1. Download this repository as a zip (Code → Download ZIP).
2. In Kodi: Settings → Add-ons → Install from zip file. Allow unknown sources if asked.
   Kodi installs the needed modules (`iptcinfo3`, `dateutil`, `requests`) from its repository.
3. The add-on uses Pillow for scaling. LibreELEC ships it; on a desktop Linux install
   `python3-pil`.

## Setup

1. In Immich, open the user settings → API Keys and create a key with these permissions:
   `asset.read`, `asset.view`, `asset.download`, `album.read`. Add `asset.delete` if you
   want to delete from the picture frame.
2. In the add-on settings, enter the Immich URL (with `http://` or `https://`) and the key.
3. Choose one way to run it:
   - **Screensaver**: Settings → Interface → Screensaver → Immich Slideshow.
   - **Picture frame**: turn on "Picture frame mode" in the add-on settings and set the
     Kodi screensaver to "None".

## Remote keys in the picture frame

| Key | Action |
| --- | --- |
| Right, Skip forward | next picture |
| Left, Skip back | previous picture, shown again at once |
| OK, Play/Pause, Space | pause and resume ("❚❚ Pause" top right) |
| Down, Menu, Delete | move the picture to the Immich trash (asks for the code) |
| Back, Stop, Esc | end the picture frame |
| Volume, Mute | work as usual, the frame keeps running |
| any other key | ends the frame (can be turned off) |

A running video always ends the picture frame. If it ends without a key press, for
example after an Immich error, it waits for the next key press or 30 minutes before it
starts again.

## Settings

| Category | Setting | Default |
| --- | --- | --- |
| Basic | Immich URL, API key | |
| | Seconds per picture | 10 |
| | Most pictures from one day (0 = all) | 10 |
| | Dim level | 0 % |
| Display | Date and time, picture texts and place, music info, clock | off |
| | Faster burst pictures, panorama panning, Ken Burns | off |
| | Only favorites, only albums, album name | off |
| | Use Immich previews instead of originals | off |
| | Dates before this year are estimates (0 = off) | 0 |
| Advanced | Read dates directly from the Immich database | off |
| Picture frame | Picture frame mode | off |
| | Start after minutes without a key | 3 |
| | Also over a paused video | on |
| | Other keys end the picture frame | on |
| | Pause ends by itself after minutes (0 = never) | 15 |
| | Pictures kept for going back | 50 |
| | Storage for going back (MB) | 200 |
| | Code for deleting pictures (empty = off) | |

### Scanned slides and estimated dates

Old slides and prints often get a guessed date when they are scanned. Set "Dates before
this year are estimates" to the year your exact dates start, for example 2000. Pictures
before that year then:
- get a fixed 10 % of the days picked (outside "years ago today"), because their few guessed
  days hold many pictures each,
- do not come up as "years ago today",
- show only month and year when the day is the 15th (a common guess for "some time that month"),
- are not thinned out by their time, since a guessed time says nothing about similar pictures.

## Files

| What | Where |
| --- | --- |
| Settings, selected albums | `userdata/addon_data/screensaver.immich.slideshow/` |
| List of days (rebuilt weekly) | same folder, `days.json` |
| Shown days and pictures | same folder, `shown.json` |
| Downloaded pictures | `/dev/shm/screensaver.immich.slideshow/`, else the add-on data folder; removed when the show ends |

## License

GPL-2.0-only, like the original add-on.
