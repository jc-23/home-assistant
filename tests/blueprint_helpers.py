import re
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import yaml
from jinja2 import Environment


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DIRECTORY = Path(__file__).resolve().parent / "fixtures"


class BlueprintLoader(yaml.SafeLoader):
    pass


BlueprintLoader.add_constructor(
    "!input", lambda loader, node: loader.construct_scalar(node)
)


def load_blueprint(path):
    with path.open(encoding="utf-8") as blueprint_file:
        return yaml.load(blueprint_file, Loader=BlueprintLoader)


def load_fixture(name):
    with (FIXTURES_DIRECTORY / name).open(encoding="utf-8") as fixture_file:
        return yaml.safe_load(fixture_file)


def _as_timestamp(value, default=None):
    if isinstance(value, (int, float)):
        return value
    try:
        return datetime.fromisoformat(value).timestamp()
    except (TypeError, ValueError):
        if default is not None:
            return default
        raise


def _timestamp_custom(value, date_format, local=False):
    timezone = ZoneInfo("Europe/Berlin") if local else ZoneInfo("UTC")
    return datetime.fromtimestamp(value, timezone).strftime(date_format)


def _regex_replace(value, pattern, replacement):
    return re.sub(pattern, replacement, value)


def template_environment():
    environment = Environment()
    environment.filters["as_timestamp"] = _as_timestamp
    environment.filters["timestamp_custom"] = _timestamp_custom
    environment.filters["regex_replace"] = _regex_replace
    environment.tests["search"] = (
        lambda value, pattern: re.search(pattern, value) is not None
    )
    return environment


def state(attributes, value="1"):
    return SimpleNamespace(state=value, attributes=attributes)


def unavailable_state():
    # Home Assistant drops the warning attributes of unavailable sensors.
    return state({"friendly_name": "DWD"}, "unavailable")


def state_trigger(trigger_id, current=None, previous=None):
    return SimpleNamespace(
        id=trigger_id,
        to_state=None if current is None else state(current),
        from_state=None if previous is None else state(previous),
    )


def event_trigger(trigger_id, current=None, previous=None):
    return SimpleNamespace(
        id=trigger_id,
        event=SimpleNamespace(
            data=SimpleNamespace(
                new_state=None if current is None else state(current),
                old_state=None if previous is None else state(previous),
            )
        ),
    )
