{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "pytest-gitconfig";
  version = "0.8.0";

  src = fetchFromGitHub {
    owner = "noirbizarre";
    repo = "pytest-gitconfig";
    tag = version;
    hash = "sha256-5DfG74mEvsWHH2xPyG1mNcWp9/DgpveLbaSEOoRzD+g=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    pdm-backend
  ];

  dependencies = with python3Packages; [
    pytest
  ];

  pythonImportsCheck = [
    "pytest_gitconfig"
  ];
}
