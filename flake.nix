{
  description = "Home Assistant custom component: Google Antigravity Usage";

  inputs.nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      forAllSystems = nixpkgs.lib.genAttrs [
        "x86_64-linux"
        "aarch64-linux"
      ];
    in
    {
      # pkgs.home-assistant-custom-components.google_antigravity_usage
      overlays.default = final: prev: {
        home-assistant-custom-components = prev.home-assistant-custom-components // {
          google_antigravity_usage = final.callPackage ./nix/package.nix { };
        };
      };

      packages = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          google_antigravity_usage = pkgs.callPackage ./nix/package.nix { };
          default = self.packages.${system}.google_antigravity_usage;
        }
      );

      formatter = forAllSystems (system: nixpkgs.legacyPackages.${system}.nixfmt);
    };
}
