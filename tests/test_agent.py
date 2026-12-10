import subprocess

import pytest

from flowstate.agent import AgentError, AgentRunner, AgentTools
from flowstate.workspace import Workspace


def test_agent_tools_are_scoped_to_workspace(tmp_path):
    workspace = Workspace(tmp_path)
    tools = AgentTools(workspace)
    result = tools.write_file("src/new.py", "print('ok')\n")
    assert "src/new.py" in result
    assert tools.read_file("src/new.py") == "print('ok')\n"
    with pytest.raises(AgentError):
        tools.execute("run_shell", {"command": "rm -rf ."})


def test_agent_tool_rejects_path_escape(tmp_path):
    tools = AgentTools(Workspace(tmp_path))
    result = tools.execute("read_file", {"path": "../outside.txt"})
    assert "Tool error" in result


def test_agent_action_parser_accepts_final_json():
    action = AgentRunner.parse_action('{"type":"final","content":"Finished"}')
    assert action["type"] == "final"
    assert action["content"] == "Finished"


def test_agent_action_parser_rejects_unknown_action():
    with pytest.raises(AgentError):
        AgentRunner.parse_action('{"type":"shell","command":"whoami"}')


def test_agent_runner_returns_local_model_final_answer(tmp_path):
    class FakeClient:
        def complete_chat(self, *args, **kwargs):
            return '{"type":"final","content":"Task complete."}'

    runner = AgentRunner(FakeClient(), Workspace(tmp_path))
    assert runner.run_task("test-model", "Do a tiny task") == "Task complete."


def test_agent_blocks_secret_file_reads(tmp_path):
    (tmp_path / ".env").write_text("API_KEY=private")
    tools = AgentTools(Workspace(tmp_path))
    result = tools.execute("read_file", {"path": ".env"})
    assert "credential or secret files is blocked" in result
    assert ".env" not in tools.list_files()


def test_agent_action_parser_tolerates_short_preamble():
    action = AgentRunner.parse_action(
        'Next step: {"type":"final","content":"All set."}'
    )
    assert action["content"] == "All set."


def test_agent_runner_emits_progress_events(tmp_path):
    events = []

    class FakeClient:
        def __init__(self):
            self.calls = 0

        def complete_chat(self, *args, **kwargs):
            self.calls += 1
            if self.calls == 1:
                return '{"type":"tool","name":"list_files","arguments":{}}'
            return '{"type":"final","content":"Inspected."}'

    runner = AgentRunner(
        FakeClient(), Workspace(tmp_path), on_event=events.append
    )
    assert runner.run_task("test-model", "Inspect this project") == "Inspected."
    assert events[0].startswith("Agent started")
    assert any(event.startswith("Tool · list_files") for event in events)
    assert events[-1] == "Agent finished"


def test_agent_blocks_writing_secret_files(tmp_path):
    tools = AgentTools(Workspace(tmp_path))
    result = tools.execute("write_file", {"path": ".env", "content": "TOKEN=unsafe"})
    assert "Writing credential or secret files is blocked" in result
    assert not (tmp_path / ".env").exists()


def test_agent_preserves_prior_conversation_context(tmp_path):
    captured = []

    class FakeClient:
        def complete_chat(self, model, messages, **kwargs):
            captured.extend(messages)
            return '{"type":"final","content":"Continued."}'

    runner = AgentRunner(FakeClient(), Workspace(tmp_path))
    result = runner.run_task(
        "test-model",
        "Continue implementing the feature",
        context_messages=[
            {"role": "user", "content": "We are building a parser."},
            {"role": "assistant", "content": "I added tokenization."},
        ],
    )
    assert result == "Continued."
    assert captured[1]["content"] == "We are building a parser."
    assert captured[2]["content"] == "I added tokenization."
    assert captured[3]["content"] == "Continue implementing the feature"


def test_agent_hides_sensitive_directories(tmp_path):
    private = tmp_path / ".ssh"
    private.mkdir()
    (private / "id_ed25519").write_text("private")
    tools = AgentTools(Workspace(tmp_path))
    assert ".ssh" not in tools.list_files()
    result = tools.execute("read_file", {"path": ".ssh/id_ed25519"})
    assert "credential or secret files is blocked" in result


def test_agent_search_excludes_sensitive_directories(tmp_path, monkeypatch):
    captured = {}

    def fake_run(args, **kwargs):
        captured["args"] = args
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setattr("flowstate.agent.subprocess.run", fake_run)
    AgentTools(Workspace(tmp_path)).search_text("API_TOKEN")

    args = captured["args"]
    globs = {
        args[index + 1]
        for index, value in enumerate(args[:-1])
        if value == "--glob"
    }
    assert {"!**/.ssh/**", "!**/.aws/**", "!**/.gnupg/**", "!**/.kube/**"} <= globs


def test_agent_forces_tests_and_diff_review_after_edits(tmp_path, monkeypatch):
    calls = []

    def fake_run_tests(self, timeout=180):
        self.tested_revision = self.write_revision
        self.tests_passed = True
        self.last_test_result = "Exit code: 0\\n2 passed"
        calls.append("tests")
        return self.last_test_result

    def fake_git_diff(self):
        self.diff_revision = self.write_revision
        calls.append("diff")
        return "UNTRACKED FILE: created.py"

    monkeypatch.setattr(AgentTools, "run_tests", fake_run_tests)
    monkeypatch.setattr(AgentTools, "git_diff", fake_git_diff)

    class FakeClient:
        def __init__(self):
            self.requests = 0

        def complete_chat(self, *args, **kwargs):
            self.requests += 1
            if self.requests == 1:
                return (
                    '{"type":"tool","name":"write_file","arguments":'
                    '{"path":"created.py","content":"VALUE = 1\\n"}}'
                )
            return '{"type":"final","content":"Implemented."}'

    runner = AgentRunner(FakeClient(), Workspace(tmp_path))
    assert runner.run_task("test-model", "Create a file") == "Implemented."
    assert calls == ["tests", "diff"]
