{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "django-treenode";
  version = "0.23.2";

  src = fetchFromGitHub {
    owner = "fabiocaccamo";
    repo = "django-treenode";
    tag = version;
    hash = "sha256-9AG8ntuXHB3jUHRKFDh7OOT5c0Nt8uAZnf5dR7xC/Bc=";
  };

  pyproject = true;

  # For pure Python packages, use format:
  # format = "setuptools";  # or "wheel", "pyproject", etc.

  # build-system = with python3Packages; [
  #   setuptools
  # ];

  dependencies = with python3Packages; [ django ];

  pythonImportsCheck = [
    "treenode"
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

  nativeBuildInputs = with python3Packages; [ setuptools ];
}
