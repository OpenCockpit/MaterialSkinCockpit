# Copyright (C) 2018-2027 by xcentaurix
# License: GNU General Public License v3.0
#
# The channel list as a row of cards: the template "cards" of the skin (servicelisttemplates.yml), a list that scrolls
# sideways. enigma2 draws it by itself, the plugin does these things for it:
#
# - Zapping. A sideways listbox takes moveUp / moveDown for "previous / next page". ServiceList.moveUp() / moveDown() are
#   what CH+ / CH- and the change of the bouquet use, so in a sideways list they move by one entry (patchList).
# - The screen. The cards need the screen "ChannelSelectionCards" of the skin; the channel lists get it while the list is
#   a sideways one (patchScreen). The question of the record key ("Record now / Record next") is a dialog of this skin that covers the
#   screen; enigma2 moves it to the right edge of the list, where a column list has its space, so it is put back at 0,0 (patchScreen).
# - The keys of the info bar. With a sideways design LEFT / RIGHT open the channel list (they move in the cards), also while the list is a column
#   list; UP / DOWN zap to the previous / next channel (patchInfoBar).
# - The setting. "Channel selection" of the setup of the skin (MaterialSkinSetup.py) is declared here; enigma2's "Channel list design"
#   follows it (syncChannelList).
# - The classic list. Only the favourites (the blue key: the bouquets and what is in them) are cards. All, Satellites and Providers (red,
#   green, yellow) are long lists of folders and services, which are no cards: while the list is not in a bouquet, the same list widget
#   is a column list with the template "channels" of the skin, in the rectangle that the parameter CxChannelClassicList gives, and the texts of the
#   selected service above the cards are hidden (patchTemplatedList). The column list is on a surface of its own (no fade): the source "classicList" of
#   the screen says when (patchScreen adds it). The column list has its page indicator under it, and around it the layout of the settings: the path
#   to the list in the standard header of the windows, the selected entry large at the right of the list and what the view is for under it (the sources listPath, listChannel, listDetails and
#   listHelp, updateListTexts): all shown with that list only. The colour keys are not in the key bar of the cards.
# - The rows above the cards. The bouquets (the source "bouquets", with a bouquet that has others next to it) and the genres (the source "genres": "All"
#   and the markers of the bouquet; the cards are the services of the selected one) are hidden: UP / DOWN show the bouquets, NEXT / PREVIOUS the genres
#   (the first key only shows the row, the next ones change the bouquet or the genre), LEFT / RIGHT hide them again (setBars, hideBars). UP / DOWN
#   (syncBouquets, changeBouquet) go to the other bouquets, NEXT / PREVIOUS (syncGenres, applyGenre) fill the list with the services of the genre.
# - The last channel. The genre and the channel of the last zap are kept for each bouquet (rememberZap, in lastselection.json)
#   and are the selection when the bouquet is opened again (restoreLast).
#
# CinemaSkinCockpit has the same list for its skin, and both plugins can be installed: each one patches enigma2 on top of the other, whichever
# enigma2 loads first. So the patches of this one leave everything as it is while its skin is not the primary skin, and what it puts into the
# classes of enigma2 has names of its own (isMaterialCardListInstalled, showCardTexts).

from json import dump, load
from os import makedirs, replace
from os.path import dirname, join

from enigma import eDVBDB, eListbox, ePoint, eServiceCenter, eServiceReference, eSize, iServiceInformation
from Tools.BoundFunction import boundFunction

from Components.ActionMap import ActionMap
from Components.Sources.Boolean import Boolean
from Components.Sources.List import List
from Components.Sources.StaticText import StaticText
from Components.config import config, configfile, ConfigSelection, ConfigText, ConfigYesNo
import skin
from . import _
from .Debug import logger
from .Version import PLUGIN

SCREEN = "ChannelSelectionCards"
# the classes of Screens.ChannelSelection that show a channel list
SCREEN_CLASSES = ("ChannelSelection", "ChannelSelectionRadio", "PiPZapSelection", "SimpleChannelSelection")
CLASSIC = "classic"
CARDS = "cards"
TEMPLATES = {CARDS: "cards", CLASSIC: "single"}  # "Channel selection" -> the template of the skin

settings = getattr(config.plugins, PLUGIN.lower())
settings.channel_selection = ConfigSelection(default=CLASSIC, choices=[(CLASSIC, _("Classic list")), (CARDS, _("Cards"))])
settings.channel_list_applied = ConfigText(default="", fixed_size=False)  # the "Channel selection" that enigma2 has been set to
settings.channel_numbers_applied = ConfigYesNo(default=False)  # the numbering has been set for the cards (syncChannelNumbers)


STATE_FILE = f"/etc/enigma2/{PLUGIN}/lastselection.json"
_state = None


def selectionState():
    """The last genre and channel of each bouquet: the string of the bouquet -> {"genre": the string of the marker ("" for All), "channel": the string of the service}."""
    global _state  # pylint: disable=global-statement
    if _state is None:
        try:
            with open(STATE_FILE, encoding="utf-8") as fd:
                _state = load(fd)
        except (OSError, ValueError):
            _state = {}
        if not isinstance(_state, dict):
            _state = {}
    return _state


