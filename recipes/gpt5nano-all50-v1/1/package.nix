{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "dedupe-pylbfgs";
  version = "0.2.0.16";

  src = fetchFromGitHub {
    owner = "dedupeio";
    repo = "pylbfgs";
    tag = "${version}";
    hash = "sha256-H416dgZQxyqsnhmlK5keW8cJWY6gea4mebVuP0IEVOU=";
  };

  # Use pyproject-based packaging (PEP 517/518) with setuptools as the backend
  pyproject = true;

  # Expanded build-system to satisfy build-time requirements (numpy, cython, wheel)
  build-system = with python3Packages; [
    setuptools
    wheel
    cython
    numpy
  ];

  # For pure Python packages, use format:
  # format = "setuptools";  # or "wheel", "pyproject", etc.

  # build-system = with python3Packages; [
  #   setuptools
  #   wheel
  # ];

  dependencies = with python3Packages; [
    numpy
  ];

  pythonImportsCheck = with python3Packages; [
    "numpy"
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
