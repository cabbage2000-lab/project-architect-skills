# Coding Standards

## Principles

- Follow SOLID, KISS, DRY, and YAGNI.
- Respect the existing architecture and coding style. Make only necessary changes.
- Once requirements and engineering constraints are met, prioritize:
  Readability > Testability > Simplicity > Deduplication > Performance optimization.
- Avoid overengineering, premature abstraction, and premature optimization.

## Code Design

- Maintain high cohesion, low coupling, and clear module boundaries.
- Keep functions focused. Limit function length, nesting depth, and complexity.
- Reuse existing capabilities. Avoid duplicate implementations and unnecessary dependencies.
- Use precise, domain-specific names.
- Make contracts, error handling, and side effects explicit.

## Comments

- Update comments in the same change as the code.
- Document contracts for public APIs and core business functions at their definitions.
- Explain non-obvious business rules and algorithms near the code.
- Use verified facts to explain why constraints matter.
- Match the project's comment style and language. Default to Chinese.
- Avoid redundant comments.
- Before delivery, review the diff and fix missing, stale, or misleading comments.

## Changes and Verification

- Understand existing implementations, callers, and impact before making changes.
- Preserve compatibility unless explicitly required otherwise.
- Remove code made obsolete by the change.
- Update relevant tests and add regression tests for bug fixes.
- Run appropriate checks and report any unverified behavior.
