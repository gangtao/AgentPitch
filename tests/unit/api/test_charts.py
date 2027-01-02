"""The charts of teams and players (static/charts.js), run without a browser."""
import json
import re
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")
SOURCE = Path("src/api/http_server/static/charts.js").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def js():
    context = quickjs.Context()
    context.eval(SOURCE)

    def call(code: str, **values):
        for name, value in values.items():
            context.eval(f"globalThis.{name} = {json.dumps(value)}")
        return json.loads(context.eval(f"JSON.stringify(({code}) ?? null)"))

    return call


def points(n: int, **more) -> list[dict]:
    return [{"label": f"Club {i}", "x": 40 + i * 3 % 17, "y": 1 + (i * 7 % 11) / 10, **more} for i in range(n)]


SCATTER = "TeamCharts.scatter(ps, {width, x: {label: 'X', mean: 'mean', more: 'much', less: 'little'}, y: {label: 'Y', mean: 'mean', more: 'many', less: 'few'}, label: 'L', table: 'Table'})"


def test_a_bar_is_as_long_as_its_figure_and_the_mark_stands_on_the_same_scale(js):
    html = js("TeamCharts.bars([{title: 'Body', rows: [{label: 'Speed', at: 15, max: 20, mark: 10}, {label: 'Shots', at: 30, max: 20, value: '30.0', note: 'most'}]}])")
    assert re.findall(r"<i style=\"width:([\d.]+)%", html) == ["75", "100"]       # never longer than the track
    assert re.findall(r"<u style=\"left:([\d.]+)%", html) == ["50"]
    assert "<b>15</b>" in html and "<b>30.0</b><small>most</small>" in html


def test_what_is_missing_is_not_drawn_as_zero(js):
    html = js("TeamCharts.bars([{rows: [{label: 'Speed', at: null, max: 20}]}, {title: 'Empty', rows: []}])")
    assert "<i" not in html and "<b>–</b>" in html and "Empty" not in html
    html = js("TeamCharts.compare([{rows: [{label: 'Save', values: [3, null], max: 20}]}], {who: [{label: 'A'}, {label: 'B'}]})")
    assert html.count("<i ") == 1 and "<td>–</td>" in html and 'class="less"' not in html
    assert js("TeamCharts.scatter([{label: 'A', x: 1, y: null}, {label: 'B', x: 1, y: 2}], {x: {label: 'x'}, y: {label: 'y'}})") == ""
    assert js(SCATTER, ps=points(8) + [{"label": "Nobody", "x": None, "y": 1}], width=700).count("Nobody") == 0


def test_texts_are_escaped(js):
    bad = "<img src=x onerror=1>"
    for code in ("TeamCharts.bars([{title: b, rows: [{label: b, at: 3, max: 9, value: b, note: b}]}])",
                 "TeamCharts.steps([{title: b, rows: [{label: b, value: b, help: b, at: 0, count: 3, ends: [b, b]}]}])",
                 "TeamCharts.depth([{label: b, players: [{name: b, value: b, first: true, href: b}, {name: b, value: b, out: b}]}, {label: b, players: []}], {first: b, bench: b, none: b})",
                 "TeamCharts.scatter([{label: b, x: 1, y: 1, href: b, colors: [b, b]}, {label: b, x: 2, y: 2}], {x: {label: b, mean: b, more: b, less: b}, y: {label: b, mean: b, more: b, less: b}, label: b, note: b, table: b})",
                 "TeamCharts.compare([{title: b, rows: [{label: b, values: [1, 2], max: 3}]}], {who: [{label: b, sub: b, href: b}, {label: b}]})"):
        assert "<img" not in js(code, b=bad), code


def test_steps_show_the_one_chosen_and_only_where_there_is_an_order(js):
    html = js("TeamCharts.steps([{rows: [{label: 'Line', value: 'higher', at: 3, count: 5, ends: ['deep', 'high']}, {label: 'Side', value: 'left'}]}])")
    assert html.count("<i") == 5 and 'class="me" style="left:75%"' in html and html.count("tc-scale") == 1


def test_numbers_grow_to_the_right_and_upwards(js):
    svg = js(SCATTER, ps=[{"label": str(i), "x": i, "y": i} for i in range(8)], width=700)
    spots = [(float(x), float(y)) for x, y in re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="5"', svg)]
    assert spots == sorted(spots) and [y for _, y in spots] == sorted((y for _, y in spots), reverse=True)


@pytest.mark.parametrize("width", [360, 1180])
def test_every_figure_can_be_reached_and_no_name_covers_another(js, width):
    ps = points(24)
    svg = js(SCATTER, ps=ps, width=width)
    assert svg.count('tabindex="0"') == len(ps)                                   # with the keyboard, without a link
    table = svg.split("<table>")[1]
    assert all(f"<td>{p['label']}</td>" in table for p in ps)
    boxes = js("TeamCharts.arrange(ps.map(p => ({label: p.label, x: (p.x - 40) * 20 + 20, y: (p.y - 1) * 300 + 20})), {x: 0, y: 0, w: 400, h: 400}, [], 13)", ps=ps)
    there = [b for b in boxes if b]
    assert len(there) > 12
    for i, a in enumerate(there):
        for b in there[:i]:
            assert a["x"] + a["w"] <= b["x"] or b["x"] + b["w"] <= a["x"] or a["y"] + a["h"] <= b["y"] or b["y"] + b["h"] <= a["y"]


def test_first_team_and_bench_by_position(js):
    html = js("TeamCharts.depth([{label: 'GK', players: [{name: 'One', value: '16.0', first: true}, {name: 'Two', value: '13.0'}, {name: 'Hurt', value: '15.5', out: 'knee'}]},"
              "{label: 'ST', players: [{name: 'Alone', value: '15.0', first: true}]}], {first: 'First', bench: 'Bench', none: 'nobody'})")
    keeper, striker = html.split("<tbody>")[1].split("</tr>")[:2]
    assert keeper.index("One") < keeper.index("</td>") < keeper.index("Two") < keeper.index("Hurt") < keeper.index("knee")
    assert "nobody" in striker and "nobody" not in keeper


def test_the_better_one_is_dark_unless_neither_is_better(js):
    html = js("TeamCharts.compare([{rows: [{label: 'Fouls', values: [9, 12], max: 20, lower: true}, {label: 'Age', values: [20, 30], even: true}, {label: 'Same', values: [16.51, 16.53], max: 20, show: v => v.toFixed(1)}]}], {who: [{label: 'A'}, {label: 'B'}]})")
    assert re.findall(r'<td class="less">.*?<b>(.*?)</b>', html) == ["12"]        # 16.5 and 16.5: no difference that anybody could see


def test_texts_can_be_compared_like_numbers(js):
    html = js("TeamCharts.compare([{rows: [{label: 'Formation', values: ['4-3-3', null, '<b>'], max: 20}]}], {who: [{label: 'A'}, {label: 'B'}, {label: 'C'}]})")
    assert "<td><b>4-3-3</b></td>" in html and "<td>–</td>" in html and "&#60;b&#62;" in html
    assert "tc-rail" not in html and 'class="less"' not in html


def test_it_stands_alone():
    assert not re.search(r"https?:|fetch\(|document\.|window\.|localStorage|import ", SOURCE)
    css = Path("src/api/http_server/static/charts.css").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b(?!;)|rgba?\(", SOURCE + css), "colours come from CSS variables"
