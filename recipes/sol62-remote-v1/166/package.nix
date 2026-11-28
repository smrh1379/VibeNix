{
  lib,
  stdenv,
  fetchFromGitHub,
  fetchNpmDeps,
  nodejs,
  npmHooks,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "eaf-browser";
  version = "0-unstable-2025-06-14";

  src = fetchFromGitHub {
    owner = "emacs-eaf";
    repo = "eaf-browser";
    rev = "120967319132f361a2b27f89ee54d1984aa23eaf";
    hash = "sha256-DsPrctB1bSGBPQLI2LsnSUtqnzWpZRrWrVZM8lS9fms=";
  };

  npmDeps = fetchNpmDeps {
    src = finalAttrs.src;
    hash = "sha256-UfQL7rN47nI1FyhgBlzH4QtyVCn0wGV3Rv5Y+aidRNE=";
  };

  nativeBuildInputs = [
    nodejs
    npmHooks.npmConfigHook
  ];

  dontBuild = true;

  installPhase = ''
    runHook preInstall

    mkdir -p "$out/share/emacs/site-lisp"
    cp -R eaf-browser.el buffer.py aria2-ng easylist.txt node_modules \
      "$out/share/emacs/site-lisp/"

    runHook postInstall
  '';
})