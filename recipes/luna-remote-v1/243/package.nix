{
  lib,
  stdenv,
  fetchFromGitHub,
  meson,
  ninja,
  vala,
  pkg-config,
  desktop-file-utils,
  gobject-introspection,
  gtk4,
  libadwaita,
  pantheon,
  geocode-glib_2,
  geoclue2,
  libshumate,
  glib,
  libgee,
}:

stdenv.mkDerivation (finalAttrs: {
  pname = "elementary-maps";
  version = "8.1.0";

  src = fetchFromGitHub {
    owner = "elementary";
    repo = "maps";
    tag = finalAttrs.version;
    hash = "sha256-tS8UnW/oNjLaUZ1XgGuAmeMrHEa2jbtBc0xMcTKki1k=";
  };

  nativeBuildInputs = [
    meson
    ninja
    vala
    pkg-config
    desktop-file-utils
    gobject-introspection
  ];

  buildInputs = [
    gtk4
    libadwaita
    pantheon.granite7
    geocode-glib_2
    geoclue2
    libshumate
    glib
    libgee
  ];
})
