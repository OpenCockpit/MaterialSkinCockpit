# Copyright (C) 2018-2026 by xcentaurix
# License: GNU General Public License v3.0

# The setup of the skin: MENU > System > "Material skin setup" (and the plugin browser). The design of the channel selection:
# the classic list or the cards (see CardList.py), and the level of the debug log. The channel selection is made when the GUI
# starts, so a change asks for a restart. A change also sets enigma2's "Channel list design" to the template that goes with it (syncChannelList).

from Screens.MessageBox import MessageBox
from Screens.Setup import Setup
from Screens.Standby import TryQuitMainloop, QUIT_RESTART

from . import _
from .CardList import syncChannelList, settings, isSkinActive
from .Debug import log_levels, setLogLevel
from .Version import PLUGIN, VERSION


class MaterialSkinSetup(Setup):

    def __init__(self, session):
        Setup.__init__(self, session, setup=PLUGIN)
        self.setTitle(_("Material skin setup") + f" ({VERSION})")

    def createSetup(self):
        items = [(
            _("Channel selection"),
            settings.channel_selection,
            _("The channel selection: the classic list, or a row of cards over the picture. The cards need the skin of this plugin. A change applies after a restart of the GUI.")
        ), (
            _("Log level"),
            settings.debug_log_level,
            _("Select the level for debug logging.")
        )]
        if not isSkinActive():
            items.append(("---",))
            items.append((_("This skin is not the active skin: the setting applies when it is."),))
        self["config"].list = items

    def keySave(self):
        setLogLevel(log_levels[settings.debug_log_level.value])
        if settings.channel_selection.isChanged():
            syncChannelList()
            self.session.openWithCallback(self.restartAnswer, MessageBox, _("Restart the GUI now to apply the channel selection?"), MessageBox.TYPE_YESNO, default=True)
        else:
            Setup.keySave(self)

    def restartAnswer(self, restart):
        if not restart:
            Setup.keySave(self)  # saves and closes
            return
        # Setup.keySave() closes this screen, after which it is no longer modal and session.open() raises
        # "Modal open are allowed only from a screen which is modal". So: save, open the restart dialog, then close
        # (a close of a screen that is not executing is deferred until it is again, like ConfigListScreen.restartConfirm).
        for notifier in self.onSave:
            notifier()
        self.saveAll()
        self.session.open(TryQuitMainloop, QUIT_RESTART)
        self.close()
