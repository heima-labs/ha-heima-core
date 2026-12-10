# Heima V3 beta

Heima is a Home Assistant integration for describing rooms, people, sensors and
actuators, then using reviewed Reactions to respond to house observations. This
beta includes an administrator panel with configuration suggestions, room and
house occupancy, light Reactions with ambient darkness and exit delay, manual
command handling, panel consent and system health notifications to administrators.
Learning and further notification options are planned for later beta updates.

## Install the beta

1. In HACS, add `heima-labs/ha-heima-core` as a custom repository of type
   **Integration**.
2. Enable **Show beta versions** in HACS, select the latest `3.0.0b<N>` beta and
   download it.
3. Restart Home Assistant, then add Heima under **Settings → Devices & services →
   Add integration**.

The repository must be public before testers can install it. Beta builds are
published as GitHub pre-releases.

## Report a problem

Open the [V3 beta feedback form](https://github.com/heima-labs/ha-heima-core/issues/new/choose).
In Heima's admin panel, open **System → Download** and attach the downloaded
diagnostics file. Review the file before sharing it: person and recipient details
are pseudonymized, while other Heima IDs and HA entity IDs remain for debugging.

Heima keeps house history locally; see the [privacy note](docs/guides/v3/privacy.md).

## Development

Implementation rules and the current slice are in [AGENTS.md](AGENTS.md) and
[WORKING_CONTEXT.md](docs/v3/WORKING_CONTEXT.md). The [release procedure](docs/v3/RELEASE.md)
covers each beta. Current V3 specifications live in the separate planning worktree.
