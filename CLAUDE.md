# CLAUDE.md

Research prototype: a Scrum methodology where humans and AI agents run the ceremonies together (kickoff, sprint planning, implementation). Each ceremony is a deterministic LangGraph flow with human-review pauses; OpenCode acts as the developer agent. The research output is **metrics** computed from the recorded human–agent interactions.

Built so far: the implementation ceremony (repo preparation → development) driven from the CLI, and the user stories workflow (run standalone). The API is a skeleton whose routes return 501; there is no frontend yet.

## Architecture

Dependencies point inward only. `main.py` is the composition root and may import everything.

```
interfaces ─────┐
                ├──→ application ──→ domain
infrastructure ─┘
```

| The code knows about… | It belongs in | Examples |
|---|---|---|
| only the methodology: entities, pure rules, record types | `domain/` | `Project`, `Sprint`, `Ceremony`, `UserStory`, `normalize_issue_key()`, `decide_after_attempt()` |
| what the app needs from outside (interfaces) and thin use cases | `application/` | `ports.py` (`SessionService`, `Developer`, `ProductOwner`, `ChatModel`, `StoryTracker`, `Workdir`), `use_cases/` |
| a framework, library, process, file or network | `infrastructure/` | LangGraph graphs, OpenCode, OpenRouter, MockJira, git, Postgres |
| HTTP or the terminal | `interfaces/` | FastAPI routers and schemas, the CLI |
| which implementation to use and the config values | `main.py` | `build_session_service()`, choosing `api` or `cli` |

### Layout

```
main.py                              # composition root: `python main.py api|cli`
agent_flow/
├── config.py                        # reads .env; imported only by composition roots
├── domain/                          # TypedDict entities, pure rule functions, record types, outcomes
├── application/
│   ├── ports.py                     # typing.Protocol interfaces
│   └── use_cases/                   # sessions.py (start: validates the issue key), approval.py (classify a reply)
├── infrastructure/
│   ├── orchestration/langgraph/     # the only package that imports LangGraph
│   │   ├── ceremonies/              # one top-level graph per ceremony (implementation.py)
│   │   ├── workflows/               # subgraphs: development, repo_preparation, user_stories
│   │   ├── human_review.py, records.py
│   │   └── session_service.py, checkpointer.py
│   ├── agents/                      # Scrum roles played by AI
│   │   ├── developer/opencode/      # OpenCodeDeveloper, its runner, prompts, opencode.json, instructions.md
│   │   └── product_owner/llm/       # LlmProductOwner: LLM prompts, system_prompts/, JSON parsing; uses ChatModel
│   ├── chat_model/openrouter.py     # OpenRouterChatModel
│   ├── story_tracker/mock_jira.py   # MockJiraStoryTracker
│   ├── workdir/git.py               # GitWorkdir
│   └── platform/                    # technical code shared by adapters (git commands, process control)
└── interfaces/
    ├── cli.py
    └── api/                         # app.py, dependencies.py, errors.py, routers/, schemas/
tests/
├── fakes.py, helpers.py             # hand-written fakes for every port; run_with_replies() for graphs
├── unit/                            # domain/ rules, workflows/ with fakes, the implementation session
├── integration/                     # API with TestClient
└── fixtures/
```

## Rules

**Domain**
- Standard library only: no other layer, LangGraph, LangChain, FastAPI, Pydantic or psycopg.
- Entities are `TypedDict`, because they go into LangGraph state and LangGraph warns about dataclasses in checkpointed state. Values that never enter state (e.g. `AgentResult`) may be frozen dataclasses.
- Business rules are pure functions (iteration limits, what counts as approval, story review). Limits arrive as arguments, never from config.

**Application**
- Ports are `typing.Protocol` in `application/ports.py`, every method marked `@abstractmethod`. The consumer owns the interface.
- Implementations and test fakes inherit their port explicitly (`class OpenCodeDeveloper(Developer)`): the link is readable, and a missing method raises `TypeError` when the object is created instead of failing mid-session. Without `@abstractmethod`, an inherited port method would silently return `None`.
- A use case exists only when there is logic to apply; otherwise interfaces call the port directly.
- No LangGraph, no concrete clients, no config.

