{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonPackage rec {
  pname = "togrill-bluetooth";
  version = "0.8.0";

  src = fetchFromGitHub {
    owner = "elupus";
    repo = "togrill-bluetooth";
    tag = version;
    hash = "sha256-aBuWy8tG722yLzUS62yGdXcETGuH+dX9XVi/qMwEiVg=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    hatchling
    uv-dynamic-versioning
  ];

  env.UV_DYNAMIC_VERSIONING_BYPASS = version;

  dependencies = with python3Packages; [
    bleak
    bleak-retry-connector
  ];

  pythonImportsCheck = [ "togrill_bluetooth" ];

  nativeCheckInputs = with python3Packages; [
    pytestCheckHook
  ];
}
