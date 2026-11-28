{
  lib,
  stdenv,
  fetchFromGitHub,
  pkgconf,
  libsodium,
  liboprf,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "libopaque";
  version = "1.0.1";

  src = fetchFromGitHub {
    owner = "stef";
    repo = "libopaque";
    tag = "v${finalAttrs.version}";
    hash = "sha256-VVD4489yWAJTWLGrpXYe8or5QjDnAuQ9/tzlNJJu/lo=";
  };

  sourceRoot = "${finalAttrs.src.name}/src";

  nativeBuildInputs = [ pkgconf ];
  buildInputs = [
    libsodium
    liboprf
  ];

  postPatch = ''
    substituteInPlace makefile --replace-fail 'CFLAGS?=-march=native ' 'CFLAGS?='
  '';

  makeFlags = [
    "PREFIX=$(out)"
    "OPRFINCDIR=${lib.getDev liboprf}/include/oprf"
  ];
})
