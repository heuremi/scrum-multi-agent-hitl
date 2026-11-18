from typing import Literal

Ceremony = Literal["kickoff", "sprint_planning", "implementation"]

KICKOFF: Ceremony = "kickoff"
SPRINT_PLANNING: Ceremony = "sprint_planning"
IMPLEMENTATION: Ceremony = "implementation"

ORDER: tuple[Ceremony, ...] = (KICKOFF, SPRINT_PLANNING, IMPLEMENTATION)
