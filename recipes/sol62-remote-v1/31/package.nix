{
  rustPlatform,
  fetchFromGitHub,
  pkg-config,
  openssl,
}:

rustPlatform.buildRustPackage rec {
  pname = "ssh-vault";
  version = "1.1.4";

  src = fetchFromGitHub {
    owner = "ssh-vault";
    repo = "ssh-vault";
    tag = version;
    hash = "sha256-qAALDpspHR2pHo8T1QgHrazO128u9CqoibwIzmgAj1s=";
  };

  cargoHash = "sha256-uEucFplvFZNTJU/PmyLsehYmlxTvBW4lUNG6pKu6EhM=";

  nativeBuildInputs = [ pkg-config ];
  buildInputs = [ openssl ];

  env.CARGO_PROFILE_RELEASE_OPT_LEVEL = "0";

  preCheck = ''
    # The cache tests write under $HOME/.ssh/vault.
    export HOME="$(mktemp -d)"
    # Use upstream's CI guard for the test that requires a terminal.
    export GITHUB_ACTIONS=true
  '';
}
