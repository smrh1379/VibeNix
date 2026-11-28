{
  lib,
  stdenv,
  fetchFromGitHub,
  buildNpmPackage,
  electron_37,
  makeWrapper,
}:

buildNpmPackage rec {
  pname = "vacuum-tube";
  version = "1.3.15";

  src = fetchFromGitHub {
    owner = "shy1132";
    repo = "VacuumTube";
    tag = "v${version}";
    hash = "sha256-dwUmAMogBBzpMFsoF2OP0otMz1tH9Jo3fchjWqMWIV0=";
  };

  npmDepsHash = "sha256-Qi9oMV8nFSfXXbhNYRDRZgLx+kQ8JbdgM8BK3hiEH44=";

  nativeBuildInputs = [ makeWrapper ];

  env.ELECTRON_SKIP_BINARY_DOWNLOAD = "1";
  dontNpmBuild = true;

  installPhase = ''
    runHook preInstall

    npm prune --omit=dev --no-save --ignore-scripts

    appDir="$out/lib/${pname}"
    mkdir -p "$appDir" "$out/bin"
    cp -r package.json index.js config.js assets locale preload node_modules "$appDir/"

    makeWrapper ${lib.getExe electron_37} "$out/bin/${pname}" \
      --add-flags "$appDir"

    runHook postInstall
  '';
}