def writeSelectionState():
    """Writes the file, a new one that replaces the old one (a power failure does not leave half of it)."""
    try:
        makedirs(dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE + ".tmp", "w", encoding="utf-8") as fd:
            dump(selectionState(), fd)
        replace(STATE_FILE + ".tmp", STATE_FILE)
    except OSError as err:
        logger.error("%s not written: %r", STATE_FILE, err)


def isSkinActive():
    return dirname(config.skin.primary_skin.value) == PLUGIN


def syncChannelNumbers():
    """The number on a card is the position in the bouquet only with the numbering that starts at 1 in every bouquet
    (config.usage.alternative_number_mode), and it is shown only if enigma2 shows channel numbers. Both are set once, the first time the
    cards are the design of the channel lists; the user can change them afterwards, that choice is left alone."""
    if settings.channel_numbers_applied.value:
        return
    for key in ("alternative_number_mode", "show_channel_numbers_in_servicelist"):
        item = getattr(config.usage, key, None)
        if item is not None and not item.value:
            item.value = True
            item.save()
    settings.channel_numbers_applied.value = True
    settings.channel_numbers_applied.save()
    configfile.save()
    logger.info("channel numbers: numbering per bouquet, shown")


def syncChannelList():
    """enigma2's "Channel list design" (config.usage.servicelist_template) is set to the template of "Channel selection" when
    that setting has changed. In between the user can choose any design in the settings of enigma2, that choice is left alone; so
    is the design that there is while the cards have never been chosen. With the cards the numbering of the channels is set too
    (syncChannelNumbers)."""
    design = getattr(config.usage, "servicelist_template", None)  # only an enigma2 with list templates has it
    if design is None or not isSkinActive():
        return
    wanted = settings.channel_selection.value
    if wanted == CARDS and design.value == TEMPLATES[CARDS]:
        syncChannelNumbers()
    if settings.channel_list_applied.value == wanted:
        return
    if not settings.channel_list_applied.value and wanted != CARDS:
        settings.channel_list_applied.value = wanted  # the first time: nothing to change
        settings.channel_list_applied.save()
        configfile.save()
        return
    name = TEMPLATES[wanted]
    if name not in list(design.choices):  # the choices are the templates of the skin that is loaded
        return
    design.value = name
    design.save()
    settings.channel_list_applied.value = wanted
    settings.channel_list_applied.save()
    configfile.save()
    logger.info("channel list design: %s", name)
    if wanted == CARDS:
        syncChannelNumbers()


def isSideways():
    """The channel lists scroll sideways: the design that is selected is a horizontal template of this skin."""
    design = getattr(config.usage, "servicelist_template", None)
    if design is None or not isSkinActive():
        return False
    return skin.serviceListTemplates["templates"].get(design.value, {}).get("layout") == "horizontal"


CLASSIC_TEMPLATE = "channels"  # the template of the column list in servicelisttemplates.yml (if the skin has none: the one of the setting "two lines")
CLASSIC_LIST = (122, 146, 1000, 728)  # the rectangle of the classic list, if the skin has no parameter CxChannelClassicList


def classicRect():
    value = skin.parameters.get("CxChannelClassicList")
    return tuple(int(v) for v in value) if value and len(value) == 4 else CLASSIC_LIST


CLASSIC_KEYS = (122, 978, 1676, 36)  # the key bar while the column list is shown, if the skin has no parameter CxChannelClassicKeys


def classicKeys():
    value = skin.parameters.get("CxChannelClassicKeys")
    return tuple(int(v) for v in value) if value and len(value) == 4 else CLASSIC_KEYS


def sourceOf(element):
    """The source at the start of the chain of a renderer: renderer -> converters -> source."""
    for _count in range(10):
        following = getattr(element, "source", None)
        if following is None:
            break
        element = following
    return element


def keepHidden(renderer):
    """The converter of a progress bar (EventTime) shows the bar again whenever the event changes: it is hidden again while showTexts() says so."""
    converter = getattr(renderer, "source", None)
    if not getattr(converter, "isProgress", False) or getattr(converter, "keptHidden", False):
        return
    original = converter.changed

    def changed(what):
        original(what)
        if renderer.hiddenByList and renderer.instance is not None:
            renderer.instance.hide()

    converter.changed = changed
    converter.keptHidden = True


def showTexts(screen, name, visible):
    """Shows or hides what of the screen has the source of this name."""
    try:
        source = screen[name]
    except (KeyError, TypeError):
        return
    for renderer in getattr(screen, "renderer", []):
        instance = getattr(renderer, "instance", None)
        if instance is not None and sourceOf(renderer) is source:
            renderer.hiddenByList = not visible
            keepHidden(renderer)
            if visible:
                instance.show()
            else:
                instance.hide()


def showPager(screen, visible):
    """The page indicator under the column list (an addon of the screen that follows the list): the cards have no pages."""
    try:
        channelList = screen["list"]
    except (KeyError, TypeError):
        return
    for key in list(screen):  # an addon of the skin is a component of the screen, named after its class and connection
        addon = screen[key]
        if type(addon).__name__ == "Pager" and getattr(addon, "source", None) is channelList:
            addon.visible = visible


def showScreenHeader(screen, visible):
    """The standard header of the windows (the addon ScreenHeader of the overlay of the skin: image, title and path) is for the column list; the cards have the
    title in the line above the event."""
    for key in list(screen):
        addon = screen[key]
        if type(addon).__name__ == "ScreenHeader":
            addon.visible = visible


