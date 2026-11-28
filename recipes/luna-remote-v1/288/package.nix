{
  lib,
  python3Packages,
  fetchFromGitHub,
  meson,
  ninja,
  pkg-config,
  glib,
  gobject-introspection,
  gtk4,
  libadwaita,
  desktop-file-utils,
  gsettings-desktop-schemas,
}:

python3Packages.buildPythonApplication rec {
  pname = "netpeek";
  version = "0.2.3.1";

  pyproject = false;

  src = fetchFromGitHub {
    owner = "ZingyTomato";
    repo = "NetPeek";
    tag = "v${version}";
    hash = "sha256-3PbGK8e/W4pHlXwIvW6kmyeBMvzBIS2DrV0pxafgJOY=";
  };

  nativeBuildInputs = [
    meson
    ninja
    pkg-config
    gobject-introspection
    desktop-file-utils
    gtk4
  ];

  buildInputs = [
    glib
    gtk4
    libadwaita
    gsettings-desktop-schemas
  ];

  dependencies = with python3Packages; [
    ping3
  ];

  pythonImportsCheck = [ ];
}
