"""Run the generated fixture with the real SDK and an in-memory checkpoint service."""

import importlib.util
import io
import json
import sys
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree


def main():
    # The collector source is also build input. Keep Python caches outside that tree.
    sys.dont_write_bytecode = True
    project = Path(__file__).resolve().parents[1]
    if len(sys.argv) > 2:
        raise SystemExit("usage: check_ucc_fixture.py [unpacked-app-directory]")
    if len(sys.argv) == 2:
        app_root = Path(sys.argv[1]).resolve()
        shipped_lib = app_root / "lib"
        if not shipped_lib.is_dir():
            raise SystemExit("Expected a lib directory in the unpacked app")
        sys.path.insert(0, str(shipped_lib))
    else:
        app_id = json.loads((project / "project.json").read_text())["app_id"]
        app_root = project / app_id / "package"
    from splunklib.modularinput import EventWriter, InputDefinition

    path = app_root / "bin/sample_input_helper.py"
    spec = importlib.util.spec_from_file_location("fixture_input", path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    # Splunk normally omits disabled stanzas from the invocation altogether.
    definition = InputDefinition.parse(
        io.StringIO(
            "<input><session_key>fixture</session_key><configuration>"
            '<stanza name="sample_input://a"><param name="index">qa</param></stanza>'
            '<stanza name="sample_input://b"><param name="index">qa</param></stanza>'
            '<stanza name="sample_input://off"><param name="disabled">1</param></stanza>'
            "</configuration></input>"
        )
    )
    checkpoints = {}

    class Store:
        def get(self, key):
            return checkpoints.get(key)

        def update(self, key, value):
            checkpoints[key] = value

    for expected_cursor in (0, 1):
        output = io.StringIO()
        writer = EventWriter(output=output)
        with patch.object(
            helper.checkpointer, "KVStoreCheckpointer", return_value=Store()
        ):
            helper.stream_events(definition, writer)
        writer.close()
        events = ElementTree.fromstring(output.getvalue()).findall("event")
        actual = [
            (event.get("stanza"), json.loads(event.findtext("data"))["cursor"])
            for event in events
        ]
        expected = [
            ("sample_input://a", expected_cursor),
            ("sample_input://b", expected_cursor),
        ]
        if actual != expected or any(e.findtext("index") != "qa" for e in events):
            raise ValueError(f"Unexpected emitted fixture events: {actual}")
    print(
        "Verified two independent cursors across two polls and zero events for the disabled input."
    )


if __name__ == "__main__":
    main()
