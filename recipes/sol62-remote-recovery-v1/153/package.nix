{
  lib,
  rustPlatform,
  fetchFromGitHub,
}:

rustPlatform.buildRustPackage rec {
  pname = "zuban";
  version = "0.0.21";

  src = fetchFromGitHub {
    owner = "zubanls";
    repo = "zuban";
    tag = "v${version}";
    hash = "sha256-llAJwqJmOtauA7pi7dYZhVH0yFBNN65q2y8ecc9hAJY=";
  };

  cargoHash = "sha256-sZFc+kjerR7a6JzVb0zQXCfYuJVNnoYUihgLd3qrDLM=";

  cargoBuildFlags = [
    "-p"
    "zuban"
  ];
  cargoTestFlags = [
    "-p"
    "zuban"
  ];
  env.CARGO_PROFILE_RELEASE_DEBUG = "0";
  env.CARGO_PROFILE_RELEASE_OPT_LEVEL = "0";
}
