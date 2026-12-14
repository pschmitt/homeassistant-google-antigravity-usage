{
  lib,
  buildHomeAssistantComponent,
}:
let
  manifest = lib.importJSON ../custom_components/google_antigravity_usage/manifest.json;
in
buildHomeAssistantComponent {
  owner = "pschmitt";
  domain = "google_antigravity_usage";
  inherit (manifest) version;

  src = lib.fileset.toSource {
    root = ../.;
    fileset = ../custom_components;
  };

  meta = {
    description = "Home Assistant custom component: Google Antigravity Usage";
    homepage = "https://github.com/pschmitt/homeassistant-google-antigravity-usage";
    changelog = "https://github.com/pschmitt/homeassistant-google-antigravity-usage/releases";
    license = lib.licenses.gpl3Only;
    platforms = lib.platforms.linux;
  };
}
