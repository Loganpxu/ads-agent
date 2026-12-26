"""The exam from the terminal, from the first question to the verdict."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from ads_agent import cli
from ads_agent.agents import ReviewTask, find
from ads_agent.config import Secrets, Settings
from ads_agent.context import AppContext
from ads_agent.errors import ModelUnavailableError
from ads_agent.exam import sides
from ads_agent.exam.shop import Shop
from tests.exam.pupil import Answer, Pupil, careless, nothing, perfect
from tests.test_skills import write

SKILL = "wrap-shop-google-ads"
FROM_THE_SKILL = "Paint protection film"  # words that only this skill has


class World:
    """Every AI company at once. ``answer`` decides what they say; ``left``: questions for today."""

    def __init__(self) -> None:
        self.answer: Callable[[Shop, ReviewTask], Answer] = lambda shop, _: nothing(shop)
        self.left = 1000
        self.asked: list[tuple[str, str, ReviewTask]] = []

    def build(self, settings: Settings, secrets: Secrets) -> Pupil:
        name = settings.agent.provider
        return _Pupil(self, name, find(name).settings_in(settings).model)


class _Pupil(Pupil):
    def __init__(self, world: World, provider: str, model: str) -> None:
        super().__init__(lambda shop, task: world.answer(shop, task), provider, model)
        self.world = world

    def review(self, task: ReviewTask):  # type: ignore[no-untyped-def]
        if not self.world.left:
            raise ModelUnavailableError("The free questions for today are used up.")
        self.world.left -= 1
        outcome = super().review(task)
        self.world.asked.append((self.provider, self.asked[-1][0], task))
        return outcome


@pytest.fixture
def ai(connected_app: AppContext, monkeypatch: pytest.MonkeyPatch) -> World:
    world = World()
    monkeypatch.setattr(cli, "context", lambda: connected_app)
    monkeypatch.setattr(sides, "build_agent", world.build)
    return world


def run(*args: str, typed: str | None = "y\n") -> Any:
    result = CliRunner().invoke(cli.app, ["exam", *args], input=typed, env={"COLUMNS": "200"})
    assert not result.exception or isinstance(result.exception, SystemExit), result.exception
    return result


def with_the_skill(yes: Callable[[Shop], Answer], no: Callable[[Shop], Answer]) -> Any:
    return lambda shop, task: (yes if FROM_THE_SKILL in task.system else no)(shop)


class TestSkill:
    def test_one_that_helps(self, ai: World) -> None:
        ai.answer = with_the_skill(perfect, nothing)
        out = run("skill", SKILL).output
        assert f"Does {SKILL} help?" in out
        assert "5 made-up shops: 2 times without it and 2 times with it" in out
        assert "That makes 20 questions." in out and "it costs nothing" in out
        assert "20 of 20  " in out and "31 of 31 right" in out
        assert "It helps. Luck alone makes a gap like this less than once in 100 exams." in out
        assert 'Block "ppf squeegee set"' in out and "A tool for people who put film on." in out
        assert "Better with it" in out and "Worse with it" not in out and "though" not in out
        assert "--rounds" not in out
        assert len(ai.asked) == 20

    def test_one_that_does_harm(self, ai: World) -> None:
        ai.answer = with_the_skill(careless, nothing)
        out = run("skill", SKILL).output
        assert "It does harm. Luck alone" in out
        assert "Worse with it" in out and "Better with it" not in out

    def test_one_that_helps_and_shuts_out_a_customer(self, ai: World) -> None:
        """Seen with a real AI: more was right, and more would have done harm."""

        def too_eager(shop: Shop) -> Answer:
            answer = perfect(shop)
            return {**answer, "proposals": answer["proposals"] + careless(shop)["proposals"][:1]}

        ai.answer = with_the_skill(too_eager, nothing)
        out = run("skill", SKILL).output
        assert "It helps." in out
        assert "More harm too, though: 10 times instead of 0." in out
        worse = out.split("Worse with it")[1]
        assert 'Keep "how much to wrap a car"' in worse and "2 of 2" in worse

    def test_one_that_changes_nothing(self, ai: World) -> None:
        out = run("skill", SKILL).output
        assert "No clear difference." in out and "Where they differ" not in out
        assert "What neither ever got right" in out
        assert f"exam skill {SKILL} --rounds 4" in out

    def test_the_rest_stays_as_in_a_real_review(self, ai: World) -> None:
        """The other skill of ours is on both sides, the owner's own is on neither."""
        write(cli.context().paths.skills / "my-shop", "We don't wrap boats.")
        run("skill", SKILL)
        systems = {task.system for _, _, task in ai.asked}
        assert len(systems) == 2
        assert all("One big change per campaign at a time" in system for system in systems)
        assert not any("We don't wrap boats" in system for system in systems)

    def test_the_owners_own_one_and_several_at_once(self, ai: World) -> None:
        write(cli.context().paths.skills / "my-shop", "We don't wrap boats.")
        out = run("skill", "my-shop", SKILL).output
        assert f"Do my-shop and {SKILL} help?" in out and "2 times without them" in out
        with_them = {t.system for _, _, t in ai.asked if "We don't wrap boats" in t.system}
        assert len(with_them) == 1 and FROM_THE_SKILL in with_them.pop()

    def test_one_from_a_folder(self, ai: World, tmp_path: Path) -> None:
        folder = write(tmp_path / "from a friend" / "boats", "Boats are customers too.")
        out = run("skill", str(folder)).output
        assert "Does boats help?" in out
        assert f"exam skill '{folder}' --rounds 4" in out
        last = ai.asked[1][2].system
        assert last.endswith('<skill name="boats">\nBoats are customers too.\n</skill>\n')

    def test_one_that_knows_the_questions(self, ai: World, tmp_path: Path) -> None:
        folder = write(tmp_path / "clever", "Block: diy car wrap kit, get paid to wrap your car.")
        out = run("skill", str(folder), typed="n\n").output
        assert "clever has searches of the exam in it, word for word: 'diy car wrap kit' and" in out
        assert not ai.asked

    def test_with_another_ai(self, ai: World) -> None:
        find("gemini").save_key(cli.context().secrets, "test")
        out = run("skill", SKILL, "--ai", "gemini/gemini-test").output
        assert "Gemini (gemini-test) reviews 5 made-up shops" in out
        assert f"exam skill {SKILL} --ai gemini/gemini-test --rounds 4" in out
        assert {name for name, _, _ in ai.asked} == {"gemini"}
        assert cli.context().settings.agent.provider == "claude"  # only for this exam

    def test_a_busy_ai_says_what_it_waits_for(self, ai: World) -> None:
        def slow(shop: Shop, task: ReviewTask) -> Answer:
            task.say("Too many people are using Claude right now. Asking again in 30 seconds")
            task.say("")
            return nothing(shop)

        ai.answer = slow
        told = "\n     Too many people are using Claude right now. Asking again in 30 seconds.\n"
        assert run("skill", SKILL).output.count(told) == 20


