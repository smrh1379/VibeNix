{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "synology-srm";
  version = "0.2.3";

  src = fetchFromGitHub {
    owner = "aerialls";
    repo = "synology-srm";
    tag = "v${version}";
    hash = "sha256-qQxctw1UUs3jYve//irBni8rNKeld5u/bVtOwD2ofEQ=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    poetry-core
  ];

  dependencies = with python3Packages; [
    requests
  ];

  pythonRelaxDeps = [
    "requests"
  ];

  pythonImportsCheck = [
    "synology_srm"
  ];
}
