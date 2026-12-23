# -*- coding: utf-8 -*-
"""Use native audio/subtitle/seek controls and return directly to IPTV Dream."""
import inspect
from Screens.InfoBar import MoviePlayer


def player_options(player_class):
    try:
        if "fromMovieSelection" in inspect.signature(player_class.__init__).parameters:
            return {"fromMovieSelection": False}
    except (ValueError, TypeError):
        pass
    return {}


class DreamMoviePlayer(MoviePlayer):
    def __init__(self, session, service):
        MoviePlayer.__init__(self, session, service, **player_options(MoviePlayer))
        # OpenPLi Screen.__init__ sets the subclass name even if the caller set
        # skinName earlier. Use the actual native skin when readSkin runs.
        self.skinName = "MoviePlayer"

    def handleLeave(self, *args):
        self.close()

    def leavePlayer(self):
        self.close()

    def leavePlayerOnExit(self):
        self.close()
