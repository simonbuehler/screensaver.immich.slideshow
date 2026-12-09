# Picture frame: starts the slideshow by itself when the remote has not been used for some minutes.
# Unlike a Kodi screensaver it gets the keys, so Left/Right/OK/Down work (see lib/screensaver.py).
import time
import xbmc
import xbmcaddon

from lib import screensaver

ADDON_ID = 'screensaver.immich.slideshow'
CWD = xbmcaddon.Addon(ADDON_ID).getAddonInfo('path')
RETRY_AFTER = 30 * 60     # after an end without a key (error, video started) wait for a key or this long


def may_start(addon):
    if not addon.getSettingBool('frame'):
        return False
    if xbmc.getGlobalIdleTime() < addon.getSettingInt('frameidle') * 60:
        return False
    if xbmc.getCondVisibility('Player.HasVideo'):
        if not xbmc.getCondVisibility('Player.Paused') or not addon.getSettingBool('framepaused'):
            return False
    # Not over a Kodi screensaver, an open input dialog or a progress dialog
    return not xbmc.getCondVisibility('System.ScreenSaverActive | System.HasActiveModalDialog')


def main():
    monitor = xbmc.Monitor()
    # Left over when Kodi stopped while the frame was open
    screensaver.keymap_off()
    blocked_since = None
    while not monitor.waitForAbort(5):
        if blocked_since is not None:
            if xbmc.getGlobalIdleTime() < 30 or time.monotonic() - blocked_since > RETRY_AFTER:
                blocked_since = None
            else:
                continue
        # New Addon object: changed settings count at once
        if not may_start(xbmcaddon.Addon(ADDON_ID)):
            continue
        # Lower layer than the screensaver window, so the code, confirm and notification dialogs show on top
        window = screensaver.Screensaver('screensaver.immich.frame.xml', CWD, 'default')
        window.frame = True
        window.doModal()
        del window
        if xbmc.getGlobalIdleTime() > 10:
            # Ended without a key: do not start again right away
            blocked_since = time.monotonic()


if __name__ == '__main__':
    main()
