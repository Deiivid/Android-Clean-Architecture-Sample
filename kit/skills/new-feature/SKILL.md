---
name: new-feature
description: Add a feature end to end in a Clean Architecture Android or Kotlin Multiplatform project - domain, data, presentation, dependency injection and the mandatory tests - so that the layer rules and the test suite pass. Use when asked to add a screen, a resource, an action or any behavior that crosses layers.
---

# New feature

Work outside in on paper, inside out in code: agree the behavior, then build `domain`, `data`, `presentation` and the wiring, with tests at each step.

## 1. Before writing code

- Read `AGENTS.md` and `.clean-architecture/layers.json`: they say where each layer lives and what it may import.
- Find the closest existing feature and copy its shape: names, folders, error type, state class, DI module. Consistency beats your preference.
- Write the acceptance criteria as Given/When/Then, including loading, empty, error, retry and offline when they apply. If the project has a spec or test plan (an SDD, a TDD, `docs/`), add them there first.
- Ask only about gaps that change the result. Do not invent backend fields: read the API or the existing DTOs.

## 2. Domain (pure Kotlin)

- Model, repository contract (interface) and one use case per action. No Android, network, DI or UI imports.
- Test: each use case delegates its arguments and returns the repository result unchanged, success and error.

## 3. Data

- DTOs, a mapper and the repository implementation of the domain contract.
- Errors become the domain's error type: connectivity, HTTP, malformed payload, unexpected. Never swallow cancellation (rethrow `CancellationException`).
- Tests: the mapper converts every field the domain uses; the repository maps each failure and propagates cancellation. Use a fake or mock HTTP engine, never the real backend.

## 4. Presentation

- One immutable UI state (sealed for loading, content, empty, error) and a ViewModel that only calls use cases.
- User-facing text in resources. Composables stay stateless where possible and expose content descriptions or semantics for actions.
- Tests for the ViewModel: initial content, empty, error, retry, repeated retry taps, and for lists the next page, last page, load-more failure and no duplicated items.

## 5. Wiring

- Register the repository, use cases and ViewModel in the existing DI module (Koin, Hilt or manual). Only the composition root may know both `data` and `presentation`.
- If the project has a test that resolves every dependency, extend it.

## 6. Prove it

Run, in this order, and fix before going on:

```bash
python3 .clean-architecture/check_layers.py   # layer rules
```

Then the test, static check and build commands listed in `AGENTS.md`. Report what ran and what passed; if something could not run, say so. To see the feature on a device, use the `verify-on-device` skill.

Never loosen `.clean-architecture/layers.json`, a lint baseline or a test to make the change pass.
