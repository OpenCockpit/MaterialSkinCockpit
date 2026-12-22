# Copyright (C) 2018-2026 by xcentaurix
# License: GNU General Public License v3.0

# The colour keys of the main menu open a function of the menus (an entry of menu.xml or one that a plugin adds to a menu) or a plugin. What a
# key opens is assigned in the editor (ColorButtonsSetup.py) that the MENU key opens in the main menu, the name of it is the label of the key.
# Screens.Menu is patched: the main menu gets the keys while this skin is the primary skin. EXIT still closes it.
#
# What a key opens is stored as an id: "menu:<key of the menu entry>" or "plugin:<category>/<directory>|<name of the descriptor>", not as a
# name (names are translated). It is looked up each time, so an entry that is gone (a plugin removed) just has no label.

from collections import namedtuple
from gettext import gettext as enigmaText
from inspect import signature
from os.path import basename, dirname, normpath
from xml.etree.ElementTree import Element

from Plugins.Plugin import PluginDescriptor
from Components.ActionMap import HelpableActionMap
from Components.PluginComponent import plugins
from Components.Sources.StaticText import StaticText
from Components.SystemInfo import SystemInfo
from Components.config import config, ConfigText
from Screens.MessageBox import MessageBox
import Screens.Menu

from . import _
from .CardList import isSkinActive
from .Debug import logger
from .SkinMenu import MENU_KEY
from .Version import PLUGIN

COLORS = ("red", "green", "yellow", "blue")
NOTHING = "none"
DEFAULTS = {
    "red": "menu:shutdown",  # Standby & Restart
    "green": "plugin:SystemPlugins/JobCockpit|JobCockpit",
    "yellow": "menu:vix_menu",  # MENU > Setup > ViX
    "blue": NOTHING,
}

settings = getattr(config.plugins, PLUGIN.lower())  # made by Debug.py
for button in COLORS:
    setattr(settings, f"button_{button}", ConfigText(default=DEFAULTS[button], fixed_size=False))

# name: the label of the key; label: the name with the menus above it, for the list of the editor; run(menu): open it from the main menu
Function = namedtuple("Function", "id name label run")


def buttonSetting(color):
    return getattr(settings, f"button_{color}")


def isShown(node):
    """The conditions of Screens/Menu.py for an entry of menu.xml."""
    if int(node.get("level", 0)) > config.usage.setup_level.index:
        return False
    requires = node.get("requires")
    if requires:
        if requires[0] == "!":
            if SystemInfo.get(requires[1:], False):
                return False
        elif not SystemInfo.get(requires, False):
            return False
    conditional = node.get("conditional")
    if conditional:
        try:
            return bool(eval(conditional, vars(Screens.Menu)))  # pylint: disable=eval-used
        except Exception:  # pylint: disable=broad-except
            logger.exception("condition of the menu: %s", conditional)
            return False
    return True


def runEntry(node):
    """Opens the entry of menu.xml the way the menu does it itself: the menu builds the entry and its function is called."""
    def run(menu):
        entries = []
        (menu.addMenu if node.tag == "menu" else menu.addItem)(entries, node)
        if entries:
            entries[0][1]()
    return run


def runHook(function):
    def run(menu):
        function(menu.session, close=menu.close)
    return run


def runPlugin(plugin):
    """As the extensions menu does it: a plugin that asks for the channel list gets the one of the info bar."""
    def run(menu):
        kwargs = {"session": menu.session}
        if "servicelist" in signature(plugin.fnc).parameters:
            from Screens.InfoBar import InfoBar  # pylint: disable=import-outside-toplevel
            kwargs["servicelist"] = InfoBar.instance and InfoBar.instance.servicelist
        plugin(**kwargs)
    return run


def menuFunctions(node, path=()):
    """The entries of the menu node, with those that plugins add to it, and of the menus below it: {key: Function}, in the order of the menus."""
    entries = []  # (weight, key, name, run, child menu)
    for child in node:
        if child.tag in {"item", "menu"} and child.get("key") and child.get("text") and isShown(child):
            entries.append((int(child.get("weight", 50)), child.get("key"), enigmaText(child.get("text")), runEntry(child), child if child.tag == "menu" else None))
    try:
        for hook in plugins.getPluginsForMenu(node.get("key")):
            entries = [entry for entry in entries if entry[1] != hook[2]]  # one with the key of an entry takes its place, as in the menu
            entries.append((int(hook[3] or 50), hook[2], hook[0], runHook(hook[1]), None))
    except Exception:  # pylint: disable=broad-except
        logger.exception("plugins of the menu %s", node.get("key"))
    functions = {}
    for _weight, key, name, run, child in sorted(entries, key=lambda entry: entry[0]):
        identifier = f"menu:{key}"
        functions[identifier] = Function(identifier, name, " > ".join(path + (name,)), run)
        if child is not None:
            functions.update(menuFunctions(child, path + (name,)))
    return functions


