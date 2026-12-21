# Copyright (C) 2018-2026 by xcentaurix
# License: GNU General Public License v3.0

# The editor of the colour keys of the main menu (see ColorButtons.py): the MENU key in the main menu. One line per key; OK shows the list of
# everything that can be assigned, LEFT / RIGHT step through it.

from Components.config import config, configfile, ConfigSelection, NoSave
from Screens.Setup import Setup

from . import _
from .CardList import isSkinActive
from .ColorButtons import COLORS, NOTHING, allFunctions, buttonSetting
from .Version import PLUGIN


class ColorButtonsSetup(Setup):

    def __init__(self, session):
        functions = allFunctions()
        choices = [(NOTHING, _("Nothing"))] + [(function.id, function.label) for function in functions.values()]
        self.selections = {}  # before Setup.__init__, which calls createSetup
        for color in COLORS:
            value = buttonSetting(color).value
            own = list(choices)
            if value != NOTHING and value not in functions:  # it is not lost when the plugin is not there for a while
                own.append((value, _("%s (not available)") % value.split(":", 1)[-1].split("|")[-1]))
            self.selections[color] = NoSave(ConfigSelection(default=value, choices=own))
        Setup.__init__(self, session, setup=PLUGIN)
        self.setTitle(_("Main menu color buttons"))

    def createSetup(self):
        description = _("What this key of the main menu opens. OK shows the list.")
        labels = {"red": _("Red button"), "green": _("Green button"), "yellow": _("Yellow button"), "blue": _("Blue button")}
        items = []
        for color in COLORS:
            text = description
            if color == "blue" and config.usage.menu_sort_mode.value == "user":
                text = _("The blue key edits the menu while the menu sort mode is \"user\": this is not used until it is changed.")
            items.append((labels[color], self.selections[color], text))
        if not isSkinActive():
            items.append(("---",))
            items.append((_("This skin is not the active skin: the setting applies when it is."),))
        self["config"].list = items

    def keySave(self):
        for color in COLORS:
            setting = buttonSetting(color)
            setting.value = self.selections[color].value
            setting.save()
        configfile.save()
        Setup.keySave(self)
