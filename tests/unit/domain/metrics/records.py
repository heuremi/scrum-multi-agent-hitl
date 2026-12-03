USAGE = {"input_tokens": 10, "output_tokens": 5, "reasoning_tokens": 2, "cache_read_tokens": 100, "cache_write_tokens": 1}


def run(action, duration_s, usage=None, questions=()):
    return {
        "kind": "agent_run",
        "at": "2026-11-29T10:00:00+00:00",
        "agent": "developer",
        "action": action,
        "model": "fake-model",
        "duration_s": duration_s,
        "success": True,
        "usage": usage,
        "questions": list(questions),
    }


def review(stage, approved):
    return {
        "kind": "human_review",
        "at": "2026-11-29T10:05:00+00:00",
        "stage": stage,
        "approved": approved,
        "feedback": "" if approved else "change it",
    }


def answer(unknown=False):
    return {
        "kind": "human_answer",
        "at": "2026-12-01T10:01:00+00:00",
        "story": None,
        "questions": ["Who books the rooms?"],
        "answer": "No sé" if unknown else "Teachers",
        "unknown": unknown,
    }


def agent_run(agent, action, duration_s, questions=()):
    return {**run(action, duration_s, USAGE, questions), "agent": agent}


def proposal(agent, step, round, proposal, story=None, problems=()):
    return {
        "kind": "agent_proposal",
        "at": "2026-12-02T10:00:00+00:00",
        "agent": agent,
        "step": step,
        "round": round,
        "story": story,
        "proposal": proposal,
        "problems": list(problems),
    }


def tasks(round, story, hours=(), problems=()):
    drafts = [{"summary": "A task", "description": "", "acceptance_criteria": [], "hours": value} for value in hours]
    return proposal("developer", "tasks", round, {"tasks": drafts}, story=story, problems=problems)
