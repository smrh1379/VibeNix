{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonPackage rec {
  pname = "synology-srm";
  version = "0.2.3";

  src = fetchFromGitHub {
    owner = "aerialls";
    repo = "synology-srm";
    tag = "v${version}";
    hash = "sha256-qQxctw1UUs3jYve//irBni8rNKeld5u/bVtOwD2ofEQ=";
  };

  pyproject = false;

  dependencies = with python3Packages; [
    requests
  ];

  pythonImportsCheck = [
    "requests"
  ];

  # Optional: test dependencies
  # nativeCheckInputs = with python3Packages; [
  #   pytestCheckHook
  # ];

  # Optional: disable tests if they don't work in sandbox
  # doCheck = false;

  # Optional: specific tests to run
  # pytestFlagsArray = [
  #   "tests/"
  #   "-k 'not test_network'"
  # ];
}
