{
  lib,
  python3Packages,
  fetchFromGitHub,
  openssl,
}:

python3Packages.buildPythonPackage rec {
  pname = "securestring";
  version = "0.2";

  src = fetchFromGitHub {
    owner = "dnet";
    repo = "pysecstr";
    tag = "v${version}";
    hash = "sha256-FV5NUPberA5nqHad8IwkQLMldT1DPqTGpqOwgQ2zSdI=";
  };

  pyproject = true;
  build-system = [ python3Packages.setuptools ];
  buildInputs = [ openssl ];

  dependencies = with python3Packages; [
    # List runtime dependencies here
  ];

  pythonImportsCheck = [ "SecureString" ];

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