CLASSIC_CLOCK_WIDTH = 120  # the width of the clock of the standard header (cards_header_clock_width of the skin); the clock of the top bar of the cards is wider


def showClocks(screen, classic):
    """The column list has the clock of the standard header of the windows, the cards the one of their top bar: both have the source of the time, the one
    of the header is told by its width."""
    try:
        clock = screen.getRelatedScreen("global")["CurrentTime"]
    except (KeyError, TypeError, AttributeError):
        return
    for renderer in getattr(screen, "renderer", []):
        instance = getattr(renderer, "instance", None)
        if instance is not None and sourceOf(renderer) is clock:
            if (instance.size().width() == CLASSIC_CLOCK_WIDTH) == classic:
                instance.show()
            else:
                instance.hide()


def placeKeyBar(screen, classic):
    """The key bar is where the large window has it while the column list is shown (the window of that list), else where the frame of the cards has it."""
    for key in list(screen):
        addon = screen[key]
        if type(addon).__name__ != "ScreenButtonsBar" or addon.instance is None:
            continue
        if not hasattr(addon, "cardsKeyGeometry"):
            position, size = addon.instance.position(), addon.instance.size()
            addon.cardsKeyGeometry = (position.x(), position.y(), size.width(), size.height())
        x, y, width, height = classicKeys() if classic else addon.cardsKeyGeometry
        addon.instance.move(ePoint(x, y))
        addon.instance.resize(eSize(width, height))


def showColorKeys(screen, visible):
    """The colour keys in the key bar of the screen (the sources key_red ... key_blue, which the bar of the skin shows when they are visible and have a text):
    the cards do not show them, the keys do their work all the same, and the same functions are in MENU > Setup > DVB Channels."""
    for name in ("key_red", "key_green", "key_yellow", "key_blue"):
        try:
            screen[name].visible = visible
        except (KeyError, TypeError, AttributeError):
            pass
    for key in list(screen):
        addon = screen[key]
        if type(addon).__name__ == "ScreenButtonsBar":
            addon.constructButtonSequence()


def inBouquet(root):
    """The root is a bouquet with services in it (not the list of the bouquets, not All, a satellite or a provider)."""
    path = root.getPath() if root is not None else ""
    return "FROM BOUQUET" in path and 'FROM BOUQUET "bouquets.' not in path


def disableRowKeys(screen):
    """The rows of bouquets and genres only show a selection that the plugin sets: their listboxes take no keys of their own, else LEFT / RIGHT,
    which move in the cards, would move in these rows too."""
    rows = []
    for name in ("bouquets", "genres"):
        try:
            rows.append(screen[name])
        except (KeyError, TypeError):
            pass
    for renderer in getattr(screen, "renderer", []):
        instance = getattr(renderer, "instance", None)
        if instance is not None and sourceOf(renderer) in rows:
            instance.allowNativeKeys(False)


def isLastScanned(ref):
    """The bouquet that the channel scan of enigma2 writes: it is not in the row of bouquets."""
    return ref is not None and "userbouquet.LastScanned." in ref.getPath()


def syncBouquets(screen, root):
    """The row of bouquets above the cards, where the row of genres is (the source "bouquets" of the screen): the bouquets of the list, the one that the list shows
    is selected. It is shown with the cards of a bouquet that has others next to it; for the other roots it is hidden (UP and DOWN are the keys of the list then)."""
    try:
        row = screen["bouquets"]
    except (KeyError, TypeError):
        return
    available = False
    if isSideways() and inBouquet(root):
        bouquets = [(name, ref) for name, ref in screen.getBouquetList() or [] if not isLastScanned(ref)]
        index = next((i for i, (_name, ref) in enumerate(bouquets) if ref == root), -1)
        if len(bouquets) > 1 and index >= 0:
            names = [(name,) for name, _ref in bouquets]
            if names != getattr(screen, "bouquetNames", None):
                screen.bouquetNames = names
                row.setList(names)
            row.index = index
            available = True
    screen.bouquetsAvailable = available
    screen.bouquetsShown = available and getattr(screen, "bouquetsOpen", False)
    showTexts(screen, "bouquets", screen.bouquetsShown)


def genreMarkers(refs):
    """The markers of a bouquet that are genres: the ones with a name (not the numbered markers that only restart the numbering)."""
    return [ref for ref in refs if ref.flags & eServiceReference.isMarker and not ref.flags & (eServiceReference.isNumberedMarker | eServiceReference.isInvisible)]


def numberServices(refs):
    """A service without a channel number (a stream, a service of a plugin; a bouquet of enigma2 numbers its services, other lists do not) gets its
    position among the services of the list as its number. True if one has been numbered."""
    count, numbered = 0, False
    for ref in refs:
        if not ref.flags & (eServiceReference.isMarker | eServiceReference.isDirectory):
            count += 1
            if ref.getChannelNum() == 0:
                ref.setChannelNum(count)
                numbered = True
    return numbered


def fillList(screen, refs):
    """The services list shows these services (what the list of enigma2 shows for the root of the screen, with the numbers of numberServices, or a section of it)."""
    servicelist = screen.servicelist
    content = servicelist.l
    content.setRoot(servicelist.getRoot(), True)  # an empty list with this root
    for ref in refs:
        content.addService(ref, False)
    content.FillFinished()
    content.invalidateRows()  # the rows that are kept have the numbers of before


