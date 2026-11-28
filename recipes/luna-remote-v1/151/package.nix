{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "session-info2";
  version = "0.2";

  src = fetchFromGitHub {
    owner = "scverse";
    repo = "session-info2";
    tag = "v${version}";
    hash = "sha256-DsI2mFM7xZgSm24yVzF6B+2aruKsjkTKZAmJPg7mWgg=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    hatchling
    hatch-vcs
    hatch-docstring-description
  ];

  dependencies = with python3Packages; [
  ];

  pythonImportsCheck = [
    "session_info2"
  ];
}
