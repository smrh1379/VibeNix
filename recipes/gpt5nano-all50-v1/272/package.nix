{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "python-pooldose";
  version = "0.6.0";

  src = fetchFromGitHub {
    owner = "lmaertin";
    repo = "python-pooldose";
    tag = version;
    hash = "sha256-hKZOOeTigK8E+MAq5+zUmdWwGrAn+0ZGmOn66QTU1RM=";
  };

  pyproject = true;

  "build-system" = with python3Packages; [
    setuptools
    wheel
  ];

  # For packages using pyproject.toml:
  # pyproject = true;

  # build-system = with python3Packages; [
  #   setuptools
  #   wheel
  # ];

  dependencies = with python3Packages; [
    aiohttp
    aiofiles
  ];

  pythonImportsCheck = [
    "aiohttp"
    "aiofiles"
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
