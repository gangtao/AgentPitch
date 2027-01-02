"""What a man wants to do now, for tests that ask what he decides or hold him where he is. How he then runs: test_running.py."""
from src.tactic import compile_tactic


def wishes(text: str) -> str:
    """The tactic of a description, but decide() tells what he would do now, without the run he is on."""
    return compile_tactic(text) + "\n\ndef decide(game_state, player_state, history):\n    return think(game_state, player_state)\n"
