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
- Use precise, domain-specific names. Comment on intent and non-obvious constraints.
- Make contracts, error handling, and side effects explicit.

## Changes and Verification

- Understand existing implementations, callers, and impact before making changes.
- Preserve compatibility unless explicitly required otherwise.
- Remove code made obsolete by the change.
- Update relevant tests and add regression tests for bug fixes.
- Run appropriate checks and report any unverified behavior.
