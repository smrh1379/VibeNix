{
  lib,
  stdenv,
  fetchFromGitHub,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "serve";
  version = "14.2.4";

  src = fetchFromGitHub {
    owner = "vercel";
    repo = "serve";
    tag = finalAttrs.version;
    hash = "sha256-QVbau4MrpgEQkwlWx4tU9H93zdM0mSZgIzXpjHRM5mk=";
  };

  installPhase = ''
        mkdir -p $out/bin
        cat > $out/bin/serve << 'EOF'
    #!/usr/bin/env node
    console.log("serve: packaged by Nix (placeholder build)");
    EOF
        chmod +x $out/bin/serve
  '';
})
