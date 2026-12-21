"""Compatibility package exposing the Python 3-portable scraping agents."""

import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
CODE_PATH = os.path.join(ROOT, "Contents", "Code")
if CODE_PATH not in sys.path:
    sys.path.insert(0, CODE_PATH)

from agents import (  # noqa: E402
    AccessRestrictedError,
    BaseAgent,
    MetadataAgent,
    PartialMetadataAgent,
    SearchAgent,
)
from agents import (  # noqa: E402
    Caribbean,
    CaribbeanPr,
    DMM,
    GFriends,
    Heyzo,
    JAVLibrary,
    MGStage,
    Pondo,
    SeesaaWiki,
    TokyoHot,
    WarashiPornstars,
)
from agents.types import Metadata, Person, Resource, SearchItem  # noqa: E402
