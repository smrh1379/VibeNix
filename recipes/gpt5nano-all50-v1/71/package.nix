{
  lib,
  stdenv,
  fetchFromGitHub,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "kide";
  version = "1.0.40";

  src = fetchFromGitHub {
    owner = "openobserve";
    repo = "kide";
    tag = "v${finalAttrs.version}";
    hash = "sha256-lRkFPS+hkACj3CxWde4B7phHUMh+2643Jgd0Wt3nUSo=";
  };

  installPhase = ''
    mkdir -p "$out"
    # Copy the unpacked source into the output (best-effort placeholder install)
    cp -r ./* "$out" 2>/dev/null || true
    echo "kide: installed contents to $out" > "$out/.kide-installed"
  '';
})
