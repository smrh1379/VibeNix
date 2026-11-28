{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "typr";
  version = "1.0.1.21";

  src = fetchFromGitHub {
    owner = "DriftingOtter";
    repo = "Typr";
    tag = version;
    hash = "sha256-49e5tnX/vea3xLJP62Sj2gCdjbfsulIU48X/AR/3IBI=";
  };

  pyproject = true;

  # For pyproject-based packaging, also provide a build system
  build-system = with python3Packages; [
    setuptools
    wheel
  ];

  dependencies = with python3Packages; [
    rich
  ];

  pythonImportsCheck = with python3Packages; [ ];

  # Optional: test and runtime hooks can remain as-is
  # nativeCheckInputs = with python3Packages; [ pytestCheckHook ];
  # doCheck = false;

  # pytestFlagsArray = [
  #   "tests/"
  #   "-k 'not test_network'"
  # ];
}
