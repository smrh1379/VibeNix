{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonPackage rec {
  pname = "synology-srm";
  version = "0.2.3";
  pyproject = true;

  src = fetchFromGitHub {
    owner = "aerialls";
    repo = "synology-srm";
    tag = "v${version}";
    hash = "sha256-qQxctw1UUs3jYve//irBni8rNKeld5u/bVtOwD2ofEQ=";
  };

  build-system = with python3Packages; [ poetry-core ];

  dependencies = with python3Packages; [ requests ];

  pythonRelaxDeps = [ "requests" ];

  nativeCheckInputs = with python3Packages; [
    nose2
    requests-mock
  ];

  checkPhase = ''
    runHook preCheck
    nose2 -v
    runHook postCheck
  '';

  pythonImportsCheck = [ "synology_srm" ];
}
