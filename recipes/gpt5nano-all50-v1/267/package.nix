{
  lib,
  python3Packages,
  fetchFromGitHub,
  openssl,
}:

python3Packages.buildPythonApplication rec {
  pname = "securestring";
  version = "0.2";

  src = fetchFromGitHub {
    owner = "dnet";
    repo = "pysecstr";
    tag = "v${version}";
    hash = "sha256-FV5NUPberA5nqHad8IwkQLMldT1DPqTGpqOwgQ2zSdI=";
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

  nativeBuildInputs = [ openssl ];
  propagatedBuildInputs = [ openssl ];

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
