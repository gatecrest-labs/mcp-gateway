"""Renders the Helm chart and checks what Kubernetes will be told."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

CHART = Path(__file__).resolve().parents[1] / "charts" / "mcp-gateway"
HELM = shutil.which("helm")

pytestmark = pytest.mark.skipif(HELM is None, reason="helm is not installed")


def _deployment() -> str:
    args = [HELM, "template", "mcp-gateway", str(CHART), "--show-only", "templates/deployment.yaml"]
    args += ["--set", "image.repository=registry.example/mcp-gateway", "--set", "image.tag=test"]
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout  # noqa: S603


def test_token_file_follows_secret_updates():
    # Kubernetes never updates a subPath mount, so a revoked token would keep working.
    mounts = re.findall(r"- name: (secret-files\S*)\n((?: {14}\S.*\n)+)", _deployment())
    assert mounts, "the gateway token file is not mounted"
    for _, settings in mounts:
        assert "subPath" not in settings
        assert "mountPath: /app/secrets\n" in settings
