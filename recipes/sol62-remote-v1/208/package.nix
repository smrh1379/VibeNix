{
  stdenvNoCC,
  fetchFromGitHub,
}:

stdenvNoCC.mkDerivation (finalAttrs: rec {
  pname = "ia-writer-mono";
  version = "0-unstable-2023-06-16";

  src = fetchFromGitHub {
    owner = "iaolo";
    repo = "iA-Fonts";
    rev = "f32c04c3058a75d7ce28919ce70fe8800817491b";
    hash = "sha256-2T165nFfCzO65/PIHauJA//S+zug5nUwPcg8NUEydfc=";
  };

  dontBuild = true;

  installPhase = ''
    runHook preInstall

    shopt -s globstar nullglob
    for font in "iA Writer Mono"/**/*.ttf; do
      install -Dm644 "$font" "$out/share/fonts/truetype/$(basename "$font")"
    done
    for font in "iA Writer Mono"/**/*.otf; do
      install -Dm644 "$font" "$out/share/fonts/opentype/$(basename "$font")"
    done
    shopt -u globstar nullglob

    install -Dm644 "iA Writer Mono/LICENSE.md" "$out/share/licenses/${pname}/LICENSE.md"

    runHook postInstall
  '';
})
