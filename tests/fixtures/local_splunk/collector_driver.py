"""Run the candidate GitHub collector in a network-isolated container."""

import importlib.util
import json
from pathlib import Path
import sys
import tarfile
import types

ROOT = Path("/tmp/collector")
ROOT.mkdir(parents=True, exist_ok=True)
archive = Path("/tmp/github.spl")
code = ROOT / "code"
with tarfile.open(archive) as package:
    for member in package.getmembers():
        if member.name.startswith("Splunk_TA_github/bin/") and member.isfile():
            package.extract(member, code, filter="data")
bin_dir = code / "Splunk_TA_github/bin"
sys.path.insert(0, str(bin_dir))

checkpoints = {}
checkpoint_store = {}
events = []


class EventWriter:
    def create_event(self, **kwargs):
        events.append(json.loads(kwargs["data"]))
        return kwargs

    def write_events(self, _events):
        return None


utils = types.ModuleType("Splunk_TA_github_utils")


def save_checkpoint(logger, session, value, key):
    checkpoints[key] = dict(value)
    checkpoint_store[key] = dict(value)


utils.checkpoint_handler = save_checkpoint
utils.write_event = lambda *args: events.append(args[2]) or True
sys.modules[utils.__name__] = utils
const = types.ModuleType("Splunk_TA_github_consts")
const.GITHUB_AUDIT_LOG_ENDPOINT = "https://mock.github/{}/{}"
const.GITHUB_AUDIT_LOG_SOURCE_TYPE = "github:cloud:audit"
const.GITHUB_USER_SOURCE_TYPE = "github:cloud:user"
const.GITHUB_CS_ALERT_SOURCE_TYPE = "github:cloud:code:scanning:alerts"
const.GITHUB_DB_ALERT_SOURCE_TYPE = "github:cloud:dependabot:alerts"
const.GITHUB_SS_ALERT_SOURCE_TYPE = "github:cloud:secret:scanning:alerts"
const.UCC_EXECPTION_EXE_LABEL = "{}"
sys.modules[const.__name__] = const
sys.modules["import_declare_test"] = types.ModuleType("import_declare_test")
alerts = types.ModuleType("Splunk_TA_github_alert_utils")
alerts.AlertUtils = object
sys.modules[alerts.__name__] = alerts
error = types.ModuleType("splunktaucclib.rest_handler.error")
error.RestError = type("RestError", (Exception,), {})
sys.modules["splunktaucclib"] = types.ModuleType("splunktaucclib")
sys.modules["splunktaucclib.rest_handler"] = types.ModuleType("rest_handler")
sys.modules[error.__name__] = error
mod = types.ModuleType("solnlib.modular_input")
mod.checkpointer = types.SimpleNamespace(
    KVStoreCheckpointer=lambda *args: types.SimpleNamespace(
        get=lambda key: checkpoint_store.get(key)
    )
)
mod.event_writer = types.SimpleNamespace(ClassicEventWriter=EventWriter)
sys.modules["solnlib"] = types.ModuleType("solnlib")
sys.modules["solnlib.modular_input"] = mod
log = types.ModuleType("solnlib.log")
log.log_exception = lambda *args, **kwargs: None
log.events_ingested = lambda *args, **kwargs: None
sys.modules["solnlib.log"] = log

spec = importlib.util.spec_from_file_location(
    "collector", bin_dir / "Splunk_TA_github_connect.py"
)
collector = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(collector)


class Response:
    ok = True

    def __init__(self, entries, next_after=None):
        self._entries = entries
        self.links = (
            {}
            if next_after is None
            else {"next": {"url": f"https://mock.github/?after={next_after}"}}
        )

    def json(self):
        return self._entries


class Logger:
    def info(self, message):
        pass

    def debug(self, message):
        pass

    def error(self, message):
        pass


responses = iter([Response([{"id": 1}], "cursor-2"), Response([{"id": 2}])])
input_params = {
    "name": "github://audit",
    "account": "org",
    "index": "main",
    "events_type": "audit",
    "start_date": "",
}
instance = collector.GitHubConnect(
    {
        "security_token": "synthetic",
        "proxies": {},
        "session_key": "session",
        "input_params": input_params,
        "logger": Logger(),
        "account_name": "org",
    }
)
request_params = []
instance.make_api_call = lambda **kwargs: (
    request_params.append(kwargs["params"].copy()) or next(responses)
)
instance.collect_audit_data("organizations", "org")
assert [event["id"] for event in events] == [1, 2]
assert checkpoints["github://audit"]["last_after"] == "cursor-2"
assert checkpoints["github://audit"]["last_count"] == 1
assert request_params[0]["after"] == ""
assert request_params[1]["after"] == "cursor-2"
assert instance.headers["Authorization"] == "Bearer synthetic"

checkpoint_store.clear()
checkpoints.clear()
events.clear()
first = collector.GitHubConnect(
    {
        "security_token": "synthetic",
        "proxies": {},
        "session_key": "session",
        "input_params": input_params,
        "logger": Logger(),
        "account_name": "org",
    }
)
mid_page = iter(
    [Response([{"id": 10}], "cursor-retry"), RuntimeError("temporary API failure")]
)
retry_params = []


def fail_mid_page(**kwargs):
    retry_params.append(kwargs["params"].copy())
    response = next(mid_page)
    if isinstance(response, Exception):
        raise response
    return response


first.make_api_call = fail_mid_page
try:
    first.collect_audit_data("organizations", "org")
except RuntimeError:
    pass
else:
    raise AssertionError("mid-page API failure was swallowed")
assert checkpoint_store["github://audit"]["last_after"] == "cursor-retry"
second = collector.GitHubConnect(
    {
        "security_token": "synthetic",
        "proxies": {},
        "session_key": "session",
        "input_params": input_params,
        "logger": Logger(),
        "account_name": "org",
    }
)
resumed = []


def resume(**kwargs):
    resumed.append(kwargs["params"].copy())
    return Response([{"id": 11}])


second.make_api_call = resume
second.collect_audit_data("organizations", "org")
assert retry_params[1]["after"] == "cursor-retry"
assert resumed[0]["after"] == "cursor-retry"
assert [event["id"] for event in events] == [10, 11]
print(
    json.dumps(
        {
            "events": 2,
            "checkpoint": checkpoint_store["github://audit"],
            "authorization": second.headers["Authorization"],
            "resume_after": resumed[0]["after"],
        }
    )
)
