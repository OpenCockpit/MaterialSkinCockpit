# Copyright (C) 2018-2026 by xcentaurix
# License: GNU General Public License v3.0

# A menu of its own in MENU > Setup: "DVB Channels" with a few selections under it. enigma2 builds a menu from a node of menu.xml; here the node
# is made in place (an element without items), and the selections are given by the WHERE_MENU hook like those of any plugin for the menu with
# the key MENU_KEY (Screens.Menu.createMenuList asks the plugins for the items of every menu), so other plugins can add theirs too. The menu
# shows the description of the plugin descriptor of an item, so each selection has a descriptor of its own.
#
# A selection is a function of enigma2, called with the session: the entries of entries(), (text, function, key, weight) with the function
# (session, **kwargs). Add a selection with one entry there; setup(id) opens a screen of Screens.Setup (the ids of setup.xml), screen(module,
# class) a screen of enigma2 by name.

from xml.etree.ElementTree import Element

from enigma import eServiceCenter, eServiceReference
from Components.config import config
from Screens.MessageBox import MessageBox
from Screens.Menu import Menu
from Screens.Setup import Setup

from . import _

MENU_KEY = "materialskincockpit_menu"
LAST_SCANNED = '1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "userbouquet.LastScanned.tv" ORDER BY bouquet'  # the bouquet that enigma2 makes of the services of the last scan


def setup(setupId):
    """The selection that opens the settings of enigma2 with this id (setup.xml)."""
    def open_(session, **__):
        session.open(Setup, setupId)
    return open_


def screen(module, className):
    """The selection that opens the screen className of the module Screens.<module>."""
    def open_(session, **__):
        session.open(getattr(__import__(f"Screens.{module}", fromlist=[className]), className))
    return open_


def savedRoots():
    """The settings with the saved root of the channel list (the bouquet it opens with), TV and radio, and their values."""
    return [(entry, entry.value) for entry in (config.tv.lastroot, config.radio.lastroot)]


def restoreRoots(servicelist, roots):
    """The channel list has the root of before again, and the saved root is the one of before: a list of the menu changes nothing of it."""
    for entry, value in roots:
        if entry.value != value:
            entry.value = value
            entry.save()
    servicelist.restoreRoot()
    servicelist.startRoot = None
    playing = eServiceReference(servicelist.lastservice.value)
    if playing.valid():
        servicelist.setCurrentSelection(playing)  # selected if the bouquet has it


def channelList(show):
    """The selection that opens the channel list of the info bar (the one of the zap keys) with show(servicelist) done first: showAllServices,
    showSatellites and showProviders are what the red, green and yellow keys of the channel list call, the info bar does the same for its
    satellites key (InfoBarChannelSelection.openSatellites). The menus stay below it; when a channel has been zapped to they are closed, so that
    the picture is there, else (Exit) the menu is there again. show may return a text: the channel list is not opened, the text is shown.
    The list is for this one time: when it is closed, the channel list has its bouquet of before again, also after a zap."""
    def open_(session, close=None, **__):
        from Screens.InfoBar import InfoBar  # pylint: disable=import-outside-toplevel
        infoBar = InfoBar.instance
        servicelist = infoBar and infoBar.servicelist
        if not servicelist:
            return
        playing = session.nav.getCurrentlyPlayingServiceOrGroup()
        roots = savedRoots()
        problem = show(servicelist)
        if problem:
            session.open(MessageBox, problem, MessageBox.TYPE_INFO, timeout=5)
            return
        session.execDialog(servicelist)
        menu = getattr(close, "__self__", None)  # the menu that called us: it is the one that gets the focus when the channel list is closed
        if menu is not None:
            def afterList():
                menu.onShown.remove(afterList)
                restoreRoots(servicelist, roots)
                if session.nav.getCurrentlyPlayingServiceOrGroup() != playing:
                    close(True)
            menu.onShown.append(afterList)  # not onExecBegin: the menu is not execing there yet, its close would only be kept for the next time
    return open_


def showLastScanned(servicelist):
    """The channel list shows the bouquet of the last scan (TV). It returns a text if there is no such bouquet."""
    from Screens.ChannelSelection import MODE_TV  # pylint: disable=import-outside-toplevel
    bouquet = eServiceReference(LAST_SCANNED)
    if eServiceCenter.getInstance().list(bouquet) is None:
        return _("There is no bouquet of the last scan.")
    if getattr(servicelist, "mode", MODE_TV) != MODE_TV:
        servicelist.setModeTv()
    servicelist.enterUserbouquet(bouquet, save_root=False)
    return None


def entries():
    """(text, function, key, weight, description) of the selections, in the order of the weights: the keys of the channel list (red, green, yellow), the last scan.
    The description is the one of the plugin descriptor that gives the selection (plugin.py makes one for each)."""
    return [
        (_("All Channels"), channelList(lambda servicelist: servicelist.showAllServices()), "materialskincockpit_all_channels", 1,
         _("Select channel from all channels view")),
        (_("Satellites"), channelList(lambda servicelist: servicelist.showSatellites()), "materialskincockpit_satellites", 2,
         _("Select channel from satellites view")),
        (_("Providers"), channelList(lambda servicelist: servicelist.showProviders()), "materialskincockpit_providers", 3,
         _("Select channel from providers view")),
        (_("LastScanned"), channelList(showLastScanned), "materialskincockpit_last_scanned", 4,
         _("Select channel from LastScanned view")),
    ]


def openMenu(session, close=None, **__):
    """The entry of MENU > Setup: opens the menu, like Screens.Menu opens one of menu.xml. A close of all menus (the MENU key) goes on to the one under it."""
    node = Element("menu", key=MENU_KEY, text=_("DVB Channels"))

    def closed(*result):
        if close is not None and result and result[0]:
            close(True)

    session.openWithCallback(closed, Menu, node)
