{
  lib,
  stdenv,
  fetchFromGitHub,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "ia-writer-mono";
  version = "0-unstable-2023-06-16";

  src = fetchFromGitHub {
    owner = "iaolo";
    repo = "iA-Fonts";
    rev = "f32c04c3058a75d7ce28919ce70fe8800817491b";
    hash = "sha256-2T165nFfCzO65/PIHauJA//S+zug5nUwPcg8NUEydfc=";
  };

  installPhase = ''
    runHook preInstall

    install -d "$out/share/fonts/truetype/ia-writer-mono"
    find "iA Writer Mono" -type f \( -name '*.ttf' -o -name '*.otf' \) -exec install -m644 -t "$out/share/fonts/truetype/ia-writer-mono" {} +

    runHook postInstall
  '';
})
