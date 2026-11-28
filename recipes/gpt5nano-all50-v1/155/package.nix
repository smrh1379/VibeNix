{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "price-parser";
  version = "0.4.0";

  src = fetchFromGitHub {
    owner = "scrapinghub";
    repo = "price-parser";
    tag = version;
    hash = "sha256-9f/+Yw94SVvg9fl9zYR9YEMwAgKHwySG5cysPMomnA0=";
  };

  format = "setuptools";

  # For pure Python packages, use format:
  # format = "setuptools";  # or "wheel", "pyproject", etc.

  # For packages using pyproject.toml:
  # pyproject = true;

  # build-system = with python3Packages; [
  #   setuptools
  #   wheel
  # ];

  dependencies = with python3Packages; [
    # List runtime dependencies here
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