**Infrastructure**
- Grouped by role, then technology: `infrastructure/<role>/<technology>`. Classes are named `<Technology><Role>` (`OpenCodeDeveloper`, `GitWorkdir`).
- `infrastructure/agents/` groups the roles of the Scrum team played by AI (`developer/`, later `product_owner/`), as `agents/<role>/<technology>`. Its port is the role (`Developer`, `ProductOwner`). Tools that agents or workflows use are not agents and stay outside: `chat_model/` (including the approval classifier, which is a use of `ChatModel`), `story_tracker/`, `workdir/`.
- Code shared by adapters goes in `platform/`, never duplicated.
- **LangGraph is imported only under `infrastructure/orchestration/langgraph/`**. An agent built with LangGraph (e.g. `agents/developer/deepagents/`, `agents/product_owner/langgraph/`) is the only allowed exception: add it to the LangGraph contract in `pyproject.toml` when it is created.
- Prompts live next to the code that sends them: an agent's prompts in its `agents/<role>/<technology>/`, the messages shown to the human in the workflow's `prompts.py`. Text both sides need (e.g. `format_story`) lives in the domain.
- An agent does the thinking and returns domain data; the workflow owns every pause for the human. Example: `user_stories` asks, reviews and filters client questions, while `ProductOwner` analyzes, generates, refines and adds stories.

**LangGraph graphs**
- Nodes are thin: read state → call a domain rule or a port → write state. Routes only translate a domain decision into a node name.
- Nodes and routes get dependencies and limits through factory closures (`make_planner(developer)`, `make_plan_route(max_iterations)`). `build_*_graph` takes every dependency as an argument and never creates a default.
- Every human–agent interaction emits a record (agent run or human review): records are the research data. Known gaps: `repo_preparation` (left out on purpose when records were added, 2026-11-16) and `user_stories` do not emit records yet; only `development` does.
- LangGraph 1.2.19 gotchas: a key returned by a node but not declared in the state is silently dropped; a list without a reducer is silently overwritten.
- A workflow that can run without OpenCode has a `__main__.py` for a standalone run (today: `user_stories`).

**API (`interfaces/api/`)**
- Routers only decode → call a port or use case → map errors → encode. No logic, no threads, no LangGraph.
- Pydantic schemas in `schemas/` are the contract with the frontend, separate from domain entities. Convert with a classmethod on the schema (`SessionResponse.from_status(...)`).
- `create_app(...)` receives its services as keyword arguments from `main.py` and stores them in `app.state`; `dependencies.py` reads them. Routers never import `main.py` or infrastructure.
- `errors.py` maps domain and application exceptions to HTTP codes. An unimplemented route raises `NotImplementedError`, which becomes 501.
- Prefix `/api`, no versioning, no auth: everything runs locally; only Postgres is shared per team.

**Composition roots**
- `main.py` is the only place that creates concrete implementations, picks them from config and passes config values down. A workflow's `__main__.py` is a composition root for its standalone run and may also read config.
- The four import-linter contracts in `pyproject.toml` enforce the layers, the LangGraph boundary, framework-free domain and application, and the config rule. Update them in the same change when the layout changes.
- Every folder with Python code needs an `__init__.py`: import-linter silently skips folders without one. `tests/unit/test_packages.py` checks it.

## Conventions

- Code, identifiers, CLAUDE.md and skills in English.
- Docstrings and comments: one line or none. Explanations go in the chat, not in the code.
- Name things with the team's existing vocabulary (config keys, README terms).
- Tests use pytest and the hand-written fakes in `tests/fakes.py`, not mocks. Cover domain rules first, then workflows with fakes.
- Do not add dependencies without asking.
- Branches: `<type>/<kebab-name>` with conventional commit types.

## Commands

```bash
pip install -r requirements-dev.txt
python main.py cli                  # new session (asks for the Jira issue key)
python main.py cli --thread <id>    # resume a session
python main.py cli --metrics <id>   # records of a finished session
python main.py api                  # FastAPI on 127.0.0.1:8000, docs at /docs
python -m agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories --context <file> --instruction "<text>"
python -m pytest                    # fakes only: never calls OpenCode or the LLM
lint-imports                        # import-linter layer contracts
docker compose up -d                # Postgres, for CHECKPOINT_BACKEND=postgres
```

## Careful

Real OpenCode runs can fill the disk: a program that loops on input makes OpenCode write endless shell output under `~/.local/share/opencode/shell`. Ask before launching a real run, and run one at a time.
