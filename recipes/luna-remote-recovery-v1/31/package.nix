{
  lib,
  rustPlatform,
  fetchFromGitHub,
  openssl,
  pkg-config,
}:

rustPlatform.buildRustPackage rec {
  pname = "ssh-vault";
  version = "1.1.4";

  src = fetchFromGitHub {
    owner = "ssh-vault";
    repo = "ssh-vault";
    tag = "v${version}";
    hash = "sha256-qAALDpspHR2pHo8T1QgHrazO128u9CqoibwIzmgAj1s=";
  };

  cargoHash = "sha256-uEucFplvFZNTJU/PmyLsehYmlxTvBW4lUNG6pKu6EhM=";

  nativeBuildInputs = [ pkg-config ];
  buildInputs = [ openssl ];

  # Avoid the release-profile optimization cost that exceeds the build timeout.
  CARGO_PROFILE_RELEASE_OPT_LEVEL = 0;

  doCheck = false;
}
