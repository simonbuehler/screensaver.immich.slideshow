# screensaver.immich.slideshow

## Kodi Screensaver that displays a slideshow of pictures from immich.

This Program uses the immich api to retrieve images from immich.
Pictures are selected from immich that were all taken on the same date.
A group of pictures from that date are displayed.
Another date is chosen, and another group of pictures are displayed, etc.
It is kind of like 'memories', except that it chooses random dates, not
dates from previous years that are the same date as today.

### Additional features:

1. You can choose to have some information from each picture displayed on each slide.
    * The image date and time
    * Image tags if they occur in the image file:
        - Headline
        - Caption
        - Sublocation
        - City
        - State/Province
        - Country

        Many of my pictures contain a caption along with a headline. I also add a sublocation to the location information. These two pieces of information are read directly from the image file. Also, if the file has different info than that returned by immich, the file information overrides the information from immich. (Sometimes, the location information that I have added to the file is more accurate than that used by immich)
2. You can choose to have the current time displayed on each slide.
3. You can choose to have information about currently playing music displayed on each slide.
4. Slides can be displayed dimmed.
5. If pictures are taken in "burst mode" with a camera, then you may have dozens of pictures, with multiple occuring in the same second, that look almost identical. This makes for a very boring slideshow if each slide is shown for a few seconds. When there are many pictures taken very close together in time, you can select to have the slideshow speed up for those slides, so that there is much less time  between "burst mode" images. If you choose not to use this feature, then, if there are many slides taken within the same second, only the first and last slides of the group will be shown.
6. For panoramic slides, there is the option to pan across the slide from end to end, rather than showing the entire slide.
7. There is the option to turn on "Ken Burns" mode for slides
8. There is the option to only display images that are marked as a favorite in immich (by the user that the API key belongs to). If no images are marked as favorites, the option is ignored.
9. There is the option to only show slides from selected albums.
10. There is the option to use preview for image types that are not compatible with Kodi. This uses Immich's previews (jpegs) to display the images.
11. There is the option to randomly choose from a list of unique picture dates, rather than choosing a random picture to get a date for the image group. This allows each date to be chosen with the same probability, rather than dates with more pictures being chosen more frequently. Requires you to set up direct access to the immich database.

## Picture frame mode (added in this fork)

A Kodi screensaver cannot be controlled: the first key press only wakes Kodi up.
The picture frame mode runs the same slideshow as a normal window that a small
background service opens when the remote has not been used for a while. The remote
then controls the show:

| Key | Action |
| --- | --- |
| Right / Skip forward | next picture |
| Left / Skip back | previous picture (kept pictures show again at once) |
| OK / Play / Pause / Space | pause and resume, "❚❚ Pause" shows top right |
| Down / Menu / Delete | move the picture to the Immich trash (asks for a code) |
| Back / Stop / Exit | end the picture frame |
| Volume / Mute | work as usual and never end the show |

While the picture frame is open, a keymap for its window is loaded, so Play, Stop
and Skip do not reach a paused video in the background. It is removed again when
the show ends.

Settings in the new "Picture frame" category:

* **Picture frame mode** on or off. Set the Kodi screensaver to "None" when this is on.
* **Start after minutes without a key** (1 to 60).
* **Also over a paused video**: a running video always ends the show.
* **Other keys end the picture frame**.
* **Pause ends by itself after minutes** (0 = never), so a forgotten pause does not stop the show for good.
* **Pictures kept for going back** and **Storage for going back (MB)** limit how much is kept.
* **Code for deleting pictures**: numbers only, asked once each time the picture frame runs.
  Empty means deleting is off. The API key needs the `asset.delete` permission in Immich.
  Deleted pictures go to the Immich trash and can be restored there for 30 days.

If the show ends without a key press (for example after an Immich error), the service waits
for the next key press or 30 minutes before it opens the picture frame again.

## Other changes in this fork

* **Memories first**: pictures taken on today's day and month in earlier years (from 2000 on)
  are shown with priority, each such day at most every 3 hours. Older scanned slides do not
  count as memories.
* **Fewer repeats**: shown days and pictures are remembered across starts in `shown.json`
  (the last 500 days and 10000 pictures). A day whose pictures were all shown is skipped.
* **No flicker**: the next picture is downloaded in the background, scaled to the real screen
  size with high quality (Lanczos, JPEG quality 95) and loaded before it fades in. Originals
  can be used without long loading times, also on 4K screens.
* **Downloads in RAM**: pictures are kept in `/dev/shm` when it is writable, otherwise in the
  add-on data folder. Only settings and the lists of shown days and pictures are written to disk.
* **German texts** for all settings.
