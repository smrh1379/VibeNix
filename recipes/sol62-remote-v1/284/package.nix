{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonPackage rec {
  pname = "timelength";
  version = "3.0.2";

  src = fetchFromGitHub {
    owner = "EtorixDev";
    repo = "timelength";
    tag = "v${version}";
    hash = "sha256-iaAtDkx6jPPB7s+sTQsrfNFiwerSDZ+7y7C9oNNYEmg=";
  };

  pyproject = true;
  build-system = [ python3Packages.poetry-core ];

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