def syncGenres(screen, root, keep=False):
    """The services of a bouquet are numbered where they have no number (numberServices), and the row of genres above the cards (the source "genres" of the
    screen) has "All" and the markers of the bouquet: the services of the section of the selected one only are in the list below (applyGenre). The row
    is available for a bouquet that has markers; a new root shows all services (keep: the root is the same one, the services and the genre stay)."""
    try:
        row = screen["genres"]
    except (KeyError, TypeError):
        return
    if keep:
        if getattr(screen, "genresAvailable", False):
            row.index = screen.genre
        showTexts(screen, "genres", getattr(screen, "genresShown", False))
        return
    if getattr(screen, "genre", 0):
        logger.info("genre reset: a new root %s", root.getPath().split('"')[1:2] if root is not None else None)
    screen.genre = 0
    screen.genreRefs = []
    screen.genreMarkers = []
    screen.genreNumbered = False
    available = False
    if isSideways() and inBouquet(root) and not getattr(screen, "movemode", False):
        refs = list(screen.servicelist.getList())  # the services as enigma2 has numbered them
        screen.genreRefs = refs
        screen.genreNumbered = numberServices(refs)
        if screen.genreNumbered:
            fillList(screen, refs)
        markers = genreMarkers(refs)
        if markers:
            screen.genreMarkers = markers
            names = [(_("All"),)] + [(ref.getName(),) for ref in markers]
            if names != getattr(screen, "genreNames", None):
                screen.genreNames = names
                row.setList(names)
            row.index = 0
            available = True
    screen.genresAvailable = available
    screen.genresShown = available and getattr(screen, "genresOpen", False)
    showTexts(screen, "genres", screen.genresShown)


def setBars(screen, bouquets, genres):
    """Shows the row of the bouquets or the row of the genres (not both), or none of them: they are shown while the user uses them (UP / DOWN, NEXT /
    PREVIOUS) and hidden when he moves in the cards (LEFT / RIGHT) or goes to another bouquet by other means."""
    screen.bouquetsOpen = bouquets and getattr(screen, "bouquetsAvailable", False)
    screen.genresOpen = genres and getattr(screen, "genresAvailable", False)
    screen.bouquetsShown, screen.genresShown = screen.bouquetsOpen, screen.genresOpen
    showTexts(screen, "bouquets", screen.bouquetsShown)
    showTexts(screen, "genres", screen.genresShown)


def hideBars(screen):
    """LEFT / RIGHT: the rows are hidden, the key goes on to the list (the cards move)."""
    if getattr(screen, "bouquetsShown", False) or getattr(screen, "genresShown", False):
        setBars(screen, False, False)
    return 0


def genreSection(screen, index):
    """The services of the section of a genre (the 1-based index of its marker in screen.genreMarkers)."""
    marker = screen.genreMarkers[index - 1]
    section = []
    inside = False
    for ref in screen.genreRefs:
        if ref.flags & eServiceReference.isMarker:
            if not ref.flags & (eServiceReference.isNumberedMarker | eServiceReference.isInvisible):
                inside = ref == marker
        elif inside and not ref.flags & eServiceReference.isInvisible:
            section.append(ref)
    return section


def applyGenre(screen, index):
    """Fills the services list with the services of the section of the genre (0: all of them). The current service stays the current one if it is in the list."""
    servicelist, root = screen.servicelist, screen.servicelist.getRoot()
    current = servicelist.getCurrent()
    content = servicelist.l
    if index <= 0:
        if screen.genreNumbered:
            fillList(screen, screen.genreRefs)
        else:
            content.setRoot(root, False)
            content.sort()
    else:
        fillList(screen, genreSection(screen, index))
    if current.valid() and not current.flags & eServiceReference.isMarker:
        content.setCurrent(current)
    screen.genre = index
    logger.info("genre applied: %s", index)
    servicelist.selectionChanged()
    updatePath(screen)


def stepGenre(screen, step):
    """The key for the next or the previous marker while the genres are shown: the next or the previous genre (after the last one comes "All")."""
    count = len(screen.genreMarkers) + 1
    index = (screen.genre + step) % count
    applyGenre(screen, index)
    screen["genres"].index = index


def showGenreOf(screen, service):
    """The list shows the genre that has the service (before the first marker: "All")."""
    genre = 0
    for ref in screen.genreRefs:
        if ref.flags & eServiceReference.isMarker:
            if not ref.flags & (eServiceReference.isNumberedMarker | eServiceReference.isInvisible):
                genre += 1
        elif ref == service:
            applyGenre(screen, genre)
            screen["genres"].index = genre
            return


def patchSelection(screenClass):
    """A service of the bouquet that enigma2 selects and that is not in the section of the selected genre (a number, the history, the playing service
    after a restart): the list shows its genre, else it could not select it and a zap would take another one."""
    original = getattr(screenClass, "setCurrentSelection", None)
    if original is None:
        return

    def setCurrentSelection(self, service):
        original(self, service)
        if isSkinActive() and service and getattr(self, "genre", 0) and self.servicelist.getCurrent() != service:
            showGenreOf(self, service)
            original(self, service)

    screenClass.setCurrentSelection = setCurrentSelection


