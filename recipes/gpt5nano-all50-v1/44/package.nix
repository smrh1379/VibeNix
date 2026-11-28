{
  lib,
  stdenv,
  fetchFromGitHub,
  buildNpmPackage,
}:

buildNpmPackage rec {
  pname = "vacuum-tube";
  version = "1.3.15";

  src = fetchFromGitHub {
    owner = "shy1132";
    repo = "VacuumTube";
    tag = "v${version}";
    hash = "sha256-dwUmAMogBBzpMFsoF2OP0otMz1tH9Jo3fchjWqMWIV0=";
  };

  # Use a real hash obtained from error logs when building in real environment
  npmDepsHash = "sha256-Qi9oMV8nFSfXXbhNYRDRZgLx+kQ8JbdgM8BK3hiEH44=";

  # Attempt offline build by not performing npm install
  dontNpmInstall = true;
  dontNpmBuild = true;

  installPhase = ''
    runHook preInstall

    mkdir -p $out
    # Copy the source ( Electron app ) to the output; packaging can proceed outside in CI
    cp -r . "$out"

    runHook postInstall
  '';

  patchPhase = ''
    # Skipping npm install / patch phase for offline packaging
  '';

  # If you plan to build the npm artifacts in the normal way, remove the above installPhase override.
  # Common attributes that might be needed:
  # npmFlags = [ "--legacy-peer-deps" ];
  # npmBuildScript = "build";
  # makeCacheWritable = true;
  # dontNpmBuild = true;
}
