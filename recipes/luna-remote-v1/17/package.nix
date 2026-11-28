{
  lib,
  stdenv,
  fetchFromGitHub,
  meson,
  ninja,
  vala,
  gettext,
  pkg-config,
  alsa-lib,
  xfce,
  gtk3,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "xfce4-alsa-plugin";
  version = "0.4.0";

  src = fetchFromGitHub {
    owner = "equeim";
    repo = "xfce4-alsa-plugin";
    tag = finalAttrs.version;
    hash = "sha256-95uVHDyXji8dut7qfE5V/uBBt6DPYF/YfudHe7HJcE8=";
  };

  nativeBuildInputs = [
    meson
    ninja
    vala
    gettext
    pkg-config
  ];
  buildInputs = [
    alsa-lib
    xfce.xfce4-panel
    gtk3
  ];
})
