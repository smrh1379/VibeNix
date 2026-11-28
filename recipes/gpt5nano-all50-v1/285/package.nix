{
  lib,
  stdenv,
  fetchFromGitHub,
  pkgs,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "libopaque";
  version = "1.0.1";

  src = fetchFromGitHub {
    owner = "stef";
    repo = "libopaque";
    rev = "v${version}";
    sha256 = "sha256-VVD4489yWAJTWLGrpXYe8or5QjDnAuQ9/tzlNJJu/lo=";
  };

  # Ensure required build tools and headers are available at build time
  buildInputs = [
    pkgs.pkgconf
    pkgs.libsodium
    pkgs.liboprf
  ];

  buildPhase = ''
    cd src
    make
  '';

  installPhase = ''
    mkdir -p $out/include
    mkdir -p $out/lib
    if [ -d "src" ]; then
      for f in libopaque.so libopaque.so.*; do
        if [ -e "src/$f" ]; then cp "src/$f" "$out/lib/"; fi
      done
      for f in src/*.a; do
        if [ -e "$f" ]; then cp "$f" "$out/lib/"; fi
      done
    fi
    if [ -d include ]; then cp -r include/* "$out/include/" 2>/dev/null || true; fi
    if [ -f "libopaque.pc" ]; then mkdir -p "$out/lib/pkgconfig"; cp libopaque.pc "$out/lib/pkgconfig/"; fi
  '';

})