def patchMarkerKeys(screenClass):
    """NEXT / PREVIOUS (the keys for the next and the previous bookmark) go to the next and the previous genre while the genres are shown; the edit modes show all services."""
    for name, step in (("nextMarker", 1), ("prevMarker", -1)):
        original = getattr(screenClass, name, None)
        if original is not None:
            def key(self, original=original, step=step):
                if isSkinActive() and getattr(self, "genresAvailable", False) and not getattr(self, "movemode", False):
                    if getattr(self, "genresShown", False):
                        stepGenre(self, step)
                    else:
                        setBars(self, False, True)  # the first key shows the genres
                else:
                    original(self)
            setattr(screenClass, name, key)
    # the edit functions go by the position in the whole bouquet: they start with all services in the list
    for name in ("toggleMoveMode", "startMarkedEdit"):
        original = getattr(screenClass, name, None)
        if original is not None:
            def edit(self, *args, original=original, **kwargs):
                if isSkinActive() and getattr(self, "genresAvailable", False) and self.genre:
                    applyGenre(self, 0)
                    self["genres"].index = 0
                return original(self, *args, **kwargs)
            setattr(screenClass, name, edit)


def rememberZap(screen):
    """Keeps the genre and the channel of the bouquet that the list shows (a zap): the next time the bouquet is opened it has them again."""
    servicelist = screen.servicelist
    root, current = servicelist.getRoot(), servicelist.getCurrent()
    if not isSideways() or not inBouquet(root) or not current.valid() or current.flags & (eServiceReference.isMarker | eServiceReference.isDirectory):
        return
    genre = getattr(screen, "genre", 0)
    markers = getattr(screen, "genreMarkers", [])
    entry = {"genre": markers[genre - 1].toString() if 0 < genre <= len(markers) else "", "channel": current.toString()}
    logger.info("zap saved: bouquet %s genre %s (screen genre %s of %s) channel %s", root.getPath().split('"')[1:2], entry["genre"].split("::")[-1] or "All", getattr(screen, "genre", None), len(markers), current.getName())
    state = selectionState()
    if state.get(root.toString()) != entry:
        state[root.toString()] = entry
        writeSelectionState()


def findGenre(markers, saved):
    """The 1-based index of the marker that the saved string stands for, 0 if there is none: the same string, else the one with the same name. The string of a
    marker has a number in it that changes when a plugin writes the bouquet again with other categories, the name is what the user knows it by."""
    for index, marker in enumerate(markers):
        if marker.toString() == saved:
            return index + 1
    name = saved.split("::", 1)[1] if "::" in saved else ""
    if name:
        for index, marker in enumerate(markers):
            if marker.getName() == name:
                return index + 1
    return 0


def findService(refs, saved):
    """The service of the list that the saved string stands for, None if there is none: the same reference, else the one with the same path (the numbers in
    the reference of a stream change when its bouquet is written again, the address of the stream does not)."""
    wanted = eServiceReference(saved)
    for ref in refs:
        if ref == wanted:
            return ref
    path = wanted.getPath()
    if path:
        for ref in refs:
            if ref.getPath() == path:
                return ref
    return None


def restoreLast(screen, root):
    """The bouquet that has just been opened gets its last genre and channel back (rememberZap); the services of other roots are left as they are."""
    if not isSideways() or not inBouquet(root):
        return
    entry = selectionState().get(root.toString())
    if not entry:
        return
    markers = getattr(screen, "genreMarkers", [])
    index = findGenre(markers, entry.get("genre", ""))
    channel = findService(getattr(screen, "genreRefs", []), entry["channel"]) if entry.get("channel") else None
    logger.info("restore: bouquet %s saved genre %s (found: %s of %s markers) channel %s", root.getPath().split('"')[1:2], entry.get("genre", "").split("::")[-1] or "All", index, len(markers), entry.get("channel", "").split(":")[-1])
    if index and channel is not None and channel not in genreSection(screen, index):
        index = 0  # a channel that is not in the genre (the bouquet has been written again, or a file of an older version): all services, with the channel
    if index:
        applyGenre(screen, index)
        screen["genres"].index = index
    if channel is not None:
        screen.servicelist.l.setCurrent(channel)


def changeBouquet(screen, step):
    """UP / DOWN in a bouquet with others: the first key shows the row of the bouquets, the next ones go to the previous / next bouquet (what the bouquet
    keys of the channel list do); elsewhere the key is left to the list."""
    if not getattr(screen, "bouquetsAvailable", False) or getattr(screen, "movemode", False):
        return 0
    if not getattr(screen, "bouquetsShown", False):
        setBars(screen, True, False)
        return 1
    screen.steppingBouquet = True  # the rows stay while the bouquet is changed from the row
    try:
        screen.changeBouquet(step)
        if isLastScanned(screen.servicelist.getRoot()):
            screen.changeBouquet(step)  # it is not in the row: on to the one after it
    finally:
        screen.steppingBouquet = False
    setBars(screen, True, False)
    return 1


