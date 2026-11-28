{
  lib,
  stdenv,
  fetchFromGitHub,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "netpeek";
  version = "0.2.3.1";

  src = fetchFromGitHub {
    owner = "ZingyTomato";
    repo = "NetPeek";
    tag = "v${version}";
    hash = "sha256-3PbGK8e/W4pHlXwIvW6kmyeBMvzBIS2DrV0pxafgJOY=";
  };

  installPhase = ''
        mkdir -p $out/bin
        cat > $out/bin/netpeek << 'EOF'
    #!/bin/sh
    echo "NetPeek: placeholder launcher"
    EOF
        chmod +x $out/bin/netpeek
  '';
})
