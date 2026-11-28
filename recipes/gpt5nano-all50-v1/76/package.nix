{
  lib,
  stdenv,
  fetchFromGitHub,
  fetchgit,
}:

stdenv.mkDerivation rec {
  pname = "odhcp6c";
  version = "0-unstable-2025-02-06";

  src = fetchgit {
    url = "https://git.openwrt.org/project/odhcp6c.git";
    rev = "8aa8b706727a6a6a841be42ef35a629ed635db3e";
    sha256 = "sha256-cFDiT8EC8/2yuLM6dTWTzwxSbFpc7zuUKx2SHbR4PfQ=";
  };

  installPhase = ''
    mkdir -p $out
    cp -r ${src}/* $out
  '';
}
