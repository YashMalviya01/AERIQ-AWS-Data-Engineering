"""Run bundled cfn-lint offline, then validate local ASL graph integrity.

Execute with the Python interpreter supplied by the installed SAM CLI (it
includes cfn-lint/PyYAML). No AWS API validation or schema downloads are allowed.
"""
import json
import os
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def validate_graph(machine):
    states = machine["States"]
    assert machine["StartAt"] in states
    edges = {}
    for name, state in states.items():
        assert state["Type"] in {"Task", "Choice", "Succeed", "Fail", "Pass", "Wait", "Parallel", "Map"}
        targets = [state[k] for k in ("Next", "Default") if k in state]
        targets += [choice["Next"] for choice in state.get("Choices", [])]
        targets += [catch["Next"] for catch in state.get("Catch", [])]
        assert all(target in states for target in targets), name
        assert targets or state.get("End") or state["Type"] in {"Succeed", "Fail"}, name
        edges[name] = targets
    visited, pending = set(), [machine["StartAt"]]
    while pending:
        name = pending.pop()
        if name not in visited:
            visited.add(name)
            pending.extend(edges[name])
    assert visited == set(states), "Unreachable states"
    return len(states)


def main():
    os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
    os.environ["AWS_DEFAULT_REGION"] = "ap-southeast-2"
    def denied(*args, **kwargs):
        raise RuntimeError("Network disabled during infrastructure validation")
    socket.socket.connect = denied
    import cfnlint.api
    templates = [ROOT / "template.yaml", *sorted((ROOT / "infrastructure").glob("*/template.yaml"))]
    errors, warnings = [], []
    for path in templates:
        for match in cfnlint.api.lint(path.read_text(), regions=["ap-southeast-2"]):
            item = {"file": str(path.relative_to(ROOT)), "rule": match.rule.id,
                    "line": match.linenumber, "message": match.message}
            (errors if match.rule.id.startswith("E") else warnings).append(item)
    state_count = validate_graph(json.loads((ROOT / "infrastructure/orchestration/state_machine.asl.json").read_text()))
    print(json.dumps({"templates": len(templates), "asl_states": state_count, "errors": errors, "warnings": warnings, "network_disabled": True}, indent=2))
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
