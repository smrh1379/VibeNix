{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "meteo-lt-pkg";
  version = "0.2.4";

  src = fetchFromGitHub {
    owner = "Brunas";
    repo = "meteo_lt-pkg";
    tag = "v${version}";
    hash = "sha256-OjIBgIOSJ65ryIF4D/UUUa1Oq0sPkKnaQEJeviimqhE=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    setuptools
    wheel
  ];

  dependencies = with python3Packages; [
    aiohttp
  ];

  pythonImportsCheck = [
    # add correct package name here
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