def pluginFunctions():
    """The plugins of the plugin browser, the extensions menu and the ViX menu: {id: Function}, sorted by name."""
    found = {}
    for where in (PluginDescriptor.WHERE_PLUGINMENU, PluginDescriptor.WHERE_EXTENSIONSMENU, PluginDescriptor.WHERE_VIXMENU):
        for plugin in plugins.getPlugins(where):
            path = normpath(plugin.path or "")
            identifier = f"plugin:{basename(dirname(path))}/{basename(path)}|{plugin.name}"
            if identifier not in found:
                found[identifier] = Function(identifier, plugin.name, f"{_('Plugins')} > {plugin.name}", runPlugin(plugin))
    return dict(sorted(found.items(), key=lambda item: item[1].name.lower()))


def allFunctions():
    """Everything that a key can open: {id: Function}, the plugins first."""
    root = Screens.Menu.mdom.getroot()
    if root.get("key") != "mainmenu":
        root = root.find(".//menu[@key='mainmenu']")
    functions = pluginFunctions()
    if root is not None:
        functions.update(menuFunctions(root))
    functions.update(menuFunctions(Element("menu", key=MENU_KEY), (_("DVB Channels"),)))  # not in menu.xml (see SkinMenu)
    return functions


def showLabels(menu):
    """The keys of the main menu have the names of what they open. The blue key stays with "Edit menu" while the menu is sorted by the user."""
    functions = allFunctions()
    for color in COLORS:
        if color == "blue" and config.usage.menu_sort_mode.value == "user":
            continue
        function = functions.get(buttonSetting(color).value)
        menu[f"key_{color}"].text = function.name if function else ""


def pressed(menu, color):
    """Returns 0 if the key has nothing to do: it is left to the other actions of the menu (blue: "Edit menu")."""
    if color == "blue" and config.usage.menu_sort_mode.value == "user":
        return 0
    function = allFunctions().get(buttonSetting(color).value)
    if function is None:
        return 0
    menu.resetNumberKey()
    try:
        function.run(menu)
    except Exception:  # pylint: disable=broad-except
        logger.exception("the %s key: %s", color, function.id)
        menu.session.open(MessageBox, _('"%s" could not be opened.') % function.name, MessageBox.TYPE_ERROR, timeout=5)
    return 1


def openEditor(menu):
    from .ColorButtonsSetup import ColorButtonsSetup  # pylint: disable=import-outside-toplevel
    menu.resetNumberKey()
    menu.openDialog(ColorButtonsSetup)  # the menu sets the labels anew when it is closed


def addButtons(menu):
    for color in COLORS:
        if f"key_{color}" not in menu:
            menu[f"key_{color}"] = StaticText("")
    help_text = _("Open what is assigned to this key")
    menu["materialColorActions"] = HelpableActionMap(menu, ["ColorActions"], {
        color: (lambda color=color: pressed(menu, color), help_text) for color in COLORS
    }, prio=-1, description=_("Main menu color buttons"))
    menu["key_menu"] = StaticText(_("Color buttons"))
    menu["materialEditorActions"] = HelpableActionMap(menu, ["MenuActions"], {
        "menu": (lambda: openEditor(menu), _("Assign the color buttons"))
    }, prio=-1, description=_("Main menu color buttons"))  # before "Exit all menus" of the menu
    menu.hasMaterialColorButtons = True
    showLabels(menu)


def install():
    menuClass = Screens.Menu.Menu
    if getattr(menuClass, "isMaterialColorButtonsInstalled", False):
        return
    originalInit = menuClass.__init__
    originalCreateMenuList = menuClass.createMenuList

    def __init__(self, *args, **kwargs):
        originalInit(self, *args, **kwargs)
        if isSkinActive() and self.menuID == "mainmenu" and not isinstance(self, Screens.Menu.MenuSort):
            try:
                addButtons(self)
            except Exception:  # pylint: disable=broad-except
                logger.exception("the main menu has no color keys")

    def createMenuList(self):
        originalCreateMenuList(self)  # it sets the label of the blue key anew
        if getattr(self, "hasMaterialColorButtons", False):
            try:
                showLabels(self)
            except Exception:  # pylint: disable=broad-except
                logger.exception("the labels of the color keys")

    menuClass.__init__ = __init__
    menuClass.createMenuList = createMenuList
    menuClass.isMaterialColorButtonsInstalled = True