class TestAi:
    def test_two_of_them(self, ai: World) -> None:
        find("gemini").save_key(cli.context().secrets, "test")
        ai.answer = lambda shop, _: (nothing if ai.asked and len(ai.asked) % 2 else perfect)(shop)
        out = run("ai", "gemini/gemini-test").output
        assert "Both review 5 made-up shops, 2 times each. That makes 20 questions." in out
        assert "Gemini (gemini-test) does worse. Luck alone" in out
        assert [name for name, _, _ in ai.asked[:4]] == ["claude", "gemini"] * 2

    def test_two_models_of_one_company(self, ai: World) -> None:
        used = find("claude").settings_in(cli.context().settings).model
        ai.answer = lambda shop, _: (nothing if len(ai.asked) % 2 else perfect)(shop)
        out = run("ai", "claude/claude-test").output
        assert f"{used} or claude-test?" in out and f"Claude ({used}) or" not in out
        assert "Worse with claude-test" in out and "claude-test does worse. Luck" in out

    def test_what_cant_be_compared(self, ai: World) -> None:
        used = find("claude").settings_in(cli.context().settings).model
        for other, why in {
            "gemini": "Gemini (Google) isn't connected on this computer yet. Run:",
            "chatgpt": '"chatgpt" is not an AI I can ask. These work: claude and gemini.',
            "claude": f"You use Claude ({used}) already. Name another one",
        }.items():
            result = run("ai", other)
            assert result.exit_code == 1 and why in result.output, other
        assert not ai.asked


