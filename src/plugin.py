# Copyright (C) 2018-2026 by xcentaurix
# License: GNU General Public License v3.0
#
# The python files of this plugin (src/<dir>/<file>.py, installed to the plugin directory, the skin excepted) replace files of
# enigma2 (<dir>/<file>.py of /usr/lib/enigma2/python) while this skin is the primary skin of the box. They are put in place when the
# user selects the skin and the originals are put back when another skin is selected: the skin selector writes
# config.skin.primary_skin before it reloads the skin or restarts the GUI, so the files are there when enigma2 imports them again.
#
# PyReplace (see there for the rules) puts the files in place and the originals back. It saves the original of a file only if the file is not the
# one that it has put in place itself, so a file that enigma2 has updated in the meantime is never replaced by an old original. The originals are
# put back when the plugin is removed while the skin is active (the prerm), and the state is in /usr/share/enigma2/<plugin>/state.json.
#
# The menus of this skin are grids: when the skin is selected the setting "Menu style" (config.usage.menu_style) is set to "horizontal", and
# when another skin is selected it is put back to what it was (syncMenuStyle). What it was is kept in config.plugins.materialskincockpit.menu_style_before
# while the skin is active; the setting can be changed in between, that choice is left alone until the skin is deselected.
# If the plugin is removed while its skin is the primary skin the setting is put back when enigma2 ends (autoStart): the prerm cannot do it,
# enigma2 has its settings in memory and writes the file when it ends. It ends with the settings written and then calls the plugins that are
# still in its list with reason 1 (StartEnigma, plugins.shutdown()), so they are written once more there.

from os.path import dirname, isfile, join

from Plugins.Plugin import PluginDescriptor
from Components.config import config, configfile, ConfigText
from .Debug import logger
from . import _
from .PyReplace import sync, restore
from .Version import PLUGIN, VERSION


GRID = "horizontal"  # config.usage.menu_style: "standard" (the lists) or "horizontal" (the grids of the skin)

settings = getattr(config.plugins, PLUGIN.lower())  # made by Debug.py
settings.menu_style_before = ConfigText(default="", fixed_size=False)  # "Menu style" before the skin set it to GRID; empty: the skin has not


def isSkinActive():
    return dirname(config.skin.primary_skin.value) == PLUGIN


def syncMenuStyle(active=None):
    """The menus are grids while this skin is the primary skin, and the setting is what it was before otherwise. The first time the skin is
    seen active (the value before is empty) is its activation: the setting is kept and set to GRID; later the choice of the user is left alone.
    *active* is None for "look at the primary skin"; False says that the skin is gone (see autoStart)."""
    style = getattr(config.usage, "menu_style", None)  # only OpenViX has it
    if style is None:
        return
    before = settings.menu_style_before
    if isSkinActive() if active is None else active:
        if before.value:
            return
        before.value = style.value
        before.save()
        if style.value != GRID:
            style.value = GRID
            style.save()
            logger.info("menu style: grid (was %s)", before.value)
        configfile.save()
    elif before.value:
        style.value = before.value
        style.save()
        logger.info("menu style: %s again", before.value)
        before.value = ""
        before.save()
        configfile.save()


def syncPYs():
    """The files of the plugin are in place while the skin is the primary skin, the originals are otherwise."""
    if isSkinActive():
        sync()
    else:
        restore()


SKIN_FILE = join("/usr/share/enigma2", PLUGIN, "skin.xml")


def autoStart(reason, **__kwargs):
    """Reason 1 is the end of enigma2. If the skin is gone then (the plugin was removed while enigma2 was running) the menu style is put back
    in the memory of enigma2 and the settings are written again, after enigma2 has written them with the style of the skin."""
    if reason == 1 and not isfile(SKIN_FILE):
        syncMenuStyle(False)


def onSkinSelected(_configElement=None):
    syncPYs()
    syncMenuStyle()
    try:
        from .CardList import syncRepeatKeys  # pylint: disable=import-outside-toplevel
        syncRepeatKeys()
    except Exception:  # pylint: disable=broad-except
        logger.exception("the keys of the genres are not set")


