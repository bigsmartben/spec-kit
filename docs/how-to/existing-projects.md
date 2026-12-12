# Adopt Core in an existing project

[Install the global Skill](../installation.md) and run `speckit-init` in the
existing checkout. It reads project instructions first and reports
conflicts; do not overwrite an existing constitution or customized template
without reviewing it. If this is a 1.x project, follow the
[upgrade guide](../upgrade.md).

Use `speckit-constitution` to reflect established conventions, then specify
one upcoming change rather than reconstructing a full product spec. Implement
it within the existing architecture and preserve regression evidence in the
feature's UAT record.
