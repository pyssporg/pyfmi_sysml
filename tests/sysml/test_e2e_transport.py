"""End-to-end UDP exchange: one part definition, a sender and a receiver FMU.

The test drives two separately built models from one interface as two
processes.  The sender publishes the scenario on its input value references;
the receiver differs only by ``BuildConfig(role="receiver")`` and copies the
decoded FMI inputs back into its shell.  Both endpoints carry the same spec, so
names, value references, data types, step size, and the wire model id match.

A raw ``payload_format`` mismatch is injected from Python and must be dropped:
the receiver keeps the values it had after the good exchange.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import textwrap
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from conftest import compile_runner, free_udp_port, skip_reason

from pyfmi_interop import model_from_dict, wire
from pyfmi_interop.builder import build_model
from pyfmi_interop.codegen import generate_model
from pyfmi_interop.core import BuildConfig
from pyfmi_interop.serialization import packed

pytestmark = [pytest.mark.cpp, pytest.mark.system, pytest.mark.sysml]

_PROTOC = shutil.which("protoc")

_FIXTURE = textwrap.dedent(
    """\
    package Exchange {
      private import ScalarValues::*;
      private import PysspCore::*;

      port def Command {
        attribute demand : Real;
        attribute mode : Integer;
        attribute enabled : Boolean;
      }

      port def Status {
        attribute actual : Real;
        attribute code : Integer;
        attribute ok : Boolean;
      }

      part def Exchange {
        in port command : Command;
        out port status : Status;
      }

      part def Root {
        part exchange : Exchange;
      }
    }
    """
)

_RUNNER = textwrap.dedent(
    r"""
    #include "fmi2Functions.h"

    #include <chrono>
    #include <cstdarg>
    #include <cstdio>
    #include <cstdlib>
    #include <cstring>
    #include <fstream>
    #include <string>
    #include <thread>
    #include <vector>

    namespace {

    struct RealArg { fmi2ValueReference vr; fmi2Real value; };
    struct IntArg { fmi2ValueReference vr; fmi2Integer value; };
    struct BoolArg { fmi2ValueReference vr; fmi2Boolean value; };
    struct StringArg { fmi2ValueReference vr; std::string value; };

    void logger(fmi2ComponentEnvironment, fmi2String instance, fmi2Status,
                fmi2String category, fmi2String message, ...) {
        std::fprintf(stderr, "[%s] %s: ", instance ? instance : "?",
                     category ? category : "");
        va_list args;
        va_start(args, message);
        std::vfprintf(stderr, message, args);
        va_end(args);
        std::fprintf(stderr, "\n");
    }

    [[noreturn]] void fail(const char* what) {
        std::fprintf(stderr, "runner error: %s\n", what);
        std::exit(2);
    }

    void expect(fmi2Status status, const char* what) {
        if (status != fmi2OK && status != fmi2Warning) {
            fail(what);
        }
    }

    void* allocate_memory(std::size_t count, std::size_t size) {
        return std::malloc(count * size);
    }

    void free_memory(void* pointer) { std::free(pointer); }

    bool parse_vr(const char* text, fmi2ValueReference& vr, double& value) {
        char* end = nullptr;
        vr = static_cast<fmi2ValueReference>(std::strtoul(text, &end, 10));
        if (end == text || *end != '=') {
            return false;
        }
        value = std::strtod(end + 1, &end);
        return *end == '\0';
    }

    bool exists(const std::string& path) {
        std::ifstream stream(path);
        return stream.good();
    }

    void wait_for(const std::string& path) {
        for (int attempt = 0; attempt < 4000; ++attempt) {
            if (exists(path)) {
                return;
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(5));
        }
        fail("timed out waiting for a marker file");
    }

    }  // namespace

    int main(int argc, char** argv) {
        unsigned steps = 0;
        unsigned steps2 = 0;
        double step_size = 0.001;
        bool ready_after_exit = false;
        std::string guid = fmi2TypesPlatform;
        std::string ready_file;
        std::string await_before;
        std::string phase1_file;
        std::string await_after;
        std::vector<RealArg> set_real;
        std::vector<IntArg> set_int;
        std::vector<BoolArg> set_bool;
        std::vector<StringArg> set_string;
        std::vector<RealArg> get_real;
        std::vector<IntArg> get_int;
        std::vector<BoolArg> get_bool;

        for (int index = 1; index < argc; ++index) {
            const std::string arg = argv[index];
            auto next = [&](const char* name) -> const char* {
                if (index + 1 >= argc) {
                    fail(name);
                }
                return argv[++index];
            };
            if (arg == "--steps") {
                steps = static_cast<unsigned>(std::strtoul(next("--steps"), nullptr, 10));
            } else if (arg == "--steps2") {
                steps2 = static_cast<unsigned>(std::strtoul(next("--steps2"), nullptr, 10));
            } else if (arg == "--step-size") {
                step_size = std::strtod(next("--step-size"), nullptr);
            } else if (arg == "--ready-file") {
                ready_file = next("--ready-file");
            } else if (arg == "--guid") {
                guid = next("--guid");
            } else if (arg == "--ready-after-exit") {
                ready_after_exit = true;
            } else if (arg == "--await-before") {
                await_before = next("--await-before");
            } else if (arg == "--phase1-file") {
                phase1_file = next("--phase1-file");
            } else if (arg == "--await-after") {
                await_after = next("--await-after");
            } else if (arg == "--set-real") {
                RealArg item{};
                double value = 0.0;
                if (!parse_vr(next("--set-real"), item.vr, value)) {
                    fail("bad --set-real");
                }
                item.value = value;
                set_real.push_back(item);
            } else if (arg == "--set-int") {
                IntArg item{};
                double value = 0.0;
                if (!parse_vr(next("--set-int"), item.vr, value)) {
                    fail("bad --set-int");
                }
                item.value = static_cast<fmi2Integer>(value);
                set_int.push_back(item);
            } else if (arg == "--set-bool") {
                BoolArg item{};
                double value = 0.0;
                if (!parse_vr(next("--set-bool"), item.vr, value)) {
                    fail("bad --set-bool");
                }
                item.value = value != 0.0 ? fmi2True : fmi2False;
                set_bool.push_back(item);
            } else if (arg == "--set-string") {
                StringArg item{};
                const std::string text = next("--set-string");
                const std::size_t equals = text.find('=');
                if (equals == std::string::npos) {
                    fail("bad --set-string");
                }
                item.vr = static_cast<fmi2ValueReference>(
                    std::strtoul(text.substr(0, equals).c_str(), nullptr, 10));
                item.value = text.substr(equals + 1);
                set_string.push_back(item);
            } else if (arg == "--get-real") {
                RealArg item{};
                item.vr = static_cast<fmi2ValueReference>(
                    std::strtoul(next("--get-real"), nullptr, 10));
                get_real.push_back(item);
            } else if (arg == "--get-int") {
                IntArg item{};
                item.vr = static_cast<fmi2ValueReference>(
                    std::strtoul(next("--get-int"), nullptr, 10));
                get_int.push_back(item);
            } else if (arg == "--get-bool") {
                BoolArg item{};
                item.vr = static_cast<fmi2ValueReference>(
                    std::strtoul(next("--get-bool"), nullptr, 10));
                get_bool.push_back(item);
            } else {
                fail("unknown argument");
            }
        }

        fmi2CallbackFunctions callbacks{};
        callbacks.logger = logger;
        callbacks.allocateMemory = allocate_memory;
        callbacks.freeMemory = free_memory;
        callbacks.stepFinished = nullptr;

        fmi2Component component = fmi2Instantiate(
            "runner", fmi2CoSimulation, guid.c_str(), "file:///tmp",
            &callbacks, fmi2False, fmi2True);
        if (component == nullptr) {
            fail("fmi2Instantiate failed");
        }

        expect(fmi2SetupExperiment(component, fmi2False, 0.0, 0.0, fmi2False, 0.0),
               "fmi2SetupExperiment");
        expect(fmi2EnterInitializationMode(component), "fmi2EnterInitializationMode");
        // The legacy facade opens the transport in fmi2EnterInitializationMode;
        // the psysml2 FMI layer opens it from the initialize hook, which runs
        // in fmi2ExitInitializationMode.  The marker moves with it.
        if (!ready_after_exit && !ready_file.empty()) {
            std::ofstream(ready_file) << "ready\n";
        }
        if (!ready_after_exit && !await_before.empty()) {
            wait_for(await_before);
        }
        for (const RealArg& item : set_real) {
            fmi2ValueReference vr = item.vr;
            expect(fmi2SetReal(component, &vr, 1, &item.value), "fmi2SetReal");
        }
        for (const IntArg& item : set_int) {
            fmi2ValueReference vr = item.vr;
            expect(fmi2SetInteger(component, &vr, 1, &item.value), "fmi2SetInteger");
        }
        for (const BoolArg& item : set_bool) {
            fmi2ValueReference vr = item.vr;
            expect(fmi2SetBoolean(component, &vr, 1, &item.value), "fmi2SetBoolean");
        }
        for (const StringArg& item : set_string) {
            fmi2ValueReference vr = item.vr;
            const char* value = item.value.c_str();
            expect(fmi2SetString(component, &vr, 1, &value), "fmi2SetString");
        }
        expect(fmi2ExitInitializationMode(component), "fmi2ExitInitializationMode");
        if (ready_after_exit && !ready_file.empty()) {
            std::ofstream(ready_file) << "ready\n";
        }
        if (ready_after_exit && !await_before.empty()) {
            wait_for(await_before);
        }

        double time_s = 0.0;
        auto run = [&](unsigned count) {
            for (unsigned index = 0; index < count; ++index) {
                expect(fmi2DoStep(component, time_s, step_size, fmi2True), "fmi2DoStep");
                time_s += step_size;
            }
        };
        auto emit = [&](const char* phase) {
            for (const RealArg& item : get_real) {
                fmi2ValueReference vr = item.vr;
                fmi2Real value = 0.0;
                expect(fmi2GetReal(component, &vr, 1, &value), "fmi2GetReal");
                std::printf("%s real %u %.17g\n", phase, vr, value);
            }
            for (const IntArg& item : get_int) {
                fmi2ValueReference vr = item.vr;
                fmi2Integer value = 0;
                expect(fmi2GetInteger(component, &vr, 1, &value), "fmi2GetInteger");
                std::printf("%s integer %u %d\n", phase, vr, static_cast<int>(value));
            }
            for (const BoolArg& item : get_bool) {
                fmi2ValueReference vr = item.vr;
                fmi2Boolean value = fmi2False;
                expect(fmi2GetBoolean(component, &vr, 1, &value), "fmi2GetBoolean");
                std::printf("%s boolean %u %d\n", phase, vr,
                            value == fmi2True ? 1 : 0);
            }
            std::fflush(stdout);
        };

        run(steps);
        emit("P1");
        if (!phase1_file.empty()) {
            std::ofstream(phase1_file) << "phase1\n";
        }
        if (steps2 > 0) {
            if (!await_after.empty()) {
                wait_for(await_after);
            }
            run(steps2);
            emit("P2");
        }

        fmi2Terminate(component);
        fmi2FreeInstance(component);
        return 0;
    }
    """
)


_SKIP = skip_reason()


@pytest.fixture(scope="module")
def source_model(tmp_path_factory):
    pytest.importorskip("pycps_sysml")
    pytest.importorskip("pyfmi_interfaces")
    import pyfmi_sysml as sysml

    source = tmp_path_factory.mktemp("sysml") / "exchange.sysml"
    source.write_text(_FIXTURE, encoding="utf-8")
    return sysml.load_model(source, name="ExchangeModel")


def _wire_signals(model_dir: Path) -> tuple[dict, list[dict]]:
    document = json.loads((model_dir / "wire.json").read_text(encoding="utf-8"))
    return document, document["signals"]


def _model_document(model_dir: Path) -> dict:
    return json.loads((model_dir / "model.json").read_text(encoding="utf-8"))


def _vrs(document: dict) -> dict[str, int]:
    return {
        signal["name"]: signal["fmi_value_reference"]
        for signal in document["signals"]
    }


def _scenario(signals: list[dict], direction: str) -> dict[str, object]:
    values: dict[str, object] = {}
    for index, signal in enumerate(
        sorted((item for item in signals if item["direction"] == direction),
               key=lambda item: item["id"])
    ):
        if signal["data_type"] == "real":
            values[signal["name"]] = 12.5 + index
        elif signal["data_type"] == "integer":
            values[signal["name"]] = 7 + index
        elif signal["data_type"] == "boolean":
            values[signal["name"]] = 1
        else:  # pragma: no cover - the fixture has no string fields
            values[signal["name"]] = f"value-{index}"
    return values


def _setter_args(
    signals: list[dict], values: dict[str, object], vrs: dict[str, int]
) -> list[str]:
    args: list[str] = []
    for signal in signals:
        if signal["name"] not in values:
            continue
        flag = {
            "real": "--set-real",
            "integer": "--set-int",
            "boolean": "--set-bool",
            "string": "--set-real",
        }[signal["data_type"]]
        value = values[signal["name"]]
        args.extend([flag, f"{vrs[signal['name']]}={value}"])
    return args


def _getter_args(signals: list[dict], vrs: dict[str, int]) -> list[str]:
    args: list[str] = []
    for signal in signals:
        flag = {
            "real": "--get-real",
            "integer": "--get-int",
            "boolean": "--get-bool",
            "string": "--get-real",
        }[signal["data_type"]]
        args.extend([flag, str(vrs[signal["name"]])])
    return args


def _parse(stdout: str) -> dict[str, dict[tuple[str, int], object]]:
    phases: dict[str, dict[tuple[str, int], object]] = {}
    for line in stdout.splitlines():
        parts = line.split()
        if len(parts) != 4 or parts[0] not in {"P1", "P2"}:
            continue
        phase, kind, vr, raw = parts
        key = (kind, int(vr))
        if kind == "real":
            phases.setdefault(phase, {})[key] = float(raw)
        elif kind == "integer":
            phases.setdefault(phase, {})[key] = int(raw)
        else:
            phases.setdefault(phase, {})[key] = bool(int(raw))
    return phases


def _build_model(model, directory: Path, role: str, serialization: str) -> Path:
    source = generate_model(
        model,
        directory,
        BuildConfig(serialization=serialization, role=role),
    )
    return build_model(source, directory / "build")


def _start(command: list[str], env: dict[str, str]) -> subprocess.Popen:
    return subprocess.Popen(
        command,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _wait_for(path: Path, process: subprocess.Popen, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            return
        if process.poll() is not None:
            out, err = process.communicate()
            raise AssertionError(f"process exited early:\n{out}\n{err}")
        time.sleep(0.005)
    process.kill()
    out, err = process.communicate()
    raise AssertionError(f"timed out waiting for {path}:\n{out}\n{err}")


def _run_exchange(model, tmp_path: Path, serialization: str) -> None:
    sender_dir = tmp_path / f"sender_{serialization}"
    receiver_dir = tmp_path / f"receiver_{serialization}"
    sender_library = _build_model(model, sender_dir, "sender", serialization)
    receiver_library = _build_model(model, receiver_dir, "receiver", serialization)
    sender_runner = compile_runner(sender_dir, sender_library, _RUNNER)
    receiver_runner = compile_runner(receiver_dir, receiver_library, _RUNNER)

    sender_wire, sender_signals = _wire_signals(sender_dir)
    receiver_wire, receiver_signals = _wire_signals(receiver_dir)
    assert sender_wire["model_id"] == receiver_wire["model_id"]

    sender_model = _model_document(sender_dir)
    receiver_model = _model_document(receiver_dir)
    sender_vrs = _vrs(sender_model)
    receiver_vrs = _vrs(receiver_model)
    guid = sender_model["guid"]

    # Both endpoints carry the same interface; only the role differs.  The
    # receiver role copies the decoded FMI inputs back into its shell, so the
    # signals it receives are its inputs.
    inputs = [item for item in sender_signals if item["direction"] == "input"]
    received = [item for item in receiver_signals if item["direction"] == "input"]
    assert [item["name"] for item in inputs] == [
        item["name"] for item in received
    ]
    scenario = _scenario(sender_signals, "input")

    port = free_udp_port()
    base_env = dict(os.environ)

    ready = tmp_path / "ready"
    sender_done = tmp_path / "sender_done"
    phase1 = tmp_path / "phase1"
    poison_done = tmp_path / "poison_done"

    receiver_process = _start(
        [
            str(receiver_runner),
            "--guid",
            str(guid),
            "--ready-file",
            str(ready),
            # The transport binds when Initialization Mode is left, so the
            # ready marker (and the sender wait) must move with it; otherwise
            # the sender transmits into an unbound socket.
            "--ready-after-exit",
            "--await-before",
            str(sender_done),
            "--steps",
            "20",
            "--phase1-file",
            str(phase1),
            "--await-after",
            str(poison_done),
            "--steps2",
            "20",
            "--set-string",
            f"{receiver_vrs['transport']}=udp",
            "--set-string",
            f"{receiver_vrs['local_address']}=127.0.0.1:{port}",
            *_getter_args(received, receiver_vrs),
        ],
        base_env,
    )

    try:
        _wait_for(ready, receiver_process)

        sender_process = _start(
            [
                str(sender_runner),
                "--guid",
                str(guid),
                "--steps",
                "20",
                "--set-string",
                f"{sender_vrs['transport']}=udp",
                "--set-string",
                f"{sender_vrs['local_address']}=127.0.0.1:0",
                "--set-string",
                f"{sender_vrs['peer_address']}=127.0.0.1:{port}",
                *_setter_args(inputs, scenario, sender_vrs),
            ],
            base_env,
        )
        sender_out, sender_err = sender_process.communicate(timeout=30)
        assert sender_process.returncode == 0, sender_out + sender_err

        sender_done.write_text("done\n", encoding="utf-8")
        _wait_for(phase1, receiver_process)

        # A valid frame for this model id, but tagged with the payload format
        # the receiver does not use: the receiver must reject it on the header
        # before decoding the payload.
        poison_format = (
            wire.PayloadFormat.PACKED
            if serialization == "protobuf"
            else wire.PayloadFormat.PROTOBUF
        )
        resolved = model_from_dict(sender_model)
        poison = wire.encode(
            resolved,
            packed.encode(resolved),
            instance=99,
            sequence=1,
            timestamp_ns=0,
            payload_format=poison_format,
        )
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as poison_socket:
            for _ in range(5):
                poison_socket.sendto(poison, ("127.0.0.1", port))

        poison_done.write_text("done\n", encoding="utf-8")
        receiver_out, receiver_err = receiver_process.communicate(timeout=30)
        assert receiver_process.returncode == 0, receiver_out + receiver_err
    finally:
        if receiver_process.poll() is None:
            receiver_process.kill()
            receiver_process.communicate()

    phases = _parse(receiver_out)
    first = phases["P1"]
    second = phases["P2"]
    assert len(first) == len(received)

    for signal in received:
        key = (signal["data_type"], receiver_vrs[signal["name"]])
        expected = scenario[signal["name"]]
        assert first[key] == expected, (
            signal["name"], first[key], expected, receiver_err)
        assert second[key] == first[key], (signal["name"], second[key], first[key])
        if signal["data_type"] == "real":
            assert first[key] == first[key], "the receiver produced a NaN"


@pytest.mark.skipif(_SKIP is not None, reason=_SKIP or "")
def test_part_definition_udp_exchange_packed(source_model, tmp_path):
    """One part definition, two processes, real UDP, packed payload."""

    _run_exchange(source_model, tmp_path, "packed")


@pytest.mark.skipif(_SKIP is not None, reason=_SKIP or "")
@pytest.mark.skipif(_PROTOC is None, reason="protoc is not available")
def test_part_definition_udp_exchange_protobuf(source_model, tmp_path):
    """The same exchange with the canonical protobuf payload backend."""

    _run_exchange(source_model, tmp_path, "protobuf")


def _build_psysml2(
    parsed, directory: Path, role: str, serialization: str
) -> Path:
    from pyfmi_sysml import generate_adapter

    target = generate_adapter(
        parsed,
        directory,
        BuildConfig(serialization=serialization, role=role),
    )
    return build_model(target, directory / "build")


def _run_psysml2_exchange(tmp_path: Path, serialization: str) -> None:
    pytest.importorskip("pycps_sysml")
    pytest.importorskip("pyfmi_interfaces")
    import pyfmi_sysml as sysml

    source = tmp_path / "exchange.sysml"
    source.write_text(_FIXTURE, encoding="utf-8")
    parsed = sysml.parse(source, name="ExchangeModel")

    receiver_dir = tmp_path / f"psysml2_receiver_{serialization}"
    sender_dir = tmp_path / f"psysml2_sender_{serialization}"
    receiver_library = _build_psysml2(
        parsed, receiver_dir, "receiver", serialization
    )
    sender_library = _build_psysml2(parsed, sender_dir, "sender", serialization)
    receiver_runner = compile_runner(receiver_dir, receiver_library, _RUNNER)
    sender_runner = compile_runner(sender_dir, sender_library, _RUNNER)
    description = receiver_dir / "modelDescription.xml"
    guid = ET.parse(description).getroot().attrib["guid"]

    sender_wire = json.loads((sender_dir / "wire.json").read_text(encoding="utf-8"))
    receiver_wire = json.loads(
        (receiver_dir / "wire.json").read_text(encoding="utf-8")
    )
    assert sender_wire["model_id"] == receiver_wire["model_id"]

    by_name = {
        item["name"]: item
        for item in json.loads(
            (receiver_dir / "model.json").read_text(encoding="utf-8")
        )["signals"]
    }
    demand = by_name["command.demand"]["fmi_value_reference"]
    mode = by_name["command.mode"]["fmi_value_reference"]
    enabled = by_name["command.enabled"]["fmi_value_reference"]
    transport = by_name["transport"]["fmi_value_reference"]
    local_address = by_name["local_address"]["fmi_value_reference"]
    peer_address = by_name["peer_address"]["fmi_value_reference"]

    port = free_udp_port()
    base_env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"PYFMI_INTEROP_TRANSPORT", "PYFMI_INTEROP_TRANSPORT_ENDPOINT"}
    }

    ready = tmp_path / "psysml2_ready"
    sender_done = tmp_path / "psysml2_sender_done"

    receiver_env = dict(base_env)
    receiver_process = _start(
        [
            str(receiver_runner),
            "--guid",
            guid,
            "--ready-after-exit",
            "--ready-file",
            str(ready),
            "--await-before",
            str(sender_done),
            "--steps",
            "1",
            "--set-string",
            f"{transport}=udp",
            "--set-string",
            f"{local_address}=127.0.0.1:{port}",
            "--get-real",
            str(demand),
            "--get-int",
            str(mode),
            "--get-bool",
            str(enabled),
        ],
        receiver_env,
    )

    try:
        _wait_for(ready, receiver_process)
        sender_env = dict(base_env)
        sender_process = _start(
            [
                str(sender_runner),
                "--guid",
                guid,
                "--steps",
                "20",
                "--set-string",
                f"{transport}=udp",
                "--set-string",
                f"{local_address}=127.0.0.1:0",
                "--set-string",
                f"{peer_address}=127.0.0.1:{port}",
                "--set-real",
                f"{demand}=12.5",
                "--set-int",
                f"{mode}=7",
                "--set-bool",
                f"{enabled}=1",
            ],
            sender_env,
        )
        sender_out, sender_err = sender_process.communicate(timeout=30)
        assert sender_process.returncode == 0, sender_out + sender_err
        sender_done.write_text("done\n", encoding="utf-8")
        receiver_out, receiver_err = receiver_process.communicate(timeout=30)
        assert receiver_process.returncode == 0, receiver_out + receiver_err
    finally:
        if receiver_process.poll() is None:
            receiver_process.kill()
            receiver_process.communicate()

    phases = _parse(receiver_out)
    first = phases["P1"]
    assert first[("real", demand)] == 12.5, (receiver_out, receiver_err)
    assert first[("integer", mode)] == 7
    assert first[("boolean", enabled)] is True


@pytest.mark.skipif(_SKIP is not None, reason=_SKIP or "")
@pytest.mark.skipif(_PROTOC is None, reason="protoc is not available")
def test_psysml2_udp_exchange_protobuf(tmp_path):
    _run_psysml2_exchange(tmp_path, "protobuf")


@pytest.mark.skipif(_SKIP is not None, reason=_SKIP or "")
def test_psysml2_udp_exchange_packed(tmp_path):
    _run_psysml2_exchange(tmp_path, "packed")
