{
  lib,
  stdenv,
  fetchgit,
  cmake,
}:

stdenv.mkDerivation (finalAttrs: rec {
  pname = "odhcp6c";
  version = "0-unstable-2025-02-06";

  src = fetchgit {
    url = "https://git.openwrt.org/project/odhcp6c.git";
    rev = "8aa8b706727a6a6a841be42ef35a629ed635db3e";
    hash = "sha256-cFDiT8EC8/2yuLM6dTWTzwxSbFpc7zuUKx2SHbR4PfQ=";
  };

  nativeBuildInputs = [ cmake ];
  cmakeFlags = [ "-DCMAKE_POLICY_VERSION_MINIMUM=3.5" ];
})
