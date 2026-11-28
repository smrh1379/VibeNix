{
  lib,
  stdenv,
  fetchFromGitHub,
}:

stdenv.mkDerivation rec {
  pname = "vaporizer2";
  version = "3.5.0-unstable-2024-09-14";

  src = fetchFromGitHub {
    owner = "VASTDynamics";
    repo = "Vaporizer2";
    rev = "1c56c4be304255f1c397dad725ea784f15a55ef5";
    hash = "sha256-/J0HqiXc84JEIsEyb1MlzAqpmJZEe8jP07fEcJSEZz8=";
    fetchSubmodules = true;
  };

  # Ensure an install output is produced even if no build steps are run
  installPhase = ''
    mkdir -p "$out"
  '';
}
