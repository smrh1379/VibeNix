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

  pyproject = true;

  build-system = with python3Packages; [
    setuptools
  ];

  buildInputs = [ openssl ];

  dependencies = with python3Packages; [
  ];

  pythonImportsCheck = [
    "SecureString"
  ];
}