def openSetup(session, **__):
    from .MaterialSkinSetup import MaterialSkinSetup  # pylint: disable=import-outside-toplevel
    session.open(MaterialSkinSetup)


# The place of the entries in their menus: the lower the weight, the higher up. The entries of menu.xml of enigma2 come first among equal weights, a
# plugin's after them. In MENU > Setup: 1 Audio & Video, 2 Tuners & Scanning, 3 EPG, 4 User Interface, 5 Network, 7 Common Interface, 8 Softcam, 10 Storage,
# 11 Recordings, 12 Time, 55 HDMI-CEC, 98 System; so -1 puts the menu of the skin first (not 0: Screens.Menu takes a weight of 0 for none and uses 50).
SETUP_MENU_WEIGHT = -1
SYSTEM_MENU_WEIGHT = 60


def openMenu(session, **kwargs):
    from .SkinMenu import openMenu as open_  # pylint: disable=import-outside-toplevel
    open_(session, **kwargs)


def menuHookDvb(menuid, **__):
    """MENU > Setup has a menu of its own (see SkinMenu) with the channel lists. It has its own hook: the description of an entry is the one of
    the plugin descriptor that gives it."""
    if menuid == "setup" and isSkinActive():
        return [(_("DVB Channels"), openMenu, "materialskincockpit_menu", SETUP_MENU_WEIGHT)]
    return []


def menuHook(menuid, **__):
    """The setup of the skin is in MENU > System, while the skin is the primary skin."""
    if menuid == "system" and isSkinActive():
        return [(_("Material skin setup"), openSetup, "materialskincockpit_setup", SYSTEM_MENU_WEIGHT)]
    return []


def menuHookEntry(entry):
    """The hook of one selection of the menu of the channel lists (its own descriptor: the menu shows the description of the descriptor)."""
    def hook(menuid, **__):
        return [entry[:4]] if menuid == "materialskincockpit_menu" and isSkinActive() else []
    return hook


def Plugins(**__):
    logger.info("  +++ Version: %s starts...", VERSION)
    syncPYs()  # what the skin selector may not have done (an update of the plugin, the skin set by hand)
    syncMenuStyle()
    try:  # the channel list as a row of cards (see CardList)
        from .CardList import install, syncChannelList, syncRepeatKeys  # pylint: disable=import-outside-toplevel
        install()
        syncChannelList()
        syncRepeatKeys()
    except Exception:  # pylint: disable=broad-except
        logger.exception("CardList not installed")
    try:  # the popups of the ChoiceBox stay in the middle of the screen (see Popup)
        from .Popup import install as installPopup  # pylint: disable=import-outside-toplevel
        installPopup()
    except Exception:  # pylint: disable=broad-except
        logger.exception("Popup not installed")
    try:  # the colour keys of the main menu (see ColorButtons)
        from .ColorButtons import install as installColorButtons  # pylint: disable=import-outside-toplevel
        installColorButtons()
    except Exception:  # pylint: disable=broad-except
        logger.exception("ColorButtons not installed")
    # the skin selector writes the setting before it reloads the skin or restarts the GUI
    config.skin.primary_skin.addNotifier(onSkinSelected, initial_call=False)
    from .SkinMenu import entries  # pylint: disable=import-outside-toplevel
    selections = [PluginDescriptor(name=entry[0], description=entry[4], where=PluginDescriptor.WHERE_MENU, fnc=menuHookEntry(entry)) for entry in entries()]
    return selections + [
        PluginDescriptor(where=PluginDescriptor.WHERE_AUTOSTART, fnc=autoStart),
        PluginDescriptor(name=_("Material skin setup"), description=_("The channel selection and the other settings of the skin"), where=PluginDescriptor.WHERE_PLUGINMENU, icon="plugin.png", fnc=openSetup),
        PluginDescriptor(name=_("DVB Channels"), description=_("Configure DVB channel bouquets"), where=PluginDescriptor.WHERE_MENU, fnc=menuHookDvb),
        PluginDescriptor(name=_("Material skin setup"), where=PluginDescriptor.WHERE_MENU, fnc=menuHook),
    ]
