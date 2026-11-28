{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "dependency-groups";
  version = "1.3.1";

  src = fetchFromGitHub {
    owner = "pypa";
    repo = "dependency-groups";
    rev = version;
    hash = "sha256-suuSx3zf0Y45FJdH8Cb6N7hcvPnzleREpHhtdiG2CLg=";
  };

  # Use pyproject.toml for flit-based build backend
  pyproject = true;
  build-system = [ python3Packages.flit-core ];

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
