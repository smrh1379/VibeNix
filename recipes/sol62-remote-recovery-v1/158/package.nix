{
  lib,
  rustPlatform,
  fetchFromGitHub,
  pkg-config,
  openssl,
}:

rustPlatform.buildRustPackage rec {
  pname = "cargo-plumbing";
  version = "0.0.3";

  src = fetchFromGitHub {
    owner = "crate-ci";
    repo = "cargo-plumbing";
    tag = "v${version}";
    hash = "sha256-x8xH7XH91FtOn5knVL7mkcDTGvXtVVL70HIi8V9z54o=";
  };

  cargoHash = "sha256-16rY8uk9ViEaYIqiZHHU1UApAdNXAETqgFzUWNto6po=";

  nativeBuildInputs = [ pkg-config ];
  buildInputs = [ openssl ];
}
