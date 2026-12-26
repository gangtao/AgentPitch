"""Issue #179 — tactical knowledge in the strategy prompts."""
import re

import pytest

from src import tactics_library as tactics
from src.foundation.system_prompt_builder import build_evolution_prompt, build_generation_prompt, load_templates


@pytest.fixture(autouse=True, scope="module")
def _templates():
    load_templates()


def _titles(request):
    return {topic.title for topic in tactics.find(request)}


@pytest.mark.parametrize("request_text, expected", [
    ("Play 4-4-2 with a target man and a poacher", {"4-4-2", "Target man", "Poacher"}),
    ("a 4 2 3 1 with an inverted full-back and a false nine", {"4-2-3-1", "Inverted full-back", "False nine"}),
    ("用4-3-3高位逼抢，伪9", {"4-3-3", "High press", "False nine"}),
    ("5-4-1防守反击，自由人加两个盯人中卫", {"3-4-2-1", "Low block and counter", "Libero", "Man-marker"}),
    ("影锋和组织核心，后腰保护，前腰", {"Shadow striker", "Deep-lying playmaker", "Anchor", "Number 10"}),
    ("score as many goals as you can", set()),
])
def test_topics_are_found_in_english_and_chinese(request_text, expected):
    assert _titles(request_text) == expected


def test_every_name_leads_to_one_topic():
    names = [name for topic in tactics.topics() for name in topic.names]
    assert len(names) == len(set(names)), sorted({n for n in names if names.count(n) > 1})


def test_every_role_has_all_parts():
    roles = [t for t in tactics.topics() if t.file == "roles"]
    assert len(roles) == 37
    for role in roles:
        assert "Needs:" in role.text and "Attack" in role.text and "Defence" in role.text, role.title
        assert "ith the ball" in role.text or role.title in ("Sweeper-keeper",), role.title


def test_formations_name_known_roles_and_every_role_is_in_the_playbook():
    roles = {t.title.lower() for t in tactics.topics() if t.file == "roles"}
    for topic in tactics.topics():
        assert set(topic.roles) <= roles, topic.title
    book = tactics.playbook().lower()
    assert not [role for role in roles if role not in book]


def test_a_formation_brings_its_roles_unless_roles_are_named():
    assert "### Mezzala" in tactics.details("4-3-3")
    only = tactics.details("4-3-3 with a libero")
    assert "### Libero" in only and "### Mezzala" not in only


def test_details_stay_within_the_limit():
    everything = " ".join(t.title for t in tactics.topics())
    assert 0 < len(tactics.details(everything)) <= tactics.MAX_DETAIL_CHARS + 200


@pytest.mark.parametrize("language", ["python", "javascript", "rust"])
def test_prompts_contain_the_playbook(language):
    text = build_generation_prompt("false nine", language=language).text
    assert "FOOTBALL TACTICS" in text and "### False nine" in text and "Rules that hold for every team" in text
    assert ("Complete example" in text) == (language == "python")
    evolved = build_evolution_prompt("# 3-5-2 with a libero\ncode", "lost 0-1", language=language).text
    assert "### Libero" in evolved and "### 3-5-2" in evolved


def test_tactics_can_be_left_out():
    assert "FOOTBALL TACTICS" not in build_generation_prompt("false nine", tactics=False).text


def test_skill_frontmatter_and_links():
    text = (tactics.SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    head = re.match(r"---\nname: soccer-tactics\ndescription: (.+)\n---\n", text)
    assert head and len(head[1]) <= 1024 and "<" not in head[1]
    for name in re.findall(r"references/[\w-]+\.md", text):
        assert (tactics.SKILL_DIR / name).exists(), name


def test_guide_shows_the_whole_skill():
    groups = {group["id"]: group["topics"] for group in tactics.guide()}
    assert list(groups) == ["playbook", "formations", "styles", "roles", "principles", "set-pieces", "code-patterns", "evidence"]
    ids = [topic["id"] for topics in groups.values() for topic in topics]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"[a-z0-9-]+", i) for i in ids)
    shown = {topic["title"] for topics in groups.values() for topic in topics}
    assert {topic.title for topic in tactics.topics()} <= shown


def test_every_choice_of_the_form_reaches_the_prompt():
    """The form sends titles; each must bring exactly its own page."""
    for group in tactics.guide():
        for topic in group["topics"]:
            if topic["choice"]:
                assert _titles(topic["title"]) == {topic["title"]}
    choices = {group["id"]: [t["title"] for t in group["topics"] if t["choice"]] for group in tactics.guide()}
    assert len(choices["roles"]) == 37 and "4-3-3" in choices["formations"] and "High press" in choices["styles"]
    assert "Team settings" not in choices["styles"]


def test_archive_is_a_complete_skill():
    import io
    import zipfile
    names = zipfile.ZipFile(io.BytesIO(tactics.skill_archive())).namelist()
    assert "soccer-tactics/SKILL.md" in names and "soccer-tactics/references/roles.md" in names
