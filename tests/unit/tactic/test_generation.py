"""A model describes a tactic instead of programming it (issue #293)."""
import argparse
import asyncio

import pytest

from src.foundation.code_generation_pipeline.extraction import extract_tactic
from src.foundation.system_prompt_builder.build import build_generation_prompt
from src.foundation.system_prompt_builder.templates import load_templates
from src.orchestration.cli import generate_strategy as cli
from src.tactic import check_tactic
from src.tactic.presets import FORMATIONS, ROLES, STYLES
from src.tactic.settings import PLAYER, TEAM

GOOD = "style: low_block_counter\nformation: 4-4-2\nplayers:\n  LS: {role: target_man}\n"


@pytest.fixture(autouse=True)
def templates():
    load_templates()


def test_the_prompt_knows_everything_that_can_be_said():
    text = build_generation_prompt("4-4-2 with a target man", "tactic").text
    for name in (*TEAM, *PLAYER, *ROLES, *STYLES, *FORMATIONS):
        assert f"`{name}`" in text
    assert "### Target man" in text                                  # the page of the tactics guide
    assert "decide(" not in text and "Numbers for `tune`" not in text       # no code, no numbers
    assert len(text) < len(build_generation_prompt("", "python").text) / 2


def test_the_example_in_the_prompt_can_be_played():
    text = build_generation_prompt("", "tactic").text
    assert check_tactic(extract_tactic(text)[0]) is None


@pytest.mark.parametrize("answer, found", [
    (f"```yaml\n{GOOD}```", True),
    (f"First an idea:\n```\nsome text\n```\nand now\n```yaml\n{GOOD}```\nDone.", True),
    (f"Here it is.\n{GOOD}", True),
    ("```python\nprint(1)\n```", False),
    ("I cannot do that.", False),
])
def test_the_description_is_found_in_the_answer(answer, found):
    text, problem = extract_tactic(answer)
    assert (text == GOOD) is found and (problem is None) is found


def _generate(monkeypatch, tmp_path, answers):
    prompts = []

    async def provider(name, model, key, prompt, **_):
        prompts.append(prompt)
        return answers[len(prompts) - 1], 100, 50

    monkeypatch.setattr(cli, "_call_provider", provider)
    monkeypatch.setattr(cli, "_resolve_api_key", lambda *_: "key")
    args = argparse.Namespace(prompt="Sit deep and break.", provider="x", model="y", data_dir=str(tmp_path), language="tactic",
                              provider_type=None, base_url=None)
    return asyncio.run(cli._generate(args)), prompts


def test_a_wrong_word_goes_back_to_the_model_with_the_reason(monkeypatch, tmp_path):
    result, prompts = _generate(monkeypatch, tmp_path, [f"```yaml\n{GOOD.replace('target_man', 'targetman')}```", f"```yaml\n{GOOD}```"])
    assert result["ok"] and result["code"] == GOOD and result["language"] == "tactic"
    assert "did you mean 'target_man'?" in prompts[1]


def test_own_code_that_fails_is_rejected(monkeypatch, tmp_path):
    broken = f"```yaml\n{GOOD}code: |\n  def restart(g):\n      return g['nothing']\n```"
    result, prompts = _generate(monkeypatch, tmp_path, [broken, broken])
    assert not result["ok"] and "KeyError" in result["error"]