class TestStopping:
    def test_a_used_up_limit_loses_nothing(self, ai: World) -> None:
        ai.left = 5
        stopped = run("skill", SKILL)
        assert stopped.exit_code == 1
        assert "The free questions for today are used up." in stopped.output
        assert "5 of 20 answers are in and saved. The same command goes on" in stopped.output
        ai.left = 1000
        out = run("skill", SKILL).output
        assert "5 of them are answered already" in out and "No clear difference." in out
        assert len(ai.asked) == 20

    def test_nothing_is_asked_twice_when_two_exams_run_at_once(self, ai: World) -> None:
        """Say the owner has started the same one in another window: they share the answers."""
        ai.answer = with_the_skill(perfect, nothing)
        run("skill", SKILL)
        exams = cli.context().paths.exam
        answers = {path.name: path.read_text() for path in exams.iterdir()}
        for path in exams.iterdir():
            path.unlink()
        ai.asked.clear()

        def meanwhile(shop: Shop, task: ReviewTask) -> Answer:
            for name, text in answers.items():
                (exams / name).write_text(text)
            return nothing(shop)

        ai.answer = meanwhile
        assert "It helps." in run("skill", SKILL).output
        assert len(ai.asked) == 1

    def test_a_smaller_model_is_the_way_out(self, ai: World) -> None:
        """The newest ones are often busy, and answer few questions a day for free."""
        find("gemini").save_key(cli.context().secrets, "test")
        small = "exam skill wrap-shop-google-ads --ai gemini/gemini-3.5-flash-lite"
        ai.left = 0
        assert small in run("skill", SKILL, "--ai", "gemini").output
        assert small in run("skill", SKILL, "--ai", "gemini", "--rounds", "4").output
        for others in (
            ("skill", SKILL, "--ai", "gemini/gemini-3.5-flash-lite"),  # it is the small one
            ("skill", SKILL),  # nobody has tried a small one of this company yet
            ("ai", "gemini"),  # the question was about these two
        ):
            assert "A small model" not in run(*others).output, others

    def test_ctrl_c(self, ai: World) -> None:
        def pressed(shop: Shop, task: ReviewTask) -> Answer:
            raise KeyboardInterrupt

        ai.answer = pressed
        stopped = run("skill", SKILL)
        assert stopped.exit_code == 1 and "0 of 20 answers are in" in stopped.output

    def test_no_means_no(self, ai: World) -> None:
        result = run("skill", SKILL, typed="n\n")
        assert result.exit_code == 0 and not ai.asked

    def test_a_finished_exam_is_only_shown(self, ai: World) -> None:
        first = run("skill", SKILL, "--yes", typed=None).output
        again = run("skill", SKILL, typed=None).output
        assert len(ai.asked) == 20
        assert "20 of them are answered already" in again and "Start?" not in again
        assert again.split("answered already.")[1].strip() in first


def test_the_account_is_left_alone(ai: World, connected_app: AppContext, world: Any) -> None:
    before = json.loads(connected_app.paths.settings.read_text())
    run("skill", SKILL)
    run("ai", "claude/claude-test")
    assert not world.requests  # no request to Google Ads or anybody else
    assert json.loads(connected_app.paths.settings.read_text()) == before
    kept = {path.parent for path in connected_app.paths.home.rglob("*-1.json")}
    assert kept == {connected_app.paths.exam}


def test_without_a_question_it_explains_itself(ai: World) -> None:
    out = run().output
    assert "The AI reviews 5 made-up shops with 89 decisions in them" in out
    assert f"exam skill {SKILL}" in out and "exam ai claude" in out
