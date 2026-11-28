{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "hyper-connections";
  version = "0.2.1";

  src = fetchFromGitHub {
    owner = "lucidrains";
    repo = "hyper-connections";
    tag = version;
    hash = "sha256-9dMiyxzrZBlDxKeehXjoIjbzAkGSkAFxQZZX3LJJAig=";
  };

  # Removed: format = "pyproject";  # use pyproject packaging when pyproject = true

  pyproject = true;

  nativeBuildInputs = with python3Packages; [ hatchling ];

  dependencies = with python3Packages; [
    torch
    einops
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
