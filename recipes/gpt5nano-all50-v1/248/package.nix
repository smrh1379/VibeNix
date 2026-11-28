{
  lib,
  python3Packages,
  fetchFromGitHub,
  pkgs,
}:

python3Packages.buildPythonApplication rec {
  pname = "kaiterra-async-client";
  version = "1.1.0";

  src = pkgs.fetchPypi {
    pname = pname;
    version = version;
    sha256 = "sha256-Wap+yJaIIwPfOUtbVijr85BU3F/JIN2p7nRWW3tsPP8=";
  };

  # For pure Python packages, use format:
  format = "setuptools";

  # For packages using pyproject.toml:
  # pyproject = true;

  # build-system = with python3Packages; [
  #   setuptools
  #   wheel
  # ];

  dependencies = with python3Packages; [
    aiohttp
  ];

  pythonImportsCheck = [
    "aiohttp"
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
