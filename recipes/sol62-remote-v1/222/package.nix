{
  lib,
  stdenv,
  fetchFromGitHub,
  makeWrapper,
  nodejs,
  pnpm_9,
}:

stdenv.mkDerivation rec {
  pname = "serve";
  version = "14.2.4";

  src = fetchFromGitHub {
    owner = "vercel";
    repo = "serve";
    tag = version;
    hash = "sha256-QVbau4MrpgEQkwlWx4tU9H93zdM0mSZgIzXpjHRM5mk=";
  };

  pnpmDeps = pnpm_9.fetchDeps {
    inherit pname version src;
    fetcherVersion = 1;
    hash = "sha256-lHQpEEaObOfDayFL4H3mUJf1TXn6EpndgI1NlMiF5/c=";
  };

  nativeBuildInputs = [
    makeWrapper
    nodejs
    pnpm_9.configHook
  ];

  env = {
    CI = "true";
    HUSKY = "0";
  };

  buildPhase = ''
    runHook preBuild
    pnpm run compile
    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall

    rm -rf node_modules
    pnpm install --offline --frozen-lockfile --prod --ignore-scripts

    mkdir -p "$out/bin" "$out/lib/serve"
    cp -r build package.json node_modules "$out/lib/serve/"
    makeWrapper ${lib.getExe nodejs} "$out/bin/serve" \
      --add-flags "$out/lib/serve/build/main.js"

    runHook postInstall
  '';
}