{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "timelength";
  version = "3.0.2";

  src = fetchFromGitHub {
    owner = "EtorixDev";
    repo = "timelength";
    tag = "v${version}";
    hash = "sha256-iaAtDkx6jPPB7s+sTQsrfNFiwerSDZ+7y7C9oNNYEmg=";
  };

  pyproject = true;
  build-system = with python3Packages; [
    poetry-core
  ];

  dependencies = with python3Packages; [
  ];

  pythonImportsCheck = [
    "timelength"
  ];
}
