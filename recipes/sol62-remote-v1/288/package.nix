{
  lib,
  stdenv,
  fetchFromGitHub,
  meson,
  ninja,
  gettext,
  pkg-config,
  desktop-file-utils,
  glib,
  gobject-introspection,
  gtk4,
  libadwaita,
  python3Packages,
  wrapGAppsHook4,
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

  nativeBuildInputs = [
    meson
    ninja
    gettext
    pkg-config
    desktop-file-utils
    glib
    gobject-introspection
    wrapGAppsHook4
    (python3Packages.python.withPackages (ps: [
      ps.pygobject3
      ps.ping3
    ]))
  ];

  buildInputs = [
    glib
    gtk4
    libadwaita
  ];

  postInstall = ''
    glib-compile-schemas "$out/share/glib-2.0/schemas"
  '';
})
