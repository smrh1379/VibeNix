{
  lib,
  stdenv,
  fetchFromGitHub,
  libsodium,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "equihash";
  version = "1.0.10";

  src = fetchFromGitHub {
    owner = "stef";
    repo = "equihash";
    tag = "v${finalAttrs.version}";
    hash = "sha256-s16MwWH/xYLl7MSayXLoQUtuTv4GsQgq+qbI14igcv8=";
  };

  buildInputs = [ libsodium ];
  makeFlags = [
    "CXXFLAGS=-I${libsodium.dev}/include"
    "PREFIX=$out"
  ];
})
