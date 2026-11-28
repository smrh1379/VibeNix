{
  lib,
  stdenv,
  fetchFromGitHub,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "ycm-cmake-modules";
  version = "0.18.4";

  src = fetchFromGitHub {
    owner = "robotology";
    repo = "ycm-cmake-modules";
    rev = "v${version}";
    hash = "sha256-Xmc23r3hmwg9v620KGfUV/s7feJUVVZD1OaT3TAQBBY=";
  };

  installPhase = ''
    mkdir -p $out
    cp -R * $out
  '';
})
