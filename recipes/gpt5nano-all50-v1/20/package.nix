{
  lib,
  stdenv,
  fetchFromGitHub,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "uradvd";
  version = "0-unstable-2025-08-16";

  src = fetchFromGitHub {
    owner = "freifunk-gluon";
    repo = "uradvd";
    rev = "b37524dfb0292c425fd61f5bffb3101fb1979264";
    hash = "sha256-PyOAt9dTFdHHF7OlHi9BBTjCN2Hmk8BsHkD2rV94ZDM=";
  };

  # The project provides a simple Makefile and does not expose an install target.
  # Override installPhase to manually install the built binary.
  installPhase = ''
    mkdir -p $out/bin
    # ensure the binary is executable and install it
    chmod a+x uradvd
    cp uradvd $out/bin/uradvd
  '';
})
