from collections import OrderedDict
import base64
import os
import sys

from .config import ConfigManager


ROOT = os.path.dirname(os.path.dirname(__file__))
CODE_PATH = os.path.join(ROOT, "Contents", "Code")
SHARED_PATH = os.path.join(ROOT, "Contents", "Libraries", "Shared")
if CODE_PATH not in sys.path:
    sys.path.insert(0, CODE_PATH)
if SHARED_PATH not in sys.path:
    sys.path.append(SHARED_PATH)

import agents as scraping_agents  # noqa: E402
from agents.base import BaseAgent, MetadataAgent, PartialMetadataAgent, SearchAgent  # noqa: E402
from agents.types import Metadata  # noqa: E402


def parse_metadata_id(metadata_id):
    if not metadata_id:
        return "", OrderedDict()
    separator = "|" if "|" in metadata_id else "," if "," in metadata_id else None
    if separator:
        video_code, remainder = metadata_id.split(separator, 1)
    else:
        video_code, remainder = metadata_id, ""
    agent_ids = OrderedDict()
    for segment in remainder.split(";"):
        if "." in segment:
            name, agent_id = segment.split(".", 1)
            agent_ids[name] = agent_id
    return video_code, agent_ids


def update_metadata_id(metadata_id, agent_name, agent_id):
    video_code, agent_ids = parse_metadata_id(metadata_id)
    agent_ids[agent_name] = agent_id
    segments = ";".join("{}.{}".format(name, aid)
                        for name, aid in agent_ids.items())
    return "{}|{}".format(video_code, segments) if segments else video_code


def encode_rating_key(metadata_id):
    encoded = base64.urlsafe_b64encode(
        metadata_id.encode("utf-8")).decode("ascii").rstrip("=")
    return "jav_" + encoded


def decode_rating_key(rating_key):
    if not rating_key.startswith("jav_"):
        return rating_key
    encoded = rating_key[4:]
    encoded += "=" * (-len(encoded) % 4)
    try:
        return base64.urlsafe_b64decode(encoded).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return rating_key


class ProviderService:
    def __init__(self, config=None, individual_agent=None):
        self.config = config if config is not None else ConfigManager()
        self.individual_agent = individual_agent
        self._cached_agents = None

    @property
    def prefs(self):
        return self.config.get_all()

    @property
    def agents(self):
        if self._cached_agents is not None:
            return self._cached_agents
        available = []
        prefs = self.prefs
        for name in dir(scraping_agents):
            cls = getattr(scraping_agents, name)
            if not isinstance(cls, type):
                continue
            if not issubclass(cls, BaseAgent) or cls is BaseAgent:
                continue
            if (self.individual_agent is not None and
                    getattr(cls, "name", None) != self.individual_agent):
                continue
            try:
                agent = cls(prefs)
            except Exception:
                continue
            if not getattr(agent, "name", None):
                continue
            if self.individual_agent is not None or agent.enabled:
                available.append(agent)
        self._cached_agents = sorted(
            available, key=lambda agent: getattr(agent, "weight", 0),
            reverse=True)
        return self._cached_agents

    def match(self, name="", filename="", directory="", lang="ja"):
        if not name:
            name = filename or directory or ""
        results = []
        for agent in (a for a in self.agents if isinstance(a, SearchAgent)):
            try:
                keywords = agent.guess_keywords(name, filename, directory)
                if not keywords:
                    continue
                agent_results = agent.search(keywords, lang)
            except Exception:
                agent.logger.exception("Search failed")
                continue

            for result in agent_results or []:
                result.id = update_metadata_id(
                    getattr(result, "video_code", ""), agent.name,
                    getattr(result, "id", ""))
                results.append(result)

        results.sort(key=lambda result: getattr(result, "score", 0),
                     reverse=True)
        return results

    def metadata(self, rating_key, lang="ja"):
        video_code, agent_ids = parse_metadata_id(rating_key)
        metadata = Metadata()
        for agent in self.agents:
            if isinstance(agent, PartialMetadataAgent):
                try:
                    agent.partial_update(video_code, metadata, lang)
                except Exception:
                    agent.logger.exception("Partial metadata update failed")
                continue
            if not isinstance(agent, MetadataAgent):
                continue
            agent_id = agent_ids.get(agent.name)
            if not agent_id:
                continue
            try:
                contributed = agent.get_metadata(agent_id, video_code, lang)
            except Exception:
                agent.logger.exception("Metadata retrieval failed")
                continue
            for attribute in dir(contributed):
                if attribute.startswith("_"):
                    continue
                new_value = getattr(contributed, attribute)
                if not hasattr(metadata, attribute):
                    continue
                if agent.should_contribute_to(metadata, attribute, new_value):
                    current = getattr(metadata, attribute)
                    setattr(metadata, attribute,
                            agent.get_contribution_value(
                                new_value, attribute, current))
        return metadata
