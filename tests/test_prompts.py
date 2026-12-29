from app.prompts import EXTENSION_PROMPT, FRAMEWORK_PROMPTS, SYSTEM_PROMPT


def test_framework_has_ten_prompts():
    assert len(FRAMEWORK_PROMPTS) == 10


def test_every_prompt_has_a_name_and_text():
    for prompt in FRAMEWORK_PROMPTS:
        assert prompt["name"].strip()
        assert len(prompt["text"].strip()) > 50


def test_prompts_are_numbered_in_order():
    for number, prompt in enumerate(FRAMEWORK_PROMPTS, start=1):
        assert prompt["name"].startswith(f"{number}.")


def test_system_prompt_contains_every_framework_prompt():
    for prompt in FRAMEWORK_PROMPTS:
        assert prompt["name"] in SYSTEM_PROMPT
        assert prompt["text"] in SYSTEM_PROMPT


def test_system_prompt_contains_extension_rules_last():
    assert "## Extension Rules" in SYSTEM_PROMPT
    assert SYSTEM_PROMPT.endswith(EXTENSION_PROMPT)


def test_prompts_do_not_limit_topics():
    # The chatbot must answer anything: no prompt may restrict it to a subject.
    for phrase in ("only answer questions about", "only discuss", "refuse to answer questions about"):
        assert phrase not in SYSTEM_PROMPT.lower()