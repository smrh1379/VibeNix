{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "dependency-groups";
  version = "1.3.1";

  src = fetchFromGitHub {
    owner = "pypa";
    repo = "dependency-groups";
    rev = version;
    hash = "sha256-suuSx3zf0Y45FJdH8Cb6N7hcvPnzleREpHhtdiG2CLg=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    flit-core
  ];

  dependencies =
    with python3Packages;
    [
      packaging
    ]
    ++ lib.optionals (pythonOlder "3.11") [ tomli ];

  pythonImportsCheck = [
    "dependency_groups"
  ];
}
