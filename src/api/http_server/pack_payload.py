"""Teams and match configs in a tactics pack are checked like those the editors save (issue #281)."""
from pydantic import ValidationError

from src.api.http_server.match_config_payload import MatchConfigPayload
from src.api.http_server.team_config_payload import TeamConfigPayload


def check_file(kind: str, content: dict) -> None:
    """ValueError with the first problem, in words."""
    try:
        (TeamConfigPayload if kind == "team" else MatchConfigPayload).model_validate(content)
    except ValidationError as error:
        first = error.errors()[0]
        raise ValueError(f"{'.'.join(map(str, first['loc']))}: {first['msg']}") from error
