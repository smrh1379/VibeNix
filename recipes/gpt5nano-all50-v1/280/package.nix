{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "togrill-bluetooth";
  version = "0.8.0";

  format = "pyproject";

  src = fetchFromGitHub {
    owner = "elupus";
    repo = "togrill-bluetooth";
    tag = version;
    hash = "sha256-aBuWy8tG722yLzUS62yGdXcETGuH+dX9XVi/qMwEiVg=";
  };

  # For pure Python packages, use format:
  # format = "setuptools";  # or "wheel", "pyproject", etc.

  # For packages using pyproject.toml:
  # pyproject = true;

  # build-system = with python3Packages; [
  #   setuptools
  # ];

  nativeBuildInputs = with python3Packages; [
    hatchling
    (python3Packages."uv-dynamic-versioning")
  ];

  propagatedBuildInputs = with python3Packages; [
    bleak
    (python3Packages."bleak-retry-connector")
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
