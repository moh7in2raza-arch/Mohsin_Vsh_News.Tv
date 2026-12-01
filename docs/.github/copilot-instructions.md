Mohsin_Vsh_News.tv Project Rules

MANDATORY

- Follow ADR-0001.
- Preserve existing architecture.
- Do not delete modules without repository-wide proof.
- Do not create duplicate implementations.
- Production code fixes only.
- Never change tests to hide failures.
- Maintain backward compatibility.
- Preserve VshNewsMainWindow public API.
- Preserve DashboardView public API.
- Preserve Shell integration.
- Preserve Session model.
- Preserve Repository pattern.
- Preserve Service layer.
- Preserve PostgreSQL schema compatibility.
- All changes must pass:

python -m py_compile
pytest

Before any refactor:

1. Search entire repository.
2. Check all callers.
3. Check tests.
4. Check ADR constraints.

Required output:

ROOT CAUSE
ADR IMPACT
PATCH
VALIDATION COMMANDS

Never provide pseudocode.
Always provide complete patches.
