# Probably Stolen terminology definitions

- `official-currency.json`: supplement to the official glossary, aligned to
  Build 26284217, `Mechanic/mech_credits`. Includes the eight official locales.
  This is the currency sense, not the main-menu staff credits.
- `cyberelectronics-de.json`: Mod-specific repair certificate names. These are
  reviewed working German choices, not official game translations.

These are portable `TerminologyGlossaryImport` payloads without approval flags,
database IDs, secrets or live project bindings. Import through
`POST /api/agent/glossaries/terminology` with authorized `approved: true`.
For an existing official glossary, preview its current fingerprint and append
only absent concepts through its `/terminology/append` endpoint instead of
creating a duplicate glossary. Bind the Mod glossary through
`PUT /api/agent/projects/{project_id}/glossary` after reviewing the destination.
Do not bind the official supplement as a Mod-specific glossary.

The development workspace already contains these terms and project bindings;
these files preserve their definitions for another installation, not a request
to re-import them automatically. Native-speaker review remains outstanding.
