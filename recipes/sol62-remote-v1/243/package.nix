{
  lib,
  stdenv,
  fetchFromGitHub,
  meson,
  ninja,
  pkg-config,
  vala,
  gettext,
  wrapGAppsHook4,
  geocode-glib_2,
  glib,
  pantheon,
  gtk4,
  libadwaita,
  geoclue2,
  libshumate,
}:

stdenv.mkDerivation (finalAttrs: rec {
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
    pkg-config
    vala
    gettext
    glib
    gtk4
    wrapGAppsHook4
  ];

  buildInputs = [
    geocode-glib_2
    glib
    pantheon.granite7
    gtk4
    libadwaita
    geoclue2
    libshumate
  ];
})
