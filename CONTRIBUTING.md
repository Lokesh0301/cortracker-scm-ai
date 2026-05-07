# Contributing to CorTracker SCM-AI

Thank you for helping build the future of AI-powered supply chain management! 🏭

## 📋 Table of Contents
- [Code of Conduct](#code-of-conduct)
- [Development Workflow](#development-workflow)
- [Branch Strategy](#branch-strategy)
- [Commit Convention](#commit-convention)
- [Pull Request Process](#pull-request-process)
- [Testing Requirements](#testing-requirements)
- [AI/LLM Development Guidelines](#ai-llm-development-guidelines)

---

## Code of Conduct

Be respectful, inclusive, and professional. This project follows the [Contributor Covenant](https://www.contributor-covenant.org/) Code of Conduct.

---

## Development Workflow

```bash
# 1. Fork and clone
git clone https://github.com/<your-username>/cortracker-scm-ai.git
cd cortracker-scm-ai

# 2. Set up the dev environment
make setup

# 3. Create a feature branch
git checkout -b feat/your-feature-name

# 4. Make changes, run tests continuously
make test-unit

# 5. Commit using Conventional Commits
git commit -m "feat(demand): add SARIMA seasonal decomposition"

# 6. Push and open a PR against staging
git push origin feat/your-feature-name
```

---

## Branch Strategy

| Branch | Purpose | Deploys To |
|--------|---------|------------|
| `main` | Production-ready code | Production |
| `staging` | Pre-production integration | Staging |
| `feat/*` | Feature development | — |
| `fix/*` | Bug fixes | — |
| `chore/*` | Maintenance tasks | — |
| `docs/*` | Documentation updates | — |

**Never push directly to `main` or `staging`.** All changes go through PRs.

---

## Commit Convention

We use [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <short description>

[optional body]

[optional footer]
```

**Types:**
- `feat` — new feature
- `fix` — bug fix
- `docs` — documentation
- `test` — adding/fixing tests
- `refactor` — code refactoring
- `chore` — build, deps, tooling
- `perf` — performance improvement

**Scopes:** `demand`, `supplier`, `logistics`, `inventory`, `api`, `infra`, `ai`, `data`

**Examples:**
```
feat(supplier): add geographic risk scoring to ML model
fix(demand): handle missing historical data gracefully
test(api): add integration tests for /demand/forecast endpoint
chore(deps): bump openai to 1.40.0
```

---

## Pull Request Process

1. **Title** must follow Conventional Commits format
2. **Description** must include: What, Why, How, and Testing done
3. All CI checks must pass (lint, type-check, unit tests, docker build)
4. **Minimum 1 approval** required before merging
5. Use **squash merge** to keep a clean history on `staging`/`main`
6. **Delete your branch** after merge

### PR Template

When you open a PR, the template will guide you through documenting your changes.

---

## Testing Requirements

- **Unit tests** are required for all new AI agent nodes and utility functions
- **Coverage must not drop below 80%** — CI will fail if it does
- Test file naming: `test_<module_name>.py` in the corresponding `tests/unit/` or `tests/integration/` directory
- Use `pytest.mark.unit` for unit tests, `pytest.mark.integration` for integration tests

```python
@pytest.mark.unit
async def test_my_feature():
    ...
```

---

## AI/LLM Development Guidelines

When modifying AI agents or prompts:

1. **Prompts are versioned** — update the version comment at the top of prompt files
2. **Never hardcode API keys** — use `settings.openai_api_key`
3. **Always handle LLM failures gracefully** — wrap calls in try/except with fallback behavior
4. **Log token usage** — update `LLM_TOKENS_USED` metric on every LLM call
5. **Test deterministically** — mock LLM calls in unit tests; use `AsyncMock`
6. **Evaluate prompts before merging** — run your prompt against 10+ representative inputs and document results in the PR description

---

## Questions?

Open a [GitHub Discussion](https://github.com/cortracker/cortracker-scm-ai/discussions) or reach out to the team in `#scm-ai-engineering` on Slack.
