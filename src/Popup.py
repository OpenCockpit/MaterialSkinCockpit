# Copyright (C) 2018-2026 by xcentaurix
# License: GNU General Public License v3.0
#
# The popup of a ChoiceBox (RecordTimerQuestion: the question for a timer of the EPG lists, the EPG search ...) is a window of this skin that covers the
# whole screen (position "fill"), with the visible box painted in the middle of it. enigma2 (and the EPGSearch plugin) moves such a popup next to the
# selected row of the list, as if it were a small window: the box then sits too low, and the empty rest of the window, which is moved with it, wipes the
# screen below (only a strip of the list screen is left). So the popup is put back at 0,0 when it is shown, after that move.

from enigma import ePoint, getDesktop
from .CardList import isSkinActive
from .Debug import logger


def patchChoiceBox(choiceBoxClass):
    """Whatever shows a ChoiceBox (PopupChoiceBox calls it, too) puts a window of the size of the screen at 0,0 first, while this skin is the primary skin."""
    originalShow = choiceBoxClass.show

    def show(self, *args, **kwargs):
        instance = getattr(self, "instance", None)
        if instance is not None and isSkinActive():
            size, desktop = instance.size(), getDesktop(0).size()
            if size.width() == desktop.width() and size.height() == desktop.height():
                instance.move(ePoint(0, 0))
        return originalShow(self, *args, **kwargs)

    choiceBoxClass.show = show
    choiceBoxClass.isMaterialCentered = True


def install():
    from Screens.ChoiceBox import ChoiceBox  # pylint: disable=import-outside-toplevel
    if getattr(ChoiceBox, "isMaterialCentered", False):
        return
    patchChoiceBox(ChoiceBox)
    logger.info("popups of the ChoiceBox are centered")
