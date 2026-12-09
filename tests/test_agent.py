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
