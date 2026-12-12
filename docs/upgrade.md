# Move from Spec Kit 1.x

Core 2.x uses `speckit-init` and a pinned engine. It does not upgrade old
integrations, run `specify init`, or consume extension, preset, bundle, or
workflow catalogs. Existing specs, constitutions, and UAT evidence remain
project files. Keep a backup and review your existing `.specify/` and
Harness files before onboarding.

1. Finish or archive any 1.x runs that depend on removed step types or
   dispatch fields. A 1.x run is not guaranteed to resume on the 2.x engine.
2. Follow [installation](installation.md) and invoke `speckit-init`. Review the
   files reported as preserved or skipped instead of forcing replacement.
3. Move any still-needed template customizations to
   `.specify/templates/overrides/`. Verify the exposed copies of the eight
   Skills and remove obsolete Harness mappings only after confirming they are
   no longer used.

For later Core upgrades, reinstall the global Skill from the new commit or
tag and approve the project upgrade when prompted. This updates the project
pin; otherwise the project keeps running its recorded engine. To remove
Core-managed files, use the recorded engine's `core uninstall` and remove
the Harness-local onboarding files separately.
