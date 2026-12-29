from __future__ import annotations

import io
import os
import pathlib

import pytest
import requests

from perutzms_overseer.domain.github import download_github_file


@pytest.mark.unit
class TestDownloadGithubFile:
    def test_error_while_saving_leaves_no_file(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ):
        def fail(*args: object) -> None:
            raise PermissionError("access denied")

        response = requests.Response()
        response.status_code = 200
        response.raw = io.BytesIO(b">sp|P1|A\nPEPTIDE\n")
        monkeypatch.setattr(requests, "get", lambda *args, **kwargs: response)
        monkeypatch.setattr(os, "replace", fail)

        with pytest.raises(PermissionError, match="access denied"):
            download_github_file("https://example.org/a.fasta", tmp_path / "a.fasta")
        assert list(tmp_path.iterdir()) == []

    def test_uses_connect_and_read_timeout(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ):
        captured: dict[str, object] = {}

        def fake_get(url: str, **kwargs: object) -> requests.Response:
            captured.update(kwargs)
            response = requests.Response()
            response.status_code = 200
            response.raw = io.BytesIO(b">sp|P1|A\nPEPTIDE\n")
            return response

        monkeypatch.setattr(requests, "get", fake_get)

        download_github_file("https://example.org/a.fasta", tmp_path / "a.fasta")
        assert captured["timeout"] == (5, 30)