def viewText(screen, root):
    """What the view of the column list is for: the text of its entry in MENU > Setup > DVB Channels."""
    if isLastScanned(root):
        return _("Select channel from LastScanned view")
    path = getattr(screen, "servicePath", None)
    base = path[0].getPath() if path else ""
    if "FROM SATELLITES" in base:
        return _("Select channel from satellites view")
    if "FROM PROVIDERS" in base:
        return _("Select channel from providers view")
    return _("Select channel from all channels view")


def serviceDetails(ref):
    """The details of a service for the column list, one per line: its channel number, its provider and, from the transponder, the satellite and the tuning
    data, and whether it is encrypted (enigma2 has the list of its conditional access systems for the service that is playing only). Nothing for a folder or
    a marker (the satellites and providers of that list), and a line is left out when enigma2 does not know it."""
    if not ref.valid() or ref.flags & (eServiceReference.isMarker | eServiceReference.isDirectory):
        return ""
    info = eServiceCenter.getInstance().info(ref)
    if info is None:
        return ""
    lines = []
    number = ref.getChannelNum()
    if number:
        lines.append(f"{_('Channel number')}: {number}")
    provider = info.getInfoString(ref, iServiceInformation.sProvider)
    if provider:
        lines.append(f"{_('Provider')}: {provider}")
    try:
        from Tools.Transponder import ConvertToHumanReadable  # pylint: disable=import-outside-toplevel
        data = info.getInfoObject(ref, iServiceInformation.sTransponderData)
        data = ConvertToHumanReadable(data) if data else {}
        if data.get("orbital_position"):
            lines.append(f"{_('Satellite')}: {data['orbital_position']}")
        tuning = [str(data[key]) for key in ("frequency", "polarization_abbreviation", "symbol_rate", "system", "modulation", "fec_inner") if data.get(key)]
        if tuning:
            lines.append(f"{_('Transponder')}: {'  '.join(tuning)}")
        if ref.type == eServiceReference.idDVB and not ref.getPath():  # a service of the lists of enigma2, not a stream or a recording
            lines.append(f"{_('Encryption')}: {_('Encrypted') if eDVBDB.getInstance().isCrypted(ref) else _('Free to air')}")
    except Exception:  # pylint: disable=broad-except
        logger.exception("details of %s", ref.toString())
    return "\n".join(lines)


def updateListTexts(screen):
    """The texts around the column list: where you are (the path to the list and its title, which has the mode and the edit mode), the selected
    entry and what the view is for."""
    if "listPath" not in screen:
        return
    root, current = screen.servicelist.getRoot(), screen.servicelist.getCurrent()
    above = [ref for ref in getattr(screen, "servicePath", [])[:-1] if 'FROM BOUQUET "bouquets.' not in ref.getPath()]
    parts = [_("Channel List")] + [screen.getServiceName(ref) for ref in above] + [screen.getTitle().strip()]
    screen["listPath"].setText("  >  ".join(part for part in parts if part))
    screen["listChannel"].setText(screen.getServiceName(current) if current.valid() else "")
    screen["listHelp"].setText(viewText(screen, root))
    screen["listDetails"].setText(serviceDetails(current))


def updatePath(screen):
    """The line above the title of the selected event (the source "pathline"): the bouquet, the genre (if one is selected) and the name of the service.
    With the column list: its texts (updateListTexts)."""
    servicelist = screen.servicelist
    # a screen that was made with a vertical design has none of these texts (patchScreen), but its list still calls this on every new root
    if servicelist.instance is None or "pathline" not in screen:
        return
    if getattr(servicelist, "classicGeometry", False):
        updateListTexts(screen)
        return
    root, current = servicelist.getRoot(), servicelist.getCurrent()
    parts = []
    if root is not None and root.valid() and inBouquet(root):
        parts.append(screen.getServiceName(root))
    genre = getattr(screen, "genre", 0)
    markers = getattr(screen, "genreMarkers", [])
    if 0 < genre <= len(markers):
        parts.append(markers[genre - 1].getName())
    if current.valid():
        parts.append(screen.getServiceName(current))
    screen["pathline"].setText("  •  ".join(part for part in parts if part))


def showListTexts(screen, classic):
    """The texts of the selected service above the cards (source ServiceEvent) are shown with the cards only, the ones around the column list
    (listPath, listChannel, listHelp, listDetails) with that list only. The title of the screen is in the line above the event (pathline) with the cards,
    in the header (ScreenHeader) with the column list. The same goes for its page indicator, and the colour keys of the key bar are shown with the
    column list only."""
    showTexts(screen, "ServiceEvent", not classic)
    for name in ("listPath", "listChannel", "listHelp", "listDetails"):
        showTexts(screen, name, classic)
    showTexts(screen, "pathline", not classic)
    showTexts(screen, "bouquets", not classic and getattr(screen, "bouquetsShown", False))
    showTexts(screen, "genres", not classic and getattr(screen, "genresShown", False))
    showPager(screen, classic)
    showScreenHeader(screen, classic)
    placeKeyBar(screen, classic)
    showClocks(screen, classic)
    showColorKeys(screen, classic)


def showClassicGround(screen, visible):
    """The surface of the screen of the cards, behind the column list."""
    try:
        screen["classicList"].boolean = visible
    except (KeyError, TypeError):
        pass


