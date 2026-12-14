<p align="center">
  <img src="custom_components/google_antigravity_usage/brand/icon.png" width="96" alt="Google Antigravity Usage icon">
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/marketplace_repository/?owner=pschmitt&amp;repository=homeassistant-google-antigravity-usage&amp;category=integration"><img src="https://my.home-assistant.io/badges/marketplace_repository.svg" alt="Open this integration in Home Assistant Marketplace"></a>
</p>

<h1 align="center">Google Antigravity Usage</h1>

<p align="center">Monitor subscription quotas and reset times in Home Assistant.</p>

> [!CAUTION]
> **Versions before 1.0.0 violate Google's Antigravity Terms of Service and can get your Antigravity access suspended. Upgrade now.**
>
> Up to 0.3.0 the integration signed in with the Antigravity CLI's own OAuth
> client (or imported the CLI's token file), sent the CLI's `User-Agent` and
> polled Google's internal `v1internal` Cloud Code endpoints. The Antigravity
> terms forbid using credentials or OAuth tokens provided by the service in
> third-party software outside the official runtime. Read-only quota polling
> is not exempt. In early 2026 Google suspended many accounts that used
> Antigravity or Gemini CLI tokens in third-party tools.
>
> Since 1.0.0 the integration only runs the official CLI (`agy usage --json`)
> and never touches Antigravity credentials. Upgrading removes the stored
> tokens; revoke the old grant under
> [Google Account → Third-party connections](https://myaccount.google.com/connections)
> and delete the **Google Antigravity Usage** application credential.

## Features

- **Gemini quotas:** Show five-hour and seven-day usage, remaining capacity and reset times.
- **Usage pace:** Compare weekly utilization with elapsed time.
- **Other models:** Report session and weekly usage for third-party models available under the plan.
- **No credentials in Home Assistant:** Runs the official, signed-in `agy` CLI locally or on another host over SSH.

## Install

Use the Marketplace badge above on Home Assistant 2026.11 or later to add this
repository as a custom integration. On older versions, add it as a HACS
custom repository of type **Integration**. Install and restart Home Assistant.
The badge does not imply a public catalog listing.

## Quick start

1. Install the [Antigravity CLI](https://antigravity.google/) on a host and
   sign in, so `agy usage --json` prints your quotas there.
2. Authorize an SSH key from Home Assistant (for example
   `/config/.ssh/id_ed25519`) for that user on that host.
3. Add **Google Antigravity Usage** under **Settings → Devices & services → Add
   integration** and pick an
   [SSH Host](https://github.com/pschmitt/homeassistant-ssh-host) device for
   that host.
4. Inspect the usage, remaining-quota and reset-time sensors.

Without SSH Host, open **Manual SSH settings** and enter the host, SSH user and
key path, or leave the host empty to run `agy` inside Home Assistant. The
integration then runs the system `ssh` client in batch mode and trusts the host
key on first use (stored in `.storage/google_antigravity_usage.known_hosts`).

### Upgrading from 0.x

The 1.0.0 migration keeps the config entry, device and entity IDs but drops the
OAuth tokens. A repair asks you to open the integration, choose
**Reconfigure** and enter where `agy usage --json` runs.

## Nix

The flake packages the integration for NixOS. Add it to
`services.home-assistant.customComponents`:

```nix
{
  inputs.google-antigravity-usage.url = "github:pschmitt/homeassistant-google-antigravity-usage";

  # in a NixOS module
  services.home-assistant.customComponents = [
    inputs.google-antigravity-usage.packages.${pkgs.stdenv.hostPlatform.system}.google_antigravity_usage
  ];
}
```

Or apply `inputs.google-antigravity-usage.overlays.default` and use
`pkgs.home-assistant-custom-components.google_antigravity_usage`.

## License

[GPL-3.0](LICENSE).
