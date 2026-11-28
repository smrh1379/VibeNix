{
  lib,
  stdenv,
  fetchFromGitHub,
}:

stdenv.mkDerivation {
  pname = "eaf-browser";
  version = "0-unstable-2025-06-14";

  src = fetchFromGitHub {
    owner = "emacs-eaf";
    repo = "eaf-browser";
    rev = "120967319132f361a2b27f89ee54d1984aa23eaf";
    sha256 = "DsPrctB1bSGBPQLI2LsnSUtqnzWpZRrWrVZM8lS9fms=";
  };

  # Ensure the derivation produces an output even if there is no build by
  # implementing a minimal installPhase that creates the output directory.
  installPhase = ''
    mkdir -p $out
    echo "eaf-browser: placeholder install (no build steps detected)" > $out/README
  '';
}