def patchTemplatedList(listClass):
    """The list (Components.ServiceList.TemplatedServiceList) is a column list with the classic template while its root is not a bouquet
    (the favourites; the root of a bouquet has FROM BOUQUET in its path, like Screens.ChannelSelection tells a bouquet) or is the bouquet of the last scan, else it is what the
    design says. Screens.ChannelSelection calls setMode() (it picks the template) and then setRoot() of the list for every change of the root."""
    originalName = listClass.getTemplateName
    originalRoot = listClass.setRoot
    listClass.classicDesign = False  # the root is not a bouquet
    listClass.classicGeometry = False  # the widget is the classic list, not the row of cards
    listClass.cardsGeometry = None

    def getTemplateName(self):
        if self.classicDesign and isSideways():
            templates = skin.serviceListTemplates["templates"]
            twoLines = int(config.usage.servicelist_twolines.value)
            name = CLASSIC_TEMPLATE if CLASSIC_TEMPLATE in templates else self.TEMPLATE_BY_TWOLINES[twoLines] if twoLines < len(self.TEMPLATE_BY_TWOLINES) else "single"
            return name if name in templates else next((n for n, t in templates.items() if t.get("layout") != "horizontal"), originalName(self))
        return originalName(self)

    def applyDesign(self, classic):
        self.classicDesign = classic
        wanted = self.getTemplateName()
        if self.classicGeometry == classic and self.templateName == wanted:
            return
        if classic != self.classicGeometry:
            if classic:
                position, size = self.instance.position(), self.instance.size()
                self.cardsGeometry = (position.x(), position.y(), size.width(), size.height(), self.listWidth, self.listHeight, self.listHeightOrig)
                x, y, width, height = classicRect()
                self.listWidth, self.listHeight, self.listHeightOrig = width, height, height
                self.instance.move(ePoint(x, y))
                self.instance.resize(eSize(width, height))
            elif self.cardsGeometry:
                x, y, width, height, self.listWidth, self.listHeight, self.listHeightOrig = self.cardsGeometry
                self.instance.move(ePoint(x, y))
                self.instance.resize(eSize(width, height))
            self.classicGeometry = classic
            showListTexts(self.serviceList, classic)
            showClassicGround(self.serviceList, classic)
        self.templateName = wanted
        self.l.setTemplate(wanted)
        self.setItemsPerPage()
        self.l.invalidateRows()
        logger.info("channel list: %s, template %s", "classic list" if classic else "cards", wanted)

    def setRoot(self, root, justSet=False):
        if self.instance is not None and isSideways():
            applyDesign(self, root is not None and ("FROM BOUQUET" not in root.getPath() or isLastScanned(root)))
        originalRoot(self, root, justSet)
        if isSkinActive() and self.instance is not None and getattr(self, "serviceList", None) is not None:
            if not getattr(self.serviceList, "steppingBouquet", False):
                self.serviceList.bouquetsOpen = self.serviceList.genresOpen = False  # a bouquet that is opened by other means shows its cards only
            syncBouquets(self.serviceList, root)
            syncGenres(self.serviceList, root)
            restoreLast(self.serviceList, root)
            updatePath(self.serviceList)

    listClass.getTemplateName = getTemplateName
    listClass.setRoot = setRoot


def singleStep(original, step):
    def move(self):
        name = getattr(self, "templateName", None)  # only the list with templates has one
        if self.instance is not None and name and self.l.getTemplateOrientation(name) == eListbox.orHorizontal:
            self.instance.moveSelection(getattr(self.instance, step))
        else:
            original(self)
    return move


def patchList(listClass):
    listClass.moveUp = singleStep(listClass.moveUp, "prevItem")
    listClass.moveDown = singleStep(listClass.moveDown, "nextItem")


def unlistedService(screen):
    """The first zap of a channel list is the one of the start of enigma2, which plays what the list has selected. The service of the last zap if
    the list does not have it (a channel that the saved bouquet does not have), else None."""
    lastservice = getattr(screen, "lastservice", None)
    last = eServiceReference(lastservice.value) if lastservice is not None else None
    if last is not None and last.valid() and screen.getCurrentSelection() != last:
        return last
    return None


