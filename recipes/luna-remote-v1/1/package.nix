{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "dedupe-pylbfgs";
  version = "0.2.0.16";

  src = fetchFromGitHub {
    owner = "dedupeio";
    repo = "pylbfgs";
    tag = "${version}";
    hash = "sha256-H416dgZQxyqsnhmlK5keW8cJWY6gea4mebVuP0IEVOU=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    setuptools
    wheel
    cython
    numpy
  ];

  dependencies = with python3Packages; [
    numpy
  ];

  pythonImportsCheck = [
    "lbfgs"
  ];
}
