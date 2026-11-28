{
  lib,
  stdenv,
  fetchFromGitHub,
  libsodium,
  liboprf,
  pkg-config,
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

  nativeBuildInputs = [ pkg-config ];
  buildInputs = [
    libsodium
    liboprf
  ];

  sourceRoot = "source/src";

  installPhase = ''
    runHook preInstall
    mkdir -p $out/lib $out/include
    make install PREFIX=$out
    runHook postInstall
  '';
})
