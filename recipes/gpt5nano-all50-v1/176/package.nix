{
  lib,
  python3Packages,
  fetchPypi,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "python-ripple-api";
  version = "0.0.3";

  src = fetchPypi {
    inherit pname version;
    hash = "sha256-hlgc7swcCimpQueyxuy/zvr6WdBHWnjnqHTS/cUghss=";
  };

  pyproject = true;
  build-system = with python3Packages; [ setuptools ];

  dependencies = with python3Packages; [
    requests
  ];

  pythonImportsCheck = [
    "pyripple"
    "requests"
  ];

  # Optional: test dependencies
  # nativeCheckInputs = with python3Packages; [
  #   pytestCheckHook
  # ];

  # Optional: disable tests if they don't work in sandbox
  # doCheck = false;

  # Optional: specific tests to run
  pytestFlagsArray = [
    "tests/"
    "-k not test_network"
  ];
}
