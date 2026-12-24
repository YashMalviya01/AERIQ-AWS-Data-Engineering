"""Validate artifact imports outside the checkout, without network access."""
import os
import subprocess
import sys

import pytest

from scripts.local.package_lambdas import ROOT, artifact_files, package


@pytest.mark.parametrize("target,module", [("api", "src.api.handler"), ("publisher", "src.publishing.handler")])
def test_lambda_artifact_contains_shared_contract_and_imports_in_isolation(tmp_path, target, module):
    output = package(target, tmp_path)
    contract = "src/publishing/snapshot_contract.json"
    assert (output / contract).read_bytes() == (ROOT / contract).read_bytes()
    assert not any(".env" in name or "fixtures" in name for name in artifact_files(target))
    code = f"""
import sys, socket
sys.path.insert(0, {str(output)!r})
def denied(*args, **kwargs):
    raise AssertionError('Artifact imports must not contact any service')
socket.socket.connect = denied
import {module}
from src.publishing.validation import CONTRACT
assert CONTRACT['$defs']['data']['required']
"""
    result = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path,
                            env={**os.environ, "AWS_EC2_METADATA_DISABLED": "true"},
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