def patchScreen(screenClass):
    originalInit = screenClass.__init__

    def showCardTexts(self):
        disableRowKeys(self)
        self.bouquetNames = self.genreNames = None  # the rows of bouquets and genres have their selection only now that the skin is laid out
        syncBouquets(self, self.servicelist.getRoot())
        syncGenres(self, self.servicelist.getRoot(), keep=True)
        updatePath(self)
        showListTexts(self, getattr(self.servicelist, "classicGeometry", False))

    screenClass.showCardTexts = showCardTexts

    def init(self, *args, **kwargs):
        originalInit(self, *args, **kwargs)
        if isSideways():
            self["classicList"] = Boolean(False)
            self["bouquets"] = List([], enableWrapAround=True)
            self["genres"] = List([])
            self["pathline"] = StaticText("")
            for name in ("listPath", "listChannel", "listHelp", "listDetails"):
                self[name] = StaticText("")
            self.servicelist.connectSelChanged(boundFunction(updatePath, self))
            self["bouquetKeys"] = ActionMap(["DirectionActions"], {"up": boundFunction(changeBouquet, self, -1), "down": boundFunction(changeBouquet, self, 1)}, prio=-1)
            self["barKeys"] = ActionMap(["DirectionActions"], {"left": boundFunction(hideBars, self), "right": boundFunction(hideBars, self)}, prio=-1)
            names = [self.skinName] if isinstance(self.skinName, str) else list(self.skinName)
            self.skinName = [SCREEN] + [name for name in names if name != SCREEN]
            # the screen has the texts of both lists: hide the ones of the list that it does not open with
            self.onLayoutFinish.append(self.showCardTexts)  # a bound method: enigma2 runs anything else with exec()
            self.onShown.append(boundFunction(hideBars, self))  # the channel selection is shown again: the rows are hidden

    screenClass.__init__ = init
    originalTitle = getattr(screenClass, "setTitle", None)
    if originalTitle is not None:
        def setTitle(self, title, *args, **kwargs):
            originalTitle(self, title, *args, **kwargs)
            if isSkinActive() and "listPath" in self and getattr(self.servicelist, "classicGeometry", False):
                updatePath(self)  # the title, which the path ends with, comes after the root

        screenClass.setTitle = setTitle

    patchMarkerKeys(screenClass)
    patchSelection(screenClass)
    originalZap = getattr(screenClass, "zap", None)
    if originalZap is not None:
        def zap(self, *args, **kwargs):
            if not isSkinActive():
                return originalZap(self, *args, **kwargs)
            if not args and not kwargs and not getattr(self, "hasZapped", False):
                last = unlistedService(self)
                if last is not None:
                    kwargs["ref"] = last
            self.hasZapped = True
            result = originalZap(self, *args, **kwargs)
            # enable_pipzap is set by a normal OK too (it zaps the PiP only while dopipzap is on)
            preview = kwargs.get("preview_zap") or (args[1:2] and args[1])
            if not preview and not kwargs.get("ref") and not getattr(self, "dopipzap", False):
                try:
                    rememberZap(self)
                except Exception:  # pylint: disable=broad-except
                    logger.exception("last channel of the bouquet not kept")
            return result

        screenClass.zap = zap

    showDialog = getattr(screenClass, "showChoiceBoxDialog", None)  # the question of the record key (RecordTimerQuestion)
    if showDialog is not None:
        def show(self):
            dialog = getattr(self, "ChoiceBoxDialog", None)
            if isSideways() and dialog is not None and dialog.instance is not None:
                # enigma2 has put it left of the right edge of the list (a column list at the right); the dialog of this skin covers the screen
                dialog.instance.move(ePoint(0, 0))
            showDialog(self)

        screenClass.showChoiceBoxDialog = show


def patchInfoBar(infoBarClass):
    """With a sideways design LEFT / RIGHT open the channel list (they are the keys that move in the cards) and UP / DOWN zap to the previous /
    next channel. Whatever the list shows, cards or the column list. Only the keys change (the actions of the action map), not the methods
    behind them, which enigma2 also calls for a long press of UP / DOWN (the list for PiP). While the second info bar is shown the keys are
    what enigma2 makes them."""
    originalInit = infoBarClass.__init__
    # the action of LEFT / RIGHT, the one of UP / DOWN (it opens the list), the zap that UP / DOWN make instead
    keys = (("LeftPressed", "switchChannelUp", "zapUp"), ("RightPressed", "switchChannelDown", "zapDown"))

    def init(self, *args, **kwargs):
        originalInit(self, *args, **kwargs)
        actions = self["ChannelSelectActions"].actions

        def key(own, sideways):
            def action():
                second = getattr(self, "secondInfoBarScreen", None)
                return sideways() if isSideways() and not (second is not None and second.shown) else own()
            return action

        for horizontal, vertical, zap in keys:
            openList = actions[vertical]
            actions[horizontal] = key(actions[horizontal], openList)
            actions[vertical] = key(openList, getattr(self, zap))

    infoBarClass.__init__ = init


KEYMAP = join(dirname(__file__), "keymap.xml")


def syncRepeatKeys():
    """The keys for the next and the previous genre (NEXT / PREVIOUS, see patchMarkerKeys) repeat while they are held, while this skin is the primary
    skin: the keymap of the plugin (keymap.xml) adds the repeat to the keys of enigma2, which has them as "make" only. It is taken away when another skin is
    the primary skin, so that the other lists keep the keys as they are."""
    from keymapparser import readKeymap, removeKeymap  # pylint: disable=import-outside-toplevel
    removeKeymap(KEYMAP)  # not twice
    if isSkinActive():
        readKeymap(KEYMAP)


def install():
    import Screens.InfoBarGenerics as generics  # pylint: disable=import-outside-toplevel
    import Components.ServiceList as lists  # pylint: disable=import-outside-toplevel
    import Screens.ChannelSelection as selection  # pylint: disable=import-outside-toplevel
    listClass = lists.ServiceList
    # an enigma2 without createServiceList() has no list templates
    if not hasattr(lists, "createServiceList") or getattr(listClass, "isMaterialCardListInstalled", False):
        return
    patchList(listClass)  # the list with templates derives from it
    templated = getattr(lists, "TemplatedServiceList", None)
    if templated is not None:
        patchTemplatedList(templated)
    for name in SCREEN_CLASSES:
        screenClass = getattr(selection, name, None)
        if screenClass is not None:
            patchScreen(screenClass)
    patchInfoBar(generics.InfoBarChannelSelection)
    listClass.isMaterialCardListInstalled = True
