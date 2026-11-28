{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonPackage rec {
  pname = "hyper-connections";
  version = "0.2.1";

  src = fetchFromGitHub {
    owner = "lucidrains";
    repo = "hyper-connections";
    tag = version;
    hash = "sha256-9dMiyxzrZBlDxKeehXjoIjbzAkGSkAFxQZZX3LJJAig=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    hatchling
  ];

  dependencies = with python3Packages; [
    einops
    torch
  ];

  pythonImportsCheck = [
    "hyper_connections"
  ];

  nativeCheckInputs = with python3Packages; [
    pytestCheckHook
  ];
}
