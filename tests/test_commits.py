"""Exercise the shared commit header check against Git messages and ranges.

Run with make test. Use a temporary repository to preserve project history.
"""

import os
import subprocess


def check(*args):
    return subprocess.run(
        ["cz", "check", "--allowed-prefixes", *args], capture_output=True, text=True
    )


def test_incoming_commits(tmp_path, monkeypatch):
    for name in list(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)
    message = tmp_path / "message"
    message.write_text("fix(font): retain accents\n\nReason for the correction.\n")
    assert check("--commit-msg-file", message).returncode == 0
    for invalid in ("", "No type", "fix: ", "feat(): subject", "ci:no space"):
        message.write_text(invalid)
        assert check("--commit-msg-file", message).returncode != 0

    def git(*args):
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=QA",
                "-c",
                "user.email=qa@example.org",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                *args,
            ],
            check=True,
        )

    git("init", "-q")
    for subject in ("Historical subject", "Invalid incoming", "build(ci)!: change minimum runtime"):
        git("commit", "--allow-empty", "-m", subject)
    assert check("--rev-range", "HEAD^!").returncode == 0
    failure = check("--rev-range", "HEAD~2..HEAD")
    details = failure.stdout + failure.stderr
    assert (
        failure.returncode and "Invalid incoming" in details and "Historical subject" not in details
    )
