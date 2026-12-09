from flowstate.engine import build_conversation_messages, CODING_SYSTEM_PROMPT


def test_conversation_includes_coding_system_prompt_and_project_context():
    messages = build_conversation_messages(
        [{"role": "user", "content": "Fix the parser"}],
        project_context="parser.py contains the parser",
        context_size=8192,
        max_output_tokens=1024,
    )
    assert messages[0]["role"] == "system"
    assert CODING_SYSTEM_PROMPT in messages[0]["content"]
    assert "parser.py contains the parser" in messages[0]["content"]
    assert messages[-1] == {"role": "user", "content": "Fix the parser"}


def test_conversation_budget_keeps_recent_turns():
    history = [
        {"role": "user", "content": "old " * 3000},
        {"role": "assistant", "content": "old answer " * 3000},
        {"role": "user", "content": "recent question"},
        {"role": "assistant", "content": "recent answer"},
        {"role": "user", "content": "latest question"},
    ]
    messages = build_conversation_messages(
        history, context_size=2048, max_output_tokens=512
    )
    combined = "\n".join(message["content"] for message in messages)
    assert "latest question" in combined
    assert "recent question" in combined
    assert "old old old" not in combined
    assert messages[0]["role"] == "system"


def test_conversation_keeps_latest_message_when_it_exceeds_budget():
    latest = "x" * 12000
    messages = build_conversation_messages(
        [{"role": "user", "content": latest}],
        context_size=1024,
        max_output_tokens=256,
    )
    assert latest.endswith(messages[-1]["content"])
    assert len(messages[0]["content"]) + len(messages[-1]["content"]) <= 2048
