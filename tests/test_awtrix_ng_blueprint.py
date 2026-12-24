import copy
import json
import unittest
from datetime import datetime
from types import SimpleNamespace

from blueprint_helpers import (
    REPOSITORY_ROOT,
    load_blueprint,
    load_fixture,
    state_trigger,
    template_environment,
    unavailable_state,
)


BLUEPRINT_PATH = (
    REPOSITORY_ROOT / "blueprints/automation/awtrix_ng_weather_warning_dwd.yaml"
)


class AwtrixNgBlueprintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blueprint = load_blueprint(BLUEPRINT_PATH)
        cls.environment = template_environment()
        cls.sample = load_fixture("dwd_warning_attributes.yaml")

    def render_variable(self, name, **context):
        source = self.blueprint["variables"][name]
        return self.environment.from_string(source).render(**context).strip()

    def render_boolean(self, name, **context):
        return self.render_variable(name, **context).lower() == "true"

    def payload_context(self, entity_attributes, **overrides):
        context = {
            "state_attr": lambda entity_id, attribute: entity_attributes.get(
                entity_id, {}
            ).get(attribute),
            "weather_warning_vars": ["sensor.dwd_warning"],
            "weather_preliminary_warning_vars": [],
            "show_region_name": False,
            "warning_level_to_show": 1,
            "message_repeat": 2,
            "icons_behavior": "push",
            "full_day_names": False,
            "show_details": False,
            "current_timestamp": datetime.fromisoformat(
                "2026-08-05T12:00:00+00:00"
            ).timestamp(),
            "icon_frost": "ww-frost",
            "icon_thunderstorm": "ww-thunderstorm",
            "icon_pouring": "ww-pouring",
            "icon_snow": "ww-snow",
            "icon_blackice": "ww-blackice",
            "icon_wind": "ww-wind",
            "icon_fog": "ww-fog",
            "icon_thaw": "ww-thaw",
            "icon_radiation": "ww-radiation",
            "icon_warning": "ww-generic",
        }
        context.update(overrides)
        return context

    def test_schema_targets_awtrix_ng_and_multiple_sensors(self):
        metadata = self.blueprint["blueprint"]
        required = metadata["input"]["required"]["input"]
        behavior = metadata["input"]["behavior"]["input"]
        device_filter = required["awtrix"]["selector"]["device"]["filter"]

        self.assertEqual(metadata["homeassistant"]["min_version"], "2024.11.0")
        self.assertIn("Blueprint version: 1.1.0", metadata["description"])
        self.assertNotIn("app_name", behavior)
        self.assertEqual(self.blueprint["variables"]["app_topic"], "dwd-warnings")
        self.assertTrue(
            required["weather_warning_vars"]["selector"]["entity"]["multiple"]
        )
        preliminary = required["weather_preliminary_warning_vars"]
        self.assertEqual(preliminary["default"], [])
        self.assertTrue(preliminary["selector"]["entity"]["multiple"])
        self.assertEqual(
            device_filter,
            [
                {
                    "integration": "mqtt",
                    "manufacturer": "Blueforcer",
                    "model": "AWTRIX NG",
                }
            ],
        )

    def test_single_region_keeps_compact_warning_text(self):
        context = self.payload_context({"sensor.dwd_warning": self.sample})

        payload = json.loads(self.render_variable("payload", **context))

        self.assertEqual(payload["icon"], "ww-radiation")
        self.assertEqual(payload["iconMode"], "push")
        self.assertEqual(payload["textColor"], "#cc99ff")
        self.assertEqual(payload["lifetimeMs"], 5 * 60 * 60 * 1000)
        self.assertEqual(
            payload["text"],
            "Warnstufe 1: STARKE HITZE, Mi 11:00 Uhr - Mi 19:00 Uhr",
        )
        self.assertNotIn("pushIcon", payload)
        self.assertNotIn("color", payload)

    def test_multiple_regions_prefix_every_warning_with_short_region(self):
        second_region = copy.deepcopy(self.sample)
        second_region["region_name"] = "Stadt Beispielstadt"
        second_region["warning_1_name"] = "STURM"
        second_region["warning_1_type"] = 51
        entities = {
            "sensor.dwd_warning": self.sample,
            "sensor.dwd_warning_two": second_region,
        }
        context = self.payload_context(
            entities,
            weather_warning_vars=[
                "sensor.dwd_warning",
                "sensor.dwd_warning_two",
            ],
            show_region_name=True,
        )

        payload = json.loads(self.render_variable("payload", **context))

        self.assertEqual(len(payload), 2)
        self.assertTrue(payload[0]["text"].startswith("ABC: Warnstufe 1:"))
        self.assertTrue(
            payload[1]["text"].startswith("Beispielstadt: Warnstufe 1:")
        )

    def test_region_names_are_unique_and_strip_municipality_prefixes(self):
        entities = {
            "sensor.one": {"region_name": "Gemeinde Nord"},
            "sensor.one_preliminary": {"region_name": "Gemeinde Nord"},
            "sensor.two": {"region_name": "Stadt Süd"},
            "sensor.three": {"region_name": "Hansestadt West"},
        }

        rendered = self.render_variable(
            "region_names",
            all_weather_warning_vars=list(entities),
            state_attr=lambda entity_id, attribute: entities[entity_id].get(attribute),
        )

        self.assertEqual(rendered, "['Nord', 'Süd', 'West']")
        self.assertTrue(
            self.render_boolean(
                "show_region_name", region_names=["Nord", "Süd", "West"]
            )
        )
        self.assertFalse(
            self.render_boolean("show_region_name", region_names=["Nord"])
        )

    def test_current_and_preliminary_sensor_for_same_region_need_no_prefix(self):
        entities = {
            "sensor.dwd_warning": self.sample,
            "sensor.dwd_preliminary": self.sample,
        }
        context = self.payload_context(
            entities,
            weather_preliminary_warning_vars=["sensor.dwd_preliminary"],
            show_region_name=False,
        )

        payload = json.loads(self.render_variable("payload", **context))

        self.assertEqual(len(payload), 2)
        self.assertTrue(payload[0]["text"].startswith("Warnstufe 1:"))
        self.assertTrue(payload[1]["text"].startswith("Vorwarnstufe 1:"))
        self.assertNotIn("ABC:", payload[0]["text"])
        self.assertNotIn("ABC:", payload[1]["text"])

    def test_no_warning_renders_empty_payload(self):
        context = self.payload_context(
            {"sensor.dwd_warning": {"warning_count": 0}}
        )

        self.assertEqual(self.render_variable("payload", **context), "")

    def test_expired_warning_renders_empty_payload(self):
        context = self.payload_context(
            {"sensor.dwd_warning": self.sample},
            current_timestamp=datetime.fromisoformat(
                "2026-08-05T17:00:01+00:00"
            ).timestamp(),
        )

        self.assertEqual(self.render_variable("payload", **context), "")

    def test_warning_without_end_time_renders_empty_payload(self):
        warning = copy.deepcopy(self.sample)
        warning["warning_1_end"] = None

        context = self.payload_context({"sensor.dwd_warning": warning})

        self.assertEqual(self.render_variable("payload", **context), "")

    def test_region_change_is_a_relevant_payload_change(self):
        previous = copy.deepcopy(self.sample)
        current = copy.deepcopy(self.sample)
        current["region_name"] = "Stadt Andere Region"

        should_publish = self.render_boolean(
            "should_publish",
            send_on_change_only=True,
            show_details=False,
            warning_level_to_show=1,
            trigger=state_trigger("warning_changed", current, previous),
        )

        self.assertTrue(should_publish)

    def test_device_prefixes_use_ng_discovery_sensor(self):
        device_entities = {
            "device-one": ["sensor.clock_one_mqtt_prefix", "sensor.clock_one_ip"],
            "device-two": ["sensor.clock_two_mqtt_prefix"],
            "invalid": ["sensor.unrelated"],
        }
        states = {
            "sensor.clock_one_mqtt_prefix": "clock-one",
            "sensor.clock_two_mqtt_prefix": "clock-two",
        }

        rendered = self.render_variable(
            "device_prefixes",
            device_ids=["device-one", "device-two", "invalid"],
            device_entities=lambda device_id: device_entities[device_id],
            states=lambda entity_id: states.get(entity_id, "unknown"),
        )

        self.assertEqual(rendered, "['clock-one', 'clock-two']")

    def test_actions_use_only_awtrix_ng_topics(self):
        rendered_actions = json.dumps(self.blueprint["actions"])

        self.assertIn("/cmd/apps/pushed/", rendered_actions)
        self.assertEqual(rendered_actions.count("/cmd/apps/pushed/"), 2)
        self.assertIn("/cmd/audio/play", rendered_actions)
        self.assertNotIn("/custom/", rendered_actions)
        self.assertNotIn("/rtttl", rendered_actions)

    def test_actions_clear_indexed_apps_before_publishing_current_payload(self):
        sequence = self.blueprint["actions"][0]["repeat"]["sequence"]
        clear_action = sequence[1]
        publish_if = sequence[2]

        self.assertEqual(clear_action["action"], "mqtt.publish")
        self.assertEqual(clear_action["data"]["payload"], "")
        self.assertEqual(
            clear_action["data"]["topic"],
            "{{ repeat.item }}/cmd/apps/pushed/{{ app_topic }}",
        )
        self.assertEqual(
            publish_if["if"][0]["value_template"], "{{ payload != '' }}"
        )
        self.assertEqual(
            publish_if["then"][0]["data"]["payload"], "{{ payload }}"
        )

    def test_availability_trigger_is_limited_to_selected_prefixes(self):
        selected = self.render_boolean(
            "is_selected_device_trigger",
            trigger=SimpleNamespace(
                id="awtrix_online", topic="clock-one/availability"
            ),
            device_prefixes=["clock-one"],
        )
        unrelated = self.render_boolean(
            "is_selected_device_trigger",
            trigger=SimpleNamespace(
                id="awtrix_online", topic="other-clock/availability"
            ),
            device_prefixes=["clock-one"],
        )

        self.assertTrue(selected)
        self.assertFalse(unrelated)

    def should_publish(self, trigger, send_on_change_only=True, unavailable=False):
        return self.render_boolean(
            "should_publish",
            send_on_change_only=send_on_change_only,
            sensors_unavailable=unavailable,
            show_details=False,
            warning_level_to_show=1,
            trigger=trigger,
        )

    def test_sensor_outage_keeps_the_displayed_warning(self):
        outage = state_trigger("warning_changed", previous=self.sample)
        outage.to_state = unavailable_state()

        for change_only in (True, False):
            with self.subTest(send_on_change_only=change_only):
                self.assertFalse(self.should_publish(outage, change_only, True))
                self.assertFalse(
                    self.should_publish(
                        state_trigger("refresh"), change_only, True
                    )
                )
                self.assertTrue(
                    self.should_publish(state_trigger("refresh"), change_only)
                )

    def test_sensor_recovery_publishes_without_beep(self):
        for current in (self.sample, {"warning_count": 0}):
            recovery = state_trigger("warning_changed", current)
            for previous in (unavailable_state(), None):
                recovery.from_state = previous
                with self.subTest(current=current, previous=previous):
                    self.assertTrue(self.should_publish(recovery))
                    self.assertFalse(
                        self.render_boolean(
                            "should_beep",
                            play_beep=True,
                            warning_level_to_show=1,
                            trigger=recovery,
                        )
                    )

    def test_sensors_unavailable_detects_any_missing_sensor(self):
        states = {"sensor.one": "0", "sensor.two": "unavailable"}
        self.environment.filters["states"] = lambda entity_id: states.get(
            entity_id, "unknown"
        )
        for sensors, expected in (
            (["sensor.one"], False),
            (["sensor.one", "sensor.two"], True),
            (["sensor.missing"], True),
        ):
            with self.subTest(sensors=sensors):
                self.assertEqual(
                    self.render_boolean(
                        "sensors_unavailable", all_weather_warning_vars=sensors
                    ),
                    expected,
                )

    def test_dwd_warning_types_use_matching_icons(self):
        icons = {
            "ww-wind": [11, 12, 13, 14, 15, 16, 51, 56, 57, 58],
            "ww-thunderstorm": [31, 90, 91, 92, 93, 95, 96],
            "ww-generic": [79, 98, 99],
        }
        for icon, warning_types in icons.items():
            for warning_type in warning_types:
                warning = copy.deepcopy(self.sample)
                warning["warning_1_type"] = warning_type
                with self.subTest(warning_type=warning_type):
                    payload = json.loads(
                        self.render_variable(
                            "payload", **self.payload_context({"sensor.dwd_warning": warning})
                        )
                    )
                    self.assertEqual(payload["icon"], icon)

    def test_beep_only_for_new_or_escalated_warning(self):
        escalated = copy.deepcopy(self.sample)
        escalated["warning_1_level"] = 2
        for current, previous, expected in (
            (self.sample, {"warning_count": 0}, True),
            (escalated, self.sample, True),
            (self.sample, self.sample, False),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(
                    self.render_boolean(
                        "should_beep",
                        play_beep=True,
                        warning_level_to_show=1,
                        trigger=state_trigger("warning_changed", current, previous),
                    ),
                    expected,
                )


if __name__ == "__main__":
    unittest.main()
