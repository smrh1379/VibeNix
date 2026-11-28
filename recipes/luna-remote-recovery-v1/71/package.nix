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

  dontBuild = true;
  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/kide
    cp -r . $out/share/kide/
    runHook postInstall
  '';
})
